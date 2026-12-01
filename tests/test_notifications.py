import uuid as uuid_module

from httpx import AsyncClient


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def test_notifications_flow(client: AsyncClient, owner_token: str) -> None:
    headers = _auth(owner_token)

    # Count (should be 0)
    resp = await client.get("/api/v1/notifications/count", headers=headers)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["unread"] == 0

    # List
    resp = await client.get("/api/v1/notifications", headers=headers)
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)

    # Register push token
    resp = await client.post(
        "/api/v1/notifications/push-token",
        json={
            "device_id": f"device-{uuid_module.uuid4().hex[:6]}",
            "push_token": "test-token-123",
            "platform": "android",
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text


async def test_notification_create_and_read(
    client: AsyncClient, owner_token: str, agent_token: str
) -> None:
    """Notification yaratish service orqali (API emas)."""
    from app.core.database import SessionLocal
    from app.modules.notifications.schemas import NotificationCreate
    from app.modules.notifications.service import create_notification
    from app.modules.notifications.models import (
        NotificationCategoryEnum,
        NotificationTypeEnum,
    )
    import asyncio

    owner_headers = _auth(owner_token)

    # Agent ID olish
    resp = await client.get("/api/v1/auth/me", headers=_auth(agent_token))
    agent_id = resp.json()["user_id"]

    # Notification yaratish
    async def _create():
        async with SessionLocal() as db:
            from uuid import UUID
            notification = await create_notification(
                db,
                NotificationCreate(
                    user_id=UUID(agent_id),
                    type=NotificationTypeEnum.INFO,
                    category=NotificationCategoryEnum.SYSTEM,
                    title="Test bildirishnoma",
                    body="Bu test",
                ),
            )
            await db.commit()
            return notification.id

    notification_id = await _create()

    # Agent ko'radi
    resp = await client.get(
        "/api/v1/notifications", headers=_auth(agent_token)
    )
    assert resp.status_code == 200
    items = resp.json()
    assert any(n["id"] == str(notification_id) for n in items)

    # Count
    resp = await client.get(
        "/api/v1/notifications/count", headers=_auth(agent_token)
    )
    assert resp.status_code == 200
    assert resp.json()["unread"] >= 1

    # Mark read
    resp = await client.patch(
        f"/api/v1/notifications/{notification_id}/read",
        headers=_auth(agent_token),
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "read"

    # Mark all read
    resp = await client.post(
        "/api/v1/notifications/read-all", headers=_auth(agent_token)
    )
    assert resp.status_code == 200