from httpx import AsyncClient
from uuid import uuid4


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _create_raw_material(client: AsyncClient, headers: dict[str, str], name: str = "Bodom") -> str:
    resp = await client.post(
        "/api/v1/raw-materials",
        json={"name": name, "unit": "kg", "shelf_life_days": 180},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


async def _create_packaging_material(
    client: AsyncClient, headers: dict[str, str], name: str = "50 g paket", type_: str = "paket"
) -> str:
    resp = await client.post(
        "/api/v1/packaging-materials",
        json={"name": name, "type": type_, "unit_price": "400.00", "min_stock": 500},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


async def test_product_crud(client: AsyncClient, owner_token: str) -> None:
    headers = _auth(owner_token)
    suffix = uuid4().hex[:8]

    raw_id = await _create_raw_material(client, headers, name=f"Bodom-{suffix}")
    pkg_id = await _create_packaging_material(client, headers, name=f"50g-paket-{suffix}")
    etiket_id = await _create_packaging_material(
        client, headers, name=f"etiket-{suffix}", type_="etiket"
    )

    # Create
    resp = await client.post(
        "/api/v1/products",
        json={
            "name": "Bodom 50 g",
            "raw_material_id": raw_id,
            "weight_grams": 50,
            "sale_price": "10000.00",
            "materials": [
                {"packaging_material_id": pkg_id, "quantity": 1},
                {"packaging_material_id": etiket_id, "quantity": 1},
            ],
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    product = resp.json()
    product_id = product["id"]
    assert product["name"] == "Bodom 50 g"
    assert product["weight_grams"] == 50
    assert len(product["materials"]) == 2

    # Duplicate (same raw + weight)
    resp = await client.post(
        "/api/v1/products",
        json={
            "name": "Bodom 50 g (dup)",
            "raw_material_id": raw_id,
            "weight_grams": 50,
        },
        headers=headers,
    )
    assert resp.status_code == 409

    # List with filter
    resp = await client.get(
        "/api/v1/products", params={"raw_material_id": raw_id}, headers=headers
    )
    assert resp.status_code == 200
    assert any(p["id"] == product_id for p in resp.json())

    # Update
    resp = await client.patch(
        f"/api/v1/products/{product_id}",
        json={"sale_price": "12000.00"},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["sale_price"] == "12000.00"

    # Replace materials
    resp = await client.put(
        f"/api/v1/products/{product_id}/materials",
        json=[{"packaging_material_id": pkg_id, "quantity": 1}],
        headers=headers,
    )
    assert resp.status_code == 200
    assert len(resp.json()["materials"]) == 1

    # Archive
    resp = await client.delete(f"/api/v1/products/{product_id}", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["is_active"] is False