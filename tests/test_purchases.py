import uuid as uuid_module
from decimal import Decimal

from httpx import AsyncClient


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _create_supplier_with_raw(
    client: AsyncClient, headers: dict[str, str]
) -> tuple[str, str]:
    """Ta'minotchi va xom ashyo yaratadi, (supplier_id, raw_material_id) qaytaradi."""
    resp = await client.post(
        "/api/v1/raw-materials",
        json={"name": f"Bodom-{uuid_module.uuid4().hex[:6]}", "unit": "kg", "shelf_life_days": 180},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    raw_id = resp.json()["id"]

    unique_phone = f"+9989{uuid_module.uuid4().int % 10**8:08d}"
    resp = await client.post(
        "/api/v1/suppliers",
        json={
            "name": f"Ta'minotchi-{uuid_module.uuid4().hex[:6]}",
            "phone": unique_phone,
            "raw_material_ids": [raw_id],
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"], raw_id


async def _create_supplier_with_packaging(
    client: AsyncClient, headers: dict[str, str]
) -> tuple[str, str]:
    resp = await client.post(
        "/api/v1/packaging-materials",
        json={
            "name": f"50g paket-{uuid_module.uuid4().hex[:6]}",
            "type": "paket",
            "unit_price": "400.00",
            "min_stock": 500,
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    pkg_id = resp.json()["id"]

    unique_phone = f"+9989{uuid_module.uuid4().int % 10**8:08d}"
    resp = await client.post(
        "/api/v1/suppliers",
        json={
            "name": f"Qadoqchi-{uuid_module.uuid4().hex[:6]}",
            "phone": unique_phone,
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"], pkg_id


async def test_raw_material_purchase(client: AsyncClient, owner_token: str) -> None:
    headers = _auth(owner_token)
    supplier_id, raw_id = await _create_supplier_with_raw(client, headers)

    # Create purchase
    resp = await client.post(
        "/api/v1/purchases",
        json={
            "type": "raw_material",
            "supplier_id": supplier_id,
            "raw_material_id": raw_id,
            "quantity": "10.000",
            "unit_price": "100000.00",
            "road_expense": "10000.00",
            "payment_type": "cash",
            "paid_amount": "1010000.00",
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    purchase = resp.json()
    assert purchase["type"] == "raw_material"
    assert Decimal(purchase["total_amount"]) == Decimal("1000000.00")
    assert Decimal(purchase["debt_amount"]) == Decimal("0.00")
    assert Decimal(purchase["landed_cost"]) == Decimal("101000.00")

    # Partial debt
    resp = await client.post(
        "/api/v1/purchases",
        json={
            "type": "raw_material",
            "supplier_id": supplier_id,
            "raw_material_id": raw_id,
            "quantity": "5.000",
            "unit_price": "100000.00",
            "payment_type": "debt",
            "paid_amount": "200000.00",
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    p2 = resp.json()
    assert Decimal(p2["debt_amount"]) == Decimal("300000.00")

    # List
    resp = await client.get(
        "/api/v1/purchases", params={"type": "raw_material"}, headers=headers
    )
    assert resp.status_code == 200
    assert len(resp.json()) >= 2

    # Invalid: packaging purchase with road_expense
    supplier_pkg_id, pkg_id = await _create_supplier_with_packaging(client, headers)
    resp = await client.post(
        "/api/v1/purchases",
        json={
            "type": "packaging_material",
            "supplier_id": supplier_pkg_id,
            "packaging_material_id": pkg_id,
            "quantity": "1000",
            "unit_price": "400.00",
            "road_expense": "5000.00",
            "payment_type": "cash",
            "paid_amount": "400000.00",
        },
        headers=headers,
    )
    assert resp.status_code == 422