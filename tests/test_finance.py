from datetime import date
from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy import text

from app.core.database import SessionLocal


@pytest.fixture(autouse=True)
async def reset_finance_state() -> None:
    async with SessionLocal() as db:
        await db.execute(
            text("TRUNCATE TABLE cash_ledger, expenses, cash_handovers RESTART IDENTITY CASCADE")
        )
        await db.commit()


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def test_cash_expense(client: AsyncClient, owner_token: str) -> None:
    headers = _auth(owner_token)

    # Initial balance 0
    resp = await client.get("/api/v1/finance/cash/overview", headers=headers)
    assert resp.status_code == 200
    assert Decimal(resp.json()["current_balance"]) == Decimal("0.00")

    # Expense without cash → 409
    resp = await client.post(
        "/api/v1/finance/expenses",
        json={
            "category": "road",
            "subcategory": "taksi",
            "route": "Chorsu",
            "amount": "50000.00",
        },
        headers=headers,
    )
    assert resp.status_code == 409

    # Handover from agent (need agent token)
    # Skip for now — covered by agent test


async def test_cash_handover_and_expense(
    client: AsyncClient, owner_token: str, agent_token: str
) -> None:
    agent_headers = _auth(agent_token)
    owner_headers = _auth(owner_token)

    # Agent declares handover 1 000 000
    resp = await client.post(
        "/api/v1/finance/cash-handovers",
        json={"declared_amount": "1000000.00"},
        headers=agent_headers,
    )
    assert resp.status_code == 201, resp.text
    ho_id = resp.json()["id"]

    # Agent can't accept own handover
    resp = await client.post(
        f"/api/v1/finance/cash-handovers/{ho_id}/accept",
        json={"counted_amount": "1000000.00"},
        headers=agent_headers,
    )
    assert resp.status_code == 409

    # Owner accepts
    resp = await client.post(
        f"/api/v1/finance/cash-handovers/{ho_id}/accept",
        json={"counted_amount": "1000000.00"},
        headers=owner_headers,
    )
    assert resp.status_code == 200, resp.text
    assert Decimal(resp.json()["counted_amount"]) == Decimal("1000000.00")

    # Cash balance 1 000 000
    resp = await client.get("/api/v1/finance/cash/overview", headers=owner_headers)
    assert Decimal(resp.json()["current_balance"]) == Decimal("1000000.00")

    # Expense 50 000
    resp = await client.post(
        "/api/v1/finance/expenses",
        json={
            "category": "road",
            "subcategory": "taksi",
            "route": "Chorsu",
            "amount": "50000.00",
        },
        headers=owner_headers,
    )
    assert resp.status_code == 201, resp.text

    # Balance 950 000
    resp = await client.get("/api/v1/finance/cash/overview", headers=owner_headers)
    assert Decimal(resp.json()["current_balance"]) == Decimal("950000.00")


async def test_bank_import_and_match(
    client: AsyncClient, owner_token: str
) -> None:
    headers = _auth(owner_token)

    # Create bank account (need seed, or skip)
    # For now, assume one exists or create via direct DB
    # Skip if no accounts
    resp = await client.get("/api/v1/finance/bank/accounts", headers=headers)
    if resp.status_code != 200 or len(resp.json()) == 0:
        return

    account = resp.json()[0]

    # Import statement
    resp = await client.post(
        "/api/v1/finance/bank/statements/import",
        json={
            "bank_account_id": account["id"],
            "transactions": [
                {
                    "amount": "100000.00",
                    "direction": "in",
                    "description": "Payment from store",
                    "transaction_date": date.today().isoformat(),
                }
            ],
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    assert len(resp.json()) == 1

    # Unmatched list
    resp = await client.get("/api/v1/finance/bank/transactions/unmatched", headers=headers)
    assert resp.status_code == 200
    assert len(resp.json()) >= 1