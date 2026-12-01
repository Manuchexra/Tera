from httpx import AsyncClient
from uuid import uuid4


async def _login_owner(client: AsyncClient) -> str:
    resp = await client.post(
        "/api/v1/auth/login",
        json={"phone": "+998901234567", "password": "changeme123"},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def test_raw_material_crud(client: AsyncClient, owner_token: str) -> None:
    headers = _auth(owner_token)
    name = f"Bodom {uuid4().hex[:8]}"

    # Create
    resp = await client.post(
        "/api/v1/raw-materials",
        json={"name": name, "unit": "kg", "shelf_life_days": 180},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    material = resp.json()
    material_id = material["id"]
    assert material["name"] == name
    assert material["unit"] == "kg"
    assert material["is_active"] is True

    # List
    resp = await client.get("/api/v1/raw-materials", headers=headers)
    assert resp.status_code == 200
    assert any(m["id"] == material_id for m in resp.json())

    # Get
    resp = await client.get(f"/api/v1/raw-materials/{material_id}", headers=headers)
    assert resp.status_code == 200

    # Update
    resp = await client.patch(
        f"/api/v1/raw-materials/{material_id}",
        json={"shelf_life_days": 365},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["shelf_life_days"] == 365

    # Duplicate name
    resp = await client.post(
        "/api/v1/raw-materials",
        json={"name": name, "unit": "kg", "shelf_life_days": 180},
        headers=headers,
    )
    assert resp.status_code == 409

    # Archive
    resp = await client.delete(f"/api/v1/raw-materials/{material_id}", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["is_active"] is False