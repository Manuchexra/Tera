from httpx import AsyncClient


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def test_reports_endpoints(client: AsyncClient, owner_token: str) -> None:
    headers = _auth(owner_token)

    # Daily report
    resp = await client.get("/api/v1/reports/daily", headers=headers)
    assert resp.status_code == 200, resp.text
    assert "total_sales_amount" in resp.json()

    # Summary
    resp = await client.get(
        "/api/v1/reports/summary", params={"period": "today"}, headers=headers
    )
    assert resp.status_code == 200
    assert "total_sales" in resp.json()

    # Products report
    resp = await client.get("/api/v1/reports/products", headers=headers)
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)

    # Returns report
    resp = await client.get("/api/v1/reports/returns", headers=headers)
    assert resp.status_code == 200
    assert "total_returns_count" in resp.json()

    # Shortfalls report
    resp = await client.get("/api/v1/reports/shortfalls", headers=headers)
    assert resp.status_code == 200
    assert "total_batches" in resp.json()

    # Agents report
    resp = await client.get("/api/v1/reports/agents", headers=headers)
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)

    # Owner dashboard
    resp = await client.get("/api/v1/dashboard/owner", headers=headers)
    assert resp.status_code == 200
    assert "today_sales" in resp.json()

    # Desktop dashboard
    resp = await client.get("/api/v1/dashboard/desktop", headers=headers)
    assert resp.status_code == 200
    assert "last_7_days" in resp.json()


async def test_store_report(
    client: AsyncClient, owner_token: str
) -> None:
    from tests.test_sales import _setup_for_sale

    owner_headers = _auth(owner_token)
    _, store_id, _ = await _setup_for_sale(client, owner_token)

    resp = await client.get(
        f"/api/v1/reports/stores/{store_id}", headers=owner_headers
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["store_id"] == store_id