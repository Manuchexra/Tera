from httpx import AsyncClient
from uuid import uuid4


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def test_packaging_material_crud(client: AsyncClient, owner_token: str) -> None:
    headers = _auth(owner_token)
    name = f"50 g paket {uuid4().hex[:8]}"

    # Create
    resp = await client.post(
        "/api/v1/packaging-materials",
        json={
            "name": name,
            "type": "paket",
            "unit_price": "400.00",
            "min_stock": 500,
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    material = resp.json()
    material_id = material["id"]
    assert material["name"] == name
    assert material["type"] == "paket"
    assert material["min_stock"] == 500

    # List with filter
    resp = await client.get(
        "/api/v1/packaging-materials", params={"type": "paket"}, headers=headers
    )
    assert resp.status_code == 200
    assert any(m["id"] == material_id for m in resp.json())

    # Get
    resp = await client.get(f"/api/v1/packaging-materials/{material_id}", headers=headers)
    assert resp.status_code == 200

    # Update
    resp = await client.patch(
        f"/api/v1/packaging-materials/{material_id}",
        json={"min_stock": 1000},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["min_stock"] == 1000

    # Duplicate
    resp = await client.post(
        "/api/v1/packaging-materials",
        json={"name": name, "unit_price": "500.00"},
        headers=headers,
    )
    assert resp.status_code == 409

    # Archive
    resp = await client.delete(
        f"/api/v1/packaging-materials/{material_id}", headers=headers
    )
    assert resp.status_code == 200
    assert resp.json()["is_active"] is False