import uuid as uuid_module
from decimal import Decimal

from httpx import AsyncClient


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def test_agent_day_and_custody(
    client: AsyncClient, owner_token: str
) -> None:
    """Agent yuklashni qabul qilgandan keyin "mening kunim" va zimma ishlaydi."""
    from tests.test_loadings import _setup_finished_goods

    owner_headers = _auth(owner_token)

    # Owner product + agent yaratadi
    product_id, agent_id, agent_token = await _setup_finished_goods(client, owner_headers)
    agent_headers = _auth(agent_token)

    # Owner yuklash yaratadi
    resp = await client.post(
        "/api/v1/loadings",
        json={
            "agent_id": agent_id,
            "items": [{"product_id": product_id, "quantity": 50}],
        },
        headers=owner_headers,
    )
    assert resp.status_code == 201, resp.text
    loading_id = resp.json()["id"]

    # Agent o'z tokeni bilan tasdiqlaydi
    resp = await client.post(
        f"/api/v1/loadings/{loading_id}/accept",
        json={"confirmation_type": "agent"},
        headers=agent_headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "accepted"

    # Agent "mening kunim"
    resp = await client.get("/api/v1/agent/day", headers=agent_headers)
    assert resp.status_code == 200, resp.text
    day = resp.json()
    assert day["total_loadings_count"] == 1
    assert day["total_items_loaded"] == 50
    assert day["total_items_in_custody"] == 50

    # Agent zimma
    resp = await client.get("/api/v1/agent/custody", headers=agent_headers)
    assert resp.status_code == 200
    custody = resp.json()
    assert len(custody) == 1
    assert custody[0]["quantity"] == 50

    # Agent marshrut (bo'sh, chunki do'kon biriktirilmagan)
    resp = await client.get("/api/v1/agent/route", headers=agent_headers)
    assert resp.status_code == 200
    assert resp.json() == []

    # Agent performance
    resp = await client.get("/api/v1/agent/performance", headers=agent_headers)
    assert resp.status_code == 200
    perf = resp.json()
    assert perf["total_sales_amount"] == "0.00"