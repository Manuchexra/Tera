import uuid as uuid_module
from decimal import Decimal

from httpx import AsyncClient


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _setup_for_sale(
    client: AsyncClient,
    owner_token: str,
    *,
    loading_quantity: int = 50,
    credit_limit: str = "2000000.00",
) -> tuple[str, str, str]:
    """Product + Store + Loading qabul qilingan holatga keltiradi.

    Returns: (product_id, store_id, agent_token)
    """
    from tests.test_loadings import _setup_finished_goods

    owner_headers = _auth(owner_token)

    # Product + batch
    product_id, agent_id, agent_token = await _setup_finished_goods(client, owner_headers)
    agent_headers = _auth(agent_token)

    # Loading + accept
    resp = await client.post(
        "/api/v1/loadings",
        json={
            "agent_id": agent_id,
            "items": [{"product_id": product_id, "quantity": loading_quantity}],
        },
        headers=owner_headers,
    )
    assert resp.status_code == 201, resp.text
    loading_id = resp.json()["id"]

    resp = await client.post(
        f"/api/v1/loadings/{loading_id}/accept",
        json={"confirmation_type": "agent"},
        headers=agent_headers,
    )
    assert resp.status_code == 200, resp.text

    # Store (assigned to agent)
    unique_phone = f"+9989{uuid_module.uuid4().int % 10**8:08d}"
    resp = await client.post(
        "/api/v1/stores",
        json={
            "name": f"Do'kon-{uuid_module.uuid4().hex[:6]}",
            "phone": unique_phone,
            "assigned_agent_id": agent_id,
            "credit_limit": credit_limit,
            "debt_term_days": 14,
        },
        headers=owner_headers,
    )
    assert resp.status_code == 201, resp.text
    store_id = resp.json()["id"]

    return product_id, store_id, agent_token


async def test_sale_cash(
    client: AsyncClient, owner_token: str
) -> None:
    product_id, store_id, agent_token = await _setup_for_sale(client, owner_token)
    agent_headers = _auth(agent_token)

    # Sale: 10 dona × 10 000 = 100 000, to'liq naqd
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
    sale = resp.json()
    assert Decimal(sale["total_amount"]) == Decimal("100000.00")
    assert Decimal(sale["net_amount"]) == Decimal("100000.00")
    assert Decimal(sale["debt_amount"]) == Decimal("0.00")
    assert sale["payment_type"] == "cash"
    assert len(sale["items"]) == 1


async def test_sale_debt_limit(
    client: AsyncClient, owner_token: str
) -> None:
    product_id, store_id, agent_token = await _setup_for_sale(
        client, owner_token, loading_quantity=150, credit_limit="1200000.00"
    )
    agent_headers = _auth(agent_token)

    # Sale: 100 dona × 10 000 = 1 000 000, to'liq qarz
    resp = await client.post(
        "/api/v1/sales",
        json={
            "store_id": store_id,
            "items": [{"product_id": product_id, "quantity": 100}],
        },
        headers=agent_headers,
    )
    assert resp.status_code == 201, resp.text
    sale = resp.json()
    assert Decimal(sale["debt_amount"]) == Decimal("1000000.00")

    # Sale: 30 dona × 10 000 = 300 000, qarz 1 000 000 + 300 000 > 1 200 000 → 409
    resp = await client.post(
        "/api/v1/sales",
        json={
            "store_id": store_id,
            "items": [{"product_id": product_id, "quantity": 30}],
        },
        headers=agent_headers,
    )
    assert resp.status_code == 409

    # Payment: 500 000
    resp = await client.post(
        "/api/v1/sales/payments",
        json={
            "store_id": store_id,
            "amount": "500000.00",
            "payment_type": "cash",
        },
        headers=agent_headers,
    )
    assert resp.status_code == 201, resp.text

    # Balance
    resp = await client.get(f"/api/v1/sales/stores/{store_id}/balance", headers=agent_headers)
    assert resp.status_code == 200
    assert Decimal(resp.json()["total_debt"]) == Decimal("500000.00")