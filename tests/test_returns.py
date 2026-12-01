import uuid as uuid_module
from decimal import Decimal

from httpx import AsyncClient


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _setup_for_return(
    client: AsyncClient, owner_token: str
) -> tuple[str, str, str, str]:
    """Product + Store + Loading + Sale tayyorlaydi.

    Returns: (product_id, store_id, sale_id, agent_token)
    """
    from tests.test_sales import _setup_for_sale

    product_id, store_id, agent_token = await _setup_for_sale(client, owner_token)
    agent_headers = _auth(agent_token)

    # Sale 20 dona (cash)
    resp = await client.post(
        "/api/v1/sales",
        json={
            "store_id": store_id,
            "items": [{"product_id": product_id, "quantity": 20}],
            "paid_cash": "200000.00",
        },
        headers=agent_headers,
    )
    assert resp.status_code == 201, resp.text
    sale_id = resp.json()["id"]

    return product_id, store_id, sale_id, agent_token


async def test_return_full_flow(
    client: AsyncClient, owner_token: str
) -> None:
    owner_headers = _auth(owner_token)

    product_id, store_id, sale_id, agent_token = await _setup_for_return(client, owner_token)
    agent_headers = _auth(agent_token)

    # Agent declares return: 5 dona
    resp = await client.post(
        "/api/v1/returns",
        json={
            "store_id": store_id,
            "sale_id": sale_id,
            "items": [
                {
                    "product_id": product_id,
                    "quantity": 5,
                    "reason": "not_sold",
                    "condition": "sellable",
                }
            ],
        },
        headers=agent_headers,
    )
    assert resp.status_code == 201, resp.text
    ret = resp.json()
    ret_id = ret["id"]
    assert ret["status"] == "declared"
    assert ret["total_quantity"] == 5
    assert Decimal(ret["total_value"]) == Decimal("50000.00")
    assert ret["is_linked"] is True

    # Owner accepts return
    resp = await client.post(
        f"/api/v1/returns/{ret_id}/accept",
        json={
            "counted_items": [
                {"product_id": product_id, "counted_quantity": 5},
            ],
        },
        headers=owner_headers,
    )
    assert resp.status_code == 200, resp.text
    accepted = resp.json()
    assert accepted["status"] == "accepted"

    # Verify stock: finished goods increased
    resp = await client.get(
        "/api/v1/stock/balances",
        params={
            "location_type": "finished_goods",
            "item_type": "product",
            "item_id": product_id,
        },
        headers=owner_headers,
    )
    assert resp.status_code == 200
    # 180 (initial) - 50 (loaded to agent) + 5 (returned) = 135
    assert Decimal(resp.json()[0]["quantity"]) == Decimal("135.000")


async def test_return_unlinked_no_money(
    client: AsyncClient, owner_token: str
) -> None:
    owner_headers = _auth(owner_token)

    product_id, store_id, sale_id, agent_token = await _setup_for_return(client, owner_token)
    agent_headers = _auth(agent_token)

    # Sale: 20 dona, to'liq naqd → qarz yo'q
    # (test_sales.py::_setup_for_sale da sale cash bilan yaratilgan)
    # Qarzni yaratish uchun yangi sale qarzga
    resp = await client.post(
        "/api/v1/sales",
        json={
            "store_id": store_id,
            "items": [{"product_id": product_id, "quantity": 10}],
            # to'lov yo'q → to'liq qarz
        },
        headers=agent_headers,
    )
    assert resp.status_code == 201, resp.text
    debt_sale_id = resp.json()["id"]

    # Qarz borligini tekshirish
    resp = await client.get(
        f"/api/v1/sales/stores/{store_id}/balance", headers=owner_headers
    )
    assert Decimal(resp.json()["total_debt"]) == Decimal("100000.00")

    # Bog'lanmagan qaytim (sale_id yo'q)
    resp = await client.post(
        "/api/v1/returns",
        json={
            "store_id": store_id,
            "items": [
                {
                    "product_id": product_id,
                    "quantity": 3,
                    "reason": "not_sold",
                    "condition": "sellable",
                }
            ],
        },
        headers=agent_headers,
    )
    assert resp.status_code == 201, resp.text
    ret = resp.json()
    ret_id = ret["id"]
    assert ret["is_linked"] is False

    # Accept
    resp = await client.post(
        f"/api/v1/returns/{ret_id}/accept",
        json={"counted_items": [{"product_id": product_id, "counted_quantity": 3}]},
        headers=owner_headers,
    )
    assert resp.status_code == 200
    assert Decimal(resp.json()["debt_reduced"]) == Decimal("0.00")

    # Qarz hali ham 100 000
    resp = await client.get(
        f"/api/v1/sales/stores/{store_id}/balance", headers=owner_headers
    )
    assert Decimal(resp.json()["total_debt"]) == Decimal("100000.00")

    # Owner links the sale
    resp = await client.post(
        f"/api/v1/returns/{ret_id}/link-sale",
        json={"sale_id": debt_sale_id},
        headers=owner_headers,
    )
    assert resp.status_code == 200
    linked = resp.json()
    assert linked["is_linked"] is True
    assert Decimal(linked["debt_reduced"]) == Decimal("30000.00")

    # Qarz endi 70 000
    resp = await client.get(
        f"/api/v1/sales/stores/{store_id}/balance", headers=owner_headers
    )
    assert Decimal(resp.json()["total_debt"]) == Decimal("70000.00")
    

async def test_return_expired_requires_photo(
    client: AsyncClient, owner_token: str
) -> None:
    product_id, store_id, sale_id, agent_token = await _setup_for_return(client, owner_token)
    agent_headers = _auth(agent_token)

    # Expired without photo → 409
    resp = await client.post(
        "/api/v1/returns",
        json={
            "store_id": store_id,
            "sale_id": sale_id,
            "items": [
                {
                    "product_id": product_id,
                    "quantity": 2,
                    "reason": "expired",
                    "condition": "expired",
                }
            ],
        },
        headers=agent_headers,
    )
    assert resp.status_code == 409