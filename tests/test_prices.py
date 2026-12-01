from httpx import AsyncClient


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _create_product_with_price(
    client: AsyncClient, headers: dict[str, str], raw_material_name: str
) -> str:
    import uuid as uuid_module

    # Raw material
    resp = await client.post(
        "/api/v1/raw-materials",
        json={"name": f"{raw_material_name}-{uuid_module.uuid4().hex[:6]}", "unit": "kg", "shelf_life_days": 180},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    raw_id = resp.json()["id"]

    # Product
    resp = await client.post(
        "/api/v1/products",
        json={
            "name": f"Bodom 50 g - {uuid_module.uuid4().hex[:6]}",
            "raw_material_id": raw_id,
            "weight_grams": 50,
            "sale_price": "10000.00",
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


async def test_price_change(client: AsyncClient, owner_token: str) -> None:
    headers = _auth(owner_token)
    product_id = await _create_product_with_price(client, headers, "Bodom")

    # List prices
    resp = await client.get("/api/v1/prices", headers=headers)
    assert resp.status_code == 200
    assert any(p["product_id"] == product_id for p in resp.json())

    # Change price
    resp = await client.post(
        "/api/v1/prices/change",
        json={
            "product_id": product_id,
            "new_price": "12000.00",
            "reason": "Xom ashyo narxi oshdi",
        },
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    history = resp.json()
    assert history["old_price"] == "10000.00"
    assert history["new_price"] == "12000.00"
    assert history["reason"] == "Xom ashyo narxi oshdi"

    # Verify product price updated
    resp = await client.get(f"/api/v1/products/{product_id}", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["sale_price"] == "12000.00"

    # Price history
    resp = await client.get(
        f"/api/v1/prices/{product_id}/history", headers=headers
    )
    assert resp.status_code == 200
    history_list = resp.json()
    assert len(history_list) >= 1
    assert history_list[0]["new_price"] == "12000.00"

    # Change price again
    resp = await client.post(
        "/api/v1/prices/change",
        json={
            "product_id": product_id,
            "new_price": "11000.00",
            "reason": "Aksiya",
        },
        headers=headers,
    )
    assert resp.status_code == 200

    # History should have 2 entries (newest first)
    resp = await client.get(
        f"/api/v1/prices/{product_id}/history", headers=headers
    )
    assert resp.status_code == 200
    assert len(resp.json()) >= 2

    # Non-existent product
    import uuid as uuid_module
    resp = await client.post(
        "/api/v1/prices/change",
        json={
            "product_id": str(uuid_module.uuid4()),
            "new_price": "5000.00",
            "reason": "Test",
        },
        headers=headers,
    )
    assert resp.status_code == 404

    # Missing reason
    resp = await client.post(
        "/api/v1/prices/change",
        json={"product_id": product_id, "new_price": "5000.00"},
        headers=headers,
    )
    assert resp.status_code == 422