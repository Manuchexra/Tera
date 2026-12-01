import uuid as uuid_module
from decimal import Decimal

from httpx import AsyncClient


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _setup_for_production(
    client: AsyncClient, headers: dict[str, str]
) -> tuple[str, str, str, str]:
    """Xom ashyo + ta'minotchi + xarid + qadoq material + mahsulot tayyorlaydi.

    Returns: (raw_id, purchase_id, product_id, packaging_id)
    """
    # Raw material
    resp = await client.post(
        "/api/v1/raw-materials",
        json={"name": f"Bodom-{uuid_module.uuid4().hex[:6]}", "unit": "kg", "shelf_life_days": 180},
        headers=headers,
    )
    raw_id = resp.json()["id"]

    # Supplier
    unique_phone = f"+9989{uuid_module.uuid4().int % 10**8:08d}"
    resp = await client.post(
        "/api/v1/suppliers",
        json={"name": f"T-{uuid_module.uuid4().hex[:6]}", "phone": unique_phone, "raw_material_ids": [raw_id]},
        headers=headers,
    )
    supplier_id = resp.json()["id"]

    # Purchase 10 kg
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

    # Packaging material
    resp = await client.post(
        "/api/v1/packaging-materials",
        json={
            "name": f"50g paket-{uuid_module.uuid4().hex[:6]}",
            "type": "paket",
            "unit_price": "400.00",
            "min_stock": 0,
        },
        headers=headers,
    )
    pkg_id = resp.json()["id"]

    # Packaging purchase 1000 dona
    resp = await client.post(
        "/api/v1/purchases",
        json={
            "type": "packaging_material",
            "supplier_id": supplier_id,
            "packaging_material_id": pkg_id,
            "quantity": "1000",
            "unit_price": "400.00",
            "payment_type": "cash",
            "paid_amount": "400000.00",
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text

    # Product
    resp = await client.post(
        "/api/v1/products",
        json={
            "name": f"Bodom 50g-{uuid_module.uuid4().hex[:6]}",
            "raw_material_id": raw_id,
            "weight_grams": 50,
            "sale_price": "10000.00",
            "materials": [{"packaging_material_id": pkg_id, "quantity": 1}],
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    product_id = resp.json()["id"]

    return raw_id, supplier_id, product_id, pkg_id


async def test_production_batch(client: AsyncClient, owner_token: str) -> None:
    headers = _auth(owner_token)
    raw_id, _, product_id, pkg_id = await _setup_for_production(client, headers)

    # Create batch: 10 kg → 180 × 50g = 9 kg, shortfall 1 kg = 10%
    resp = await client.post(
        "/api/v1/production/batches",
        json={
            "raw_material_id": raw_id,
            "input_weight_kg": "10.000",
            "waste_weight_kg": "0.000",
            "items": [{"product_id": product_id, "quantity": 180}],
            "workers": "Ali, Vali",
            "work_duration_minutes": 120,
            "total_labor_cost": "28000.00",
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    batch = resp.json()
    assert batch["batch_number"].startswith("B-")
    assert Decimal(batch["shortfall_kg"]) == Decimal("1.000")
    assert Decimal(batch["shortfall_percent"]) == Decimal("10.0000")
    assert len(batch["items"]) == 1
    assert batch["items"][0]["quantity"] == 180
    assert len(batch["materials"]) == 1

    # Stock checks
    resp = await client.get(
        "/api/v1/stock/balances",
        params={"location_type": "raw_material", "item_type": "raw_material", "item_id": raw_id},
        headers=headers,
    )
    assert Decimal(resp.json()[0]["quantity"]) == Decimal("0.000")

    resp = await client.get(
        "/api/v1/stock/balances",
        params={
            "location_type": "packaging_material",
            "item_type": "packaging_material",
            "item_id": pkg_id,
        },
        headers=headers,
    )
    assert Decimal(resp.json()[0]["quantity"]) == Decimal("820.000")

    resp = await client.get(
        "/api/v1/stock/balances",
        params={
            "location_type": "finished_goods",
            "item_type": "product",
            "item_id": product_id,
        },
        headers=headers,
    )
    assert Decimal(resp.json()[0]["quantity"]) == Decimal("180.000")

    # List and get
    resp = await client.get("/api/v1/production/batches", headers=headers)
    assert resp.status_code == 200
    assert len(resp.json()) >= 1

    resp = await client.get(f"/api/v1/production/batches/{batch['id']}", headers=headers)
    assert resp.status_code == 200

    # Insufficient raw material
    resp = await client.post(
        "/api/v1/production/batches",
        json={
            "raw_material_id": raw_id,
            "input_weight_kg": "5.000",
            "items": [{"product_id": product_id, "quantity": 10}],
        },
        headers=headers,
    )
    assert resp.status_code == 409