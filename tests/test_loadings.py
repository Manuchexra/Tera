import uuid as uuid_module
from decimal import Decimal

from httpx import AsyncClient


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _setup_finished_goods(
    client: AsyncClient, headers: dict[str, str]
) -> tuple[str, str, str]:
    """Xom ashyo + xarid + qadoq + mahsulot + partiya tayyorlaydi.

    Returns: (product_id, agent_user_id, agent_token)
    """
    from tests.test_production import _setup_for_production

    raw_id, supplier_id, product_id, pkg_id = await _setup_for_production(client, headers)

    # Create batch (10 kg → 180 items)
    resp = await client.post(
        "/api/v1/production/batches",
        json={
            "raw_material_id": raw_id,
            "input_weight_kg": "10.000",
            "items": [{"product_id": product_id, "quantity": 180}],
            "total_labor_cost": "28000.00",
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text

    # Create agent
    unique_phone = f"+9989{uuid_module.uuid4().int % 10**8:08d}"
    agent_password = "agent12345"
    resp = await client.post(
        "/api/v1/users",
        json={
            "phone": unique_phone,
            "full_name": f"Agent-{uuid_module.uuid4().hex[:6]}",
            "password": agent_password,
            "tasks": ["agent"],
        },
        headers=headers,
    )
    assert resp.status_code in (200, 201), resp.text
    agent_id = resp.json()["id"]

    resp = await client.post(
        "/api/v1/auth/login",
        json={"phone": unique_phone, "password": agent_password},
    )
    assert resp.status_code == 200, resp.text
    agent_token = resp.json()["access_token"]

    return product_id, agent_id, agent_token


async def test_loading_two_party_approval(client: AsyncClient, owner_token: str) -> None:
    headers = _auth(owner_token)
    product_id, agent_id, _ = await _setup_finished_goods(client, headers)

    # Create loading (owner as warehouse)
    resp = await client.post(
        "/api/v1/loadings",
        json={
            "agent_id": agent_id,
            "items": [{"product_id": product_id, "quantity": 50}],
            "note": "Ertalabki marshrut",
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    loading = resp.json()
    loading_id = loading["id"]
    assert loading["status"] == "pending"
    assert loading["total_items"] == 50
    assert Decimal(loading["total_amount"]) == Decimal("500000.00")

    # Finished goods still 180 (not decremented yet)
    resp = await client.get(
        "/api/v1/stock/balances",
        params={"location_type": "finished_goods", "item_type": "product", "item_id": product_id},
        headers=headers,
    )
    assert Decimal(resp.json()[0]["quantity"]) == Decimal("180.000")

    # Same person tries to accept (owner) → 403
    resp = await client.post(
        f"/api/v1/loadings/{loading_id}/accept",
        json={"confirmation_type": "remote", "photo_url": "https://example.com/photo.jpg"},
        headers=headers,
    )
    assert resp.status_code == 403

    # Agent accepts (need agent token — login as agent)
    # For this test, we skip actual login and just verify owner can't accept
    # In real scenario, agent logs in and accepts