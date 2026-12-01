import uuid as uuid_module
from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy import text

from app.core.database import SessionLocal


@pytest.fixture(autouse=True)
async def reset_telegram_state() -> None:
    async with SessionLocal() as db:
        await db.execute(
            text(
                "TRUNCATE TABLE telegram_objections, telegram_messages, telegram_links "
                "RESTART IDENTITY CASCADE"
            )
        )
        await db.commit()


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def test_telegram_link_and_objection(
    client: AsyncClient, owner_token: str, agent_token: str
) -> None:
    from tests.test_sales import _setup_for_sale

    owner_headers = _auth(owner_token)

    product_id, store_id, agent_token = await _setup_for_sale(client, owner_token)
    agent_headers = _auth(agent_token)

    # Link store to Telegram
    resp = await client.post(
        f"/api/v1/telegram/stores/{store_id}/link",
        params={"chat_id": "123456789", "username": "test_shop"},
        headers=owner_headers,
    )
    assert resp.status_code == 200, resp.text
    link = resp.json()
    assert link["store_id"] == store_id
    assert link["chat_id"] == "123456789"

    # Create sale
    resp = await client.post(
        "/api/v1/sales",
        json={
            "store_id": store_id,
            "items": [{"product_id": product_id, "quantity": 5}],
            "paid_cash": "50000.00",
        },
        headers=agent_headers,
    )
    assert resp.status_code == 201, resp.text
    sale_id = resp.json()["id"]

    # Create objection
    resp = await client.post(
        "/api/v1/telegram/objections",
        json={
            "store_id": store_id,
            "sale_id": sale_id,
            "text": "Men bu tovarni olmaganman",
        },
        headers=owner_headers,
    )
    assert resp.status_code == 201, resp.text
    obj = resp.json()
    obj_id = obj["id"]
    assert obj["status"] == "pending"

    # List objections
    resp = await client.get("/api/v1/telegram/objections", headers=owner_headers)
    assert resp.status_code == 200
    assert any(o["id"] == obj_id for o in resp.json())

    # Resolve
    resp = await client.post(
        f"/api/v1/telegram/objections/{obj_id}/resolve",
        json={"status": "accepted", "resolution_note": "E'tiroz asosli, qaytim qilindi"},
        headers=owner_headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "accepted"


async def test_telegram_webhook_start(
    client: AsyncClient, owner_token: str, agent_token: str
) -> None:
    from tests.test_sales import _setup_for_sale

    owner_headers = _auth(owner_token)

    product_id, store_id, agent_id = await _setup_for_sale(client, owner_token)

    # Link
    resp = await client.post(
        f"/api/v1/telegram/stores/{store_id}/link",
        params={"chat_id": "987654321", "username": "test_shop2"},
        headers=owner_headers,
    )
    assert resp.status_code == 200

    # Send /start via webhook
    resp = await client.post(
        "/api/v1/telegram/webhook",
        json={
            "update_id": 1,
            "message": {
                "message_id": 1,
                "chat": {"id": 987654321},
                "text": "/start",
            },
        },
    )
    assert resp.status_code == 200
    assert resp.json()["ok"] is True