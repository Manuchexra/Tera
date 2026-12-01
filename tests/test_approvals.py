import uuid as uuid_module
from decimal import Decimal

from httpx import AsyncClient


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def test_approvals_flow(client: AsyncClient, owner_token: str) -> None:
    headers = _auth(owner_token)

    # Create approval (stock_count type)
    resp = await client.post(
        "/api/v1/approvals",
        json={
            "type": "stock_count",
            "reference_type": "stock_count",
            "reference_id": str(uuid_module.uuid4()),
            "request_note": "Inventar farqi aniqlandi",
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    approval = resp.json()
    approval_id = approval["id"]
    assert approval["status"] == "pending"
    assert approval["type"] == "stock_count"

    # List pending
    resp = await client.get(
        "/api/v1/approvals", params={"status": "pending"}, headers=headers
    )
    assert resp.status_code == 200
    assert any(a["id"] == approval_id for a in resp.json())

    # Get
    resp = await client.get(f"/api/v1/approvals/{approval_id}", headers=headers)
    assert resp.status_code == 200

    # Approve
    resp = await client.post(
        f"/api/v1/approvals/{approval_id}/approve",
        json={"resolution_note": "Farq asosli, tasdiqlandi"},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "approved"

    # Try to approve again → 409
    resp = await client.post(
        f"/api/v1/approvals/{approval_id}/approve",
        json={"resolution_note": "Yana"},
        headers=headers,
    )
    assert resp.status_code == 409


async def test_approvals_decline(client: AsyncClient, owner_token: str) -> None:
    headers = _auth(owner_token)

    resp = await client.post(
        "/api/v1/approvals",
        json={
            "type": "credit_exception",
            "reference_type": "sale",
            "reference_id": str(uuid_module.uuid4()),
            "request_note": "Limitdan oshish",
        },
        headers=headers,
    )
    assert resp.status_code == 201
    approval_id = resp.json()["id"]

    resp = await client.post(
        f"/api/v1/approvals/{approval_id}/decline",
        json={"resolution_note": "Rad etildi, limit yetarli emas"},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "declined"


async def test_open_tasks(client: AsyncClient, owner_token: str) -> None:
    headers = _auth(owner_token)

    # Create one approval
    resp = await client.post(
        "/api/v1/approvals",
        json={
            "type": "write_off",
            "reference_type": "production_batch",
            "reference_id": str(uuid_module.uuid4()),
            "request_note": "Muddati o'tgan tovar",
        },
        headers=headers,
    )
    assert resp.status_code == 201

    # Get open tasks
    resp = await client.get("/api/v1/tasks/open", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 1
    assert any(item["type"] == "approval" for item in data["items"])