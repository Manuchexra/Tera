import uuid as uuid_module
from datetime import date
from decimal import Decimal

from httpx import AsyncClient


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def test_day_closing_full_flow(
    client: AsyncClient, owner_token: str
) -> None:
    from tests.test_sales import _setup_for_sale

    owner_headers = _auth(owner_token)
    product_id, store_id, agent_token = await _setup_for_sale(client, owner_token)
    agent_headers = _auth(agent_token)

    # Sale: 10 dona cash = 100 000
    resp = await client.post(
        "/api/v1/sales",
        json={
            "store_id": store_id,
            "items": [{"product_id": product_id, "quantity": 10}],
            "paid_cash": "100000.00",
        },
        headers=agent_headers,
    )
    assert resp.status_code == 201, resp.text

    # Preview
    resp = await client.get("/api/v1/day-closings/preview", headers=agent_headers)
    assert resp.status_code == 200, resp.text
    preview = resp.json()
    assert Decimal(preview["expected_cash"]) == Decimal("100000.00")
    assert len(preview["items"]) == 1
    assert preview["items"][0]["sold_quantity"] == 10
    assert preview["items"][0]["closing_quantity"] == 40  # 50 loaded - 10 sold

    # Submit
    item = preview["items"][0]
    resp = await client.post(
        "/api/v1/day-closings/submit",
        json={
            "closing_date": date.today().isoformat(),
            "items": [
                {
                    "product_id": item["product_id"],
                    "counted_quantity": item["closing_quantity"],
                }
            ],
            "counted_cash": "100000.00",
            "road_expense": "0.00",
        },
        headers=agent_headers,
    )
    assert resp.status_code == 201, resp.text
    dc = resp.json()
    dc_id = dc["id"]
    assert dc["status"] == "submitted"
    assert Decimal(dc["cash_difference"]) == Decimal("0.00")

    # Receive (owner as accountant)
    resp = await client.post(
        f"/api/v1/day-closings/{dc_id}/receive",
        json={"counted_cash": "100000.00"},
        headers=owner_headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "received"

    # Finalize (owner)
    resp = await client.post(
        f"/api/v1/day-closings/{dc_id}/finalize",
        json={},
        headers=owner_headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "finalized"


async def test_day_closing_product_mismatch(
    client: AsyncClient, owner_token: str
) -> None:
    from tests.test_sales import _setup_for_sale

    product_id, store_id, agent_token = await _setup_for_sale(client, owner_token)
    agent_headers = _auth(agent_token)

    resp = await client.post(
        "/api/v1/sales",
        json={
            "store_id": store_id,
            "items": [{"product_id": product_id, "quantity": 5}],
            "paid_cash": "50000.00",
        },
        headers=agent_headers,
    )
    assert resp.status_code == 201

    resp = await client.get("/api/v1/day-closings/preview", headers=agent_headers)
    preview = resp.json()
    item = preview["items"][0]

    # Submit with wrong counted quantity → 409
    resp = await client.post(
        "/api/v1/day-closings/submit",
        json={
            "closing_date": date.today().isoformat(),
            "items": [
                {
                    "product_id": item["product_id"],
                    "counted_quantity": item["closing_quantity"] - 1,
                }
            ],
            "counted_cash": "50000.00",
        },
        headers=agent_headers,
    )
    assert resp.status_code == 409


async def test_day_closing_cash_diff_requires_note(
    client: AsyncClient, owner_token: str
) -> None:
    from tests.test_sales import _setup_for_sale

    product_id, store_id, agent_token = await _setup_for_sale(client, owner_token)
    agent_headers = _auth(agent_token)

    resp = await client.post(
        "/api/v1/sales",
        json={
            "store_id": store_id,
            "items": [{"product_id": product_id, "quantity": 10}],
            "paid_cash": "100000.00",
        },
        headers=agent_headers,
    )
    assert resp.status_code == 201

    resp = await client.get("/api/v1/day-closings/preview", headers=agent_headers)
    preview = resp.json()
    item = preview["items"][0]

    # Cash diff without note → 409
    resp = await client.post(
        "/api/v1/day-closings/submit",
        json={
            "closing_date": date.today().isoformat(),
            "items": [
                {"product_id": item["product_id"], "counted_quantity": item["closing_quantity"]}
            ],
            "counted_cash": "99000.00",  # 1000 less
        },
        headers=agent_headers,
    )
    assert resp.status_code == 409

    # With note → 201
    resp = await client.post(
        "/api/v1/day-closings/submit",
        json={
            "closing_date": date.today().isoformat(),
            "items": [
                {"product_id": item["product_id"], "counted_quantity": item["closing_quantity"]}
            ],
            "counted_cash": "99000.00",
            "cash_note": "Maydalash xatosi",
        },
        headers=agent_headers,
    )
    assert resp.status_code == 201
    assert Decimal(resp.json()["cash_difference"]) == Decimal("-1000.00")