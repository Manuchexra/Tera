import uuid as uuid_module

from httpx import AsyncClient


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _create_raw_material(client: AsyncClient, headers: dict[str, str], name: str) -> str:
    resp = await client.post(
        "/api/v1/raw-materials",
        json={"name": name, "unit": "kg", "shelf_life_days": 180},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


async def test_supplier_crud(client: AsyncClient, owner_token: str) -> None:
    headers = _auth(owner_token)
    suffix = uuid_module.uuid4().hex[:8]

    bodom_id = await _create_raw_material(client, headers, name=f"Bodom-S-{suffix}")
    pista_id = await _create_raw_material(client, headers, name=f"Pista-S-{suffix}")

    unique_phone = f"+9989{uuid_module.uuid4().int % 10**8:08d}"

    # Create with two raw materials
    resp = await client.post(
        "/api/v1/suppliers",
        json={
            "name": "Ali aka",
            "phone": unique_phone,
            "address": "Chorsu bozori, 12-do'kon",
            "raw_material_ids": [bodom_id, pista_id],
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    supplier = resp.json()
    supplier_id = supplier["id"]
    assert supplier["name"] == "Ali aka"
    assert set(supplier["raw_material_ids"]) == {bodom_id, pista_id}

    # Duplicate phone
    resp = await client.post(
        "/api/v1/suppliers",
        json={"name": "Boshqa Ali", "phone": unique_phone},
        headers=headers,
    )
    assert resp.status_code == 409

    # List
    resp = await client.get("/api/v1/suppliers", headers=headers)
    assert resp.status_code == 200
    assert any(s["id"] == supplier_id for s in resp.json())

    # Get
    resp = await client.get(f"/api/v1/suppliers/{supplier_id}", headers=headers)
    assert resp.status_code == 200
    assert set(resp.json()["raw_material_ids"]) == {bodom_id, pista_id}

    # Update phone
    new_phone = f"+9989{uuid_module.uuid4().int % 10**8:08d}"
    resp = await client.patch(
        f"/api/v1/suppliers/{supplier_id}",
        json={"phone": new_phone},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["phone"] == new_phone

    # Replace raw materials (only bodom now)
    resp = await client.put(
        f"/api/v1/suppliers/{supplier_id}/raw-materials",
        json=[bodom_id],
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["raw_material_ids"] == [bodom_id]

    # Non-existent raw material
    resp = await client.put(
        f"/api/v1/suppliers/{supplier_id}/raw-materials",
        json=[str(uuid_module.uuid4())],
        headers=headers,
    )
    assert resp.status_code == 404

    # Archive
    resp = await client.delete(f"/api/v1/suppliers/{supplier_id}", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["is_active"] is False