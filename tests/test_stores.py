from httpx import AsyncClient


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _create_agent(client: AsyncClient, headers: dict[str, str], phone: str) -> str:
    """Agent vazifasiga ega foydalanuvchi yaratadi."""
    import uuid as uuid_module

    resp = await client.post(
        "/api/v1/users",
        json={
            "phone": phone,
            "full_name": f"Agent-{uuid_module.uuid4().hex[:6]}",
            "password": "agent12345",
            "tasks": ["agent"],
        },
        headers=headers,
    )
    assert resp.status_code in (200, 201), resp.text
    return resp.json()["id"]


async def test_store_crud(client: AsyncClient, owner_token: str) -> None:
    import uuid as uuid_module

    headers = _auth(owner_token)

    unique_phone = f"+9989{uuid_module.uuid4().int % 10**8:08d}"
    agent_id = await _create_agent(client, headers, unique_phone)

    # Create
    resp = await client.post(
        "/api/v1/stores",
        json={
            "name": "Yong'oq do'koni",
            "address": "Chilonzor, 5-mavze",
            "latitude": 41.2857,
            "longitude": 69.2035,
            "contact_name": "Akmal aka",
            "phone": unique_phone,
            "language": "uz",
            "credit_limit": "2000000.00",
            "debt_term_days": 14,
            "discount_percent": "0.00",
            "assigned_agent_id": agent_id,
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    store = resp.json()
    store_id = store["id"]
    assert store["name"] == "Yong'oq do'koni"
    assert store["assigned_agent_id"] == agent_id
    assert store["latitude"] == 41.2857

    # List with filter
    resp = await client.get(
        "/api/v1/stores", params={"assigned_agent_id": agent_id}, headers=headers
    )
    assert resp.status_code == 200
    assert any(s["id"] == store_id for s in resp.json())

    # Get
    resp = await client.get(f"/api/v1/stores/{store_id}", headers=headers)
    assert resp.status_code == 200

    # Update
    resp = await client.patch(
        f"/api/v1/stores/{store_id}",
        json={"credit_limit": "3000000.00"},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["credit_limit"] == "3000000.00"

    # Set location
    resp = await client.patch(
        f"/api/v1/stores/{store_id}/location",
        json={"latitude": 41.30, "longitude": 69.25},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["latitude"] == 41.30

    # Non-agent assigned
    resp = await client.patch(
        f"/api/v1/stores/{store_id}",
        json={"assigned_agent_id": "00000000-0000-0000-0000-000000000000"},
        headers=headers,
    )
    assert resp.status_code == 404

    # Archive
    resp = await client.delete(f"/api/v1/stores/{store_id}", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["is_active"] is False