import uuid as uuid_module

from httpx import AsyncClient


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def test_sync_push_and_pull(
    client: AsyncClient, owner_token: str, agent_token: str
) -> None:
    agent_headers = _auth(agent_token)

    # Push an event
    event_id = str(uuid_module.uuid4())
    resp = await client.post(
        "/api/v1/sync/events",
        json={
            "device_id": "device-001",
            "events": [
                {
                    "event_id": event_id,
                    "event_type": "sale.created",
                    "payload": {
                        "aggregate_id": str(uuid_module.uuid4()),
                        "note": "Offline test",
                    },
                }
            ],
        },
        headers=agent_headers,
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["total"] == 1
    assert data["applied"] == 1

    # Duplicate
    resp = await client.post(
        "/api/v1/sync/events",
        json={
            "device_id": "device-001",
            "events": [
                {
                    "event_id": event_id,
                    "event_type": "sale.created",
                    "payload": {"aggregate_id": str(uuid_module.uuid4())},
                }
            ],
        },
        headers=agent_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["duplicates"] == 1

    # Status
    resp = await client.get("/api/v1/sync/status", headers=agent_headers)
    assert resp.status_code == 200
    assert "pending_count" in resp.json()

    # Pull
    resp = await client.get("/api/v1/sync/pull", headers=agent_headers)
    assert resp.status_code == 200
    assert "events" in resp.json()
    assert "next_since" in resp.json()


async def test_sync_conflict_handling(
    client: AsyncClient, owner_token: str
) -> None:
    headers = _auth(owner_token)

    # List conflicts
    resp = await client.get("/api/v1/sync/conflicts", headers=headers)
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)