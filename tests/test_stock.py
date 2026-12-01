import uuid as uuid_module
from decimal import Decimal

from httpx import AsyncClient


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _create_purchase(
    client: AsyncClient, headers: dict[str, str]
) -> tuple[str, str, str]:
    """Ta'minotchi + xom ashyo + xarid yaratadi. (purchase_id, raw_id, supplier_id)"""
    resp = await client.post(
        "/api/v1/raw-materials",
        json={"name": f"Bodom-{uuid_module.uuid4().hex[:6]}", "unit": "kg", "shelf_life_days": 180},
        headers=headers,
    )
    raw_id = resp.json()["id"]

    unique_phone = f"+9989{uuid_module.uuid4().int % 10**8:08d}"
    resp = await client.post(
        "/api/v1/suppliers",
        json={
            "name": f"T-{uuid_module.uuid4().hex[:6]}",
            "phone": unique_phone,
            "raw_material_ids": [raw_id],
        },
        headers=headers,
    )
    supplier_id = resp.json()["id"]

    resp = await client.post(
        "/api/v1/purchases",
        json={
            "type": "raw_material",
            "supplier_id": supplier_id,
            "raw_material_id": raw_id,
            "quantity": "10.000",
            "unit_price": "100000.00",
            "payment_type": "cash",
            "paid_amount": "1000000.00",
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"], raw_id, supplier_id


async def test_purchase_updates_balance(client: AsyncClient, owner_token: str) -> None:
    headers = _auth(owner_token)
    purchase_id, raw_id, _ = await _create_purchase(client, headers)

    # Balance should be 10 kg
    resp = await client.get(
        "/api/v1/stock/balances",
        params={"location_type": "raw_material", "item_type": "raw_material", "item_id": raw_id},
        headers=headers,
    )
    assert resp.status_code == 200
    balances = resp.json()
    assert len(balances) == 1
    assert Decimal(balances[0]["quantity"]) == Decimal("10.000")

    # Movements
    resp = await client.get(
        "/api/v1/stock/movements",
        params={"item_type": "raw_material", "item_id": raw_id},
        headers=headers,
    )
    assert resp.status_code == 200
    movements = resp.json()
    assert len(movements) == 1
    assert movements[0]["direction"] == "in"
    assert movements[0]["reference_type"] == "purchase"


async def test_stock_count(client: AsyncClient, owner_token: str) -> None:
    headers = _auth(owner_token)
    _, raw_id, _ = await _create_purchase(client, headers)

    # Count: system 10, counted 8 → difference -2
    resp = await client.post(
        "/api/v1/stock/counts",
        json={
            "location_type": "raw_material",
            "items": [
                {
                    "item_type": "raw_material",
                    "item_id": raw_id,
                    "counted_quantity": "8.000",
                    "reason": "Yo'qotish",
                }
            ],
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    count = resp.json()
    assert count["status"] == "completed"
    assert len(count["items"]) == 1
    assert Decimal(count["items"][0]["difference"]) == Decimal("-2.000")

    # Balance should now be 8 kg
    resp = await client.get(
        "/api/v1/stock/balances",
        params={"location_type": "raw_material", "item_type": "raw_material", "item_id": raw_id},
        headers=headers,
    )
    assert resp.status_code == 200
    assert Decimal(resp.json()[0]["quantity"]) == Decimal("8.000")