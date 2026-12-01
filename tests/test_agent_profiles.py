from httpx import AsyncClient


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _create_agent_user(client: AsyncClient, headers: dict[str, str], phone: str) -> str:
    resp = await client.post(
        "/api/v1/users",
        json={
            "phone": phone,
            "full_name": "Agent Test",
            "password": "agent12345",
            "tasks": ["agent"],
        },
        headers=headers,
    )
    assert resp.status_code in (200, 201), resp.text
    return resp.json()["id"]


async def test_agent_profile_crud(client: AsyncClient, owner_token: str) -> None:
    import uuid as uuid_module

    headers = _auth(owner_token)
    unique_phone = f"+9989{uuid_module.uuid4().int % 10**8:08d}"
    agent_user_id = await _create_agent_user(client, headers, unique_phone)

    # Create
    resp = await client.post(
        "/api/v1/agent-profiles",
        json={
            "user_id": agent_user_id,
            "discount_limit_percent": "5.00",
            "bonus_percent": "2.00",
            "default_route": "Chilonzor - Yunusobod",
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    profile = resp.json()
    profile_id = profile["id"]
    assert profile["user_id"] == agent_user_id
    assert profile["bonus_percent"] == "2.00"

    # Duplicate
    resp = await client.post(
        "/api/v1/agent-profiles",
        json={"user_id": agent_user_id},
        headers=headers,
    )
    assert resp.status_code == 409

    # List
    resp = await client.get("/api/v1/agent-profiles", headers=headers)
    assert resp.status_code == 200
    assert any(p["id"] == profile_id for p in resp.json())

    # Get
    resp = await client.get(f"/api/v1/agent-profiles/{profile_id}", headers=headers)
    assert resp.status_code == 200

    # Get by user
    resp = await client.get(
        f"/api/v1/agent-profiles/by-user/{agent_user_id}", headers=headers
    )
    assert resp.status_code == 200
    assert resp.json()["id"] == profile_id

    # Update
    resp = await client.patch(
        f"/api/v1/agent-profiles/{profile_id}",
        json={"bonus_percent": "3.50", "default_route": "Yunusobod"},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["bonus_percent"] == "3.50"

    # Non-agent user
    resp = await client.post(
        "/api/v1/agent-profiles",
        json={"user_id": "00000000-0000-0000-0000-000000000000"},
        headers=headers,
    )
    assert resp.status_code == 404

    # Delete
    resp = await client.delete(f"/api/v1/agent-profiles/{profile_id}", headers=headers)
    assert resp.status_code == 204

    # Verify deleted
    resp = await client.get(f"/api/v1/agent-profiles/{profile_id}", headers=headers)
    assert resp.status_code == 404