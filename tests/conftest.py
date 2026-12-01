import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app

from app import models_registry  # noqa: F401


@pytest.fixture
async def client() -> AsyncClient:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


@pytest.fixture
async def owner_token(client: AsyncClient) -> str:
    """Test uchun owner foydalanuvchi bilan login qiladi."""
    resp = await client.post(
        "/api/v1/auth/login",
        json={"phone": "+998901234567", "password": "changeme123"},
    )
    if resp.status_code != 200:
        pytest.skip("Owner foydalanuvchi bazada yo'q — migratsiya va seed qiling")
    return resp.json()["access_token"]

@pytest.fixture
async def agent_token(client: AsyncClient, owner_token: str) -> str:
    """Test uchun agent foydalanuvchi yaratadi va login qiladi."""
    import uuid as uuid_module

    phone = f"+9989{uuid_module.uuid4().int % 10**8:08d}"
    password = "agent12345"

    # Create agent
    resp = await client.post(
        "/api/v1/users",
        json={
            "phone": phone,
            "full_name": f"Agent-{uuid_module.uuid4().hex[:6]}",
            "password": password,
            "tasks": ["agent"],
        },
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert resp.status_code in (200, 201), resp.text

    # Login as agent
    resp = await client.post(
        "/api/v1/auth/login",
        json={"phone": phone, "password": password},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]