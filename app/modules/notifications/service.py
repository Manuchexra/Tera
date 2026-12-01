import uuid
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.modules.devices.models import Device
from app.modules.notifications.models import (
    Notification,
    NotificationCategoryEnum,
    NotificationStatusEnum,
    NotificationTypeEnum,
)
from app.modules.notifications.schemas import NotificationCreate


async def create_notification(
    db: AsyncSession, payload: NotificationCreate
) -> Notification:
    """Bildirishnoma yaratish (push yuborish keyingi bosqichda)."""
    notification = Notification(
        user_id=payload.user_id,
        type=payload.type,
        category=payload.category,
        title=payload.title,
        body=payload.body,
        reference_type=payload.reference_type,
        reference_id=payload.reference_id,
        action_url=payload.action_url,
        extra_data=payload.extra_data,
    )
    db.add(notification)
    await db.flush()

    # Push yuborish (hozircha faqat flag)
    await _send_push(db, notification)

    return notification


async def _send_push(db: AsyncSession, notification: Notification) -> None:
    """Push yuborish (placeholder — Firebase/APNS keyinroq)."""
    # Foydalanuvchining qurilmalarini olish
    devices = await db.scalars(
        select(Device).where(
            Device.user_id == notification.user_id,
            Device.push_token.isnot(None),
        )
    )
    device_list = list(devices)

    if not device_list:
        notification.push_error = "Qurilma push tokeni yo'q"
        await db.flush()
        return

    # TODO: Firebase/APNS integratsiyasi
    # Hozircha faqat flag
    notification.is_push_sent = False
    notification.push_error = "Push integratsiyasi keyinroq"
    await db.flush()


async def list_notifications(
    db: AsyncSession,
    user_id: UUID,
    *,
    status: NotificationStatusEnum | None = None,
    category: NotificationCategoryEnum | None = None,
    limit: int = 50,
) -> list[Notification]:
    stmt = (
        select(Notification)
        .where(Notification.user_id == user_id)
        .order_by(Notification.created_at.desc())
        .limit(limit)
    )
    if status is not None:
        stmt = stmt.where(Notification.status == status)
    if category is not None:
        stmt = stmt.where(Notification.category == category)
    result = await db.scalars(stmt)
    return list(result)


async def get_notification_count(db: AsyncSession, user_id: UUID) -> dict:
    unread = await db.scalar(
        select(func.count(Notification.id)).where(
            Notification.user_id == user_id,
            Notification.status == NotificationStatusEnum.UNREAD,
        )
    )
    action_required = await db.scalar(
        select(func.count(Notification.id)).where(
            Notification.user_id == user_id,
            Notification.type == NotificationTypeEnum.ACTION_REQUIRED,
            Notification.status != NotificationStatusEnum.ACTIONED,
        )
    )
    reminders = await db.scalar(
        select(func.count(Notification.id)).where(
            Notification.user_id == user_id,
            Notification.type == NotificationTypeEnum.REMINDER,
            Notification.status == NotificationStatusEnum.UNREAD,
        )
    )
    return {
        "unread": unread or 0,
        "action_required": action_required or 0,
        "reminders": reminders or 0,
    }


async def mark_read(
    db: AsyncSession, notification_id: UUID, user_id: UUID
) -> Notification:
    notification = await db.get(Notification, notification_id)
    if notification is None or notification.user_id != user_id:
        raise NotFoundError("Bildirishnoma topilmadi")
    if notification.status == NotificationStatusEnum.UNREAD:
        notification.status = NotificationStatusEnum.READ
        notification.read_at = datetime.now(UTC)
        await db.flush()
    return notification


async def mark_all_read(db: AsyncSession, user_id: UUID) -> int:
    result = await db.execute(
        update(Notification)
        .where(
            Notification.user_id == user_id,
            Notification.status == NotificationStatusEnum.UNREAD,
        )
        .values(status=NotificationStatusEnum.READ, read_at=datetime.now(UTC))
    )
    await db.flush()
    return result.rowcount or 0


async def mark_actioned(
    db: AsyncSession, notification_id: UUID, user_id: UUID
) -> Notification:
    notification = await db.get(Notification, notification_id)
    if notification is None or notification.user_id != user_id:
        raise NotFoundError("Bildirishnoma topilmadi")
    notification.status = NotificationStatusEnum.ACTIONED
    notification.read_at = notification.read_at or datetime.now(UTC)
    await db.flush()
    return notification


async def register_push_token(
    db: AsyncSession,
    user_id: UUID,
    device_id: str,
    push_token: str,
    platform: str | None = None,
) -> Device:
    """Push token ro'yxatdan o'tkazish."""
    device = await db.scalar(
        select(Device).where(Device.device_id == device_id)
    )
    if device is None:
        device = Device(
            user_id=user_id,
            device_id=device_id,
            push_token=push_token,
            platform=platform,
        )
        db.add(device)
    else:
        device.push_token = push_token
        device.platform = platform
        device.user_id = user_id
    await db.flush()
    return device


# ---------------------------------------------------------------------------
# Trigger funksiyalari — boshqa modullardan chaqiriladi
# ---------------------------------------------------------------------------

async def notify_approval_created(
    db: AsyncSession, owner_ids: list[UUID], approval_id: UUID, approval_type: str
) -> None:
    for owner_id in owner_ids:
        await create_notification(
            db,
            NotificationCreate(
                user_id=owner_id,
                type=NotificationTypeEnum.ACTION_REQUIRED,
                category=NotificationCategoryEnum.APPROVAL,
                title="Yangi tasdiq so'rovi",
                body=f"Tasdiq turi: {approval_type}",
                reference_type="approval",
                reference_id=approval_id,
                action_url=f"/approvals/{approval_id}",
            ),
        )


async def notify_debt_overdue(
    db: AsyncSession, user_ids: list[UUID], store_id: UUID, amount: str
) -> None:
    for user_id in user_ids:
        await create_notification(
            db,
            NotificationCreate(
                user_id=user_id,
                type=NotificationTypeEnum.WARNING,
                category=NotificationCategoryEnum.DEBT,
                title="Qarz muddati o'tdi",
                body=f"Do'kon qarzi: {amount} so'm",
                reference_type="store",
                reference_id=store_id,
                action_url=f"/stores/{store_id}/balance",
            ),
        )


async def notify_low_stock(
    db: AsyncSession, user_ids: list[UUID], item_name: str, balance: str
) -> None:
    for user_id in user_ids:
        await create_notification(
            db,
            NotificationCreate(
                user_id=user_id,
                type=NotificationTypeEnum.WARNING,
                category=NotificationCategoryEnum.STOCK,
                title="Sklad qoldig'i kam",
                body=f"{item_name}: {balance} qoldi",
            ),
        )


async def notify_day_closing_pending(
    db: AsyncSession, user_ids: list[UUID], agent_id: UUID
) -> None:
    for user_id in user_ids:
        await create_notification(
            db,
            NotificationCreate(
                user_id=user_id,
                type=NotificationTypeEnum.REMINDER,
                category=NotificationCategoryEnum.DAY_CLOSING,
                title="Kun yopilmagan",
                body="Kun yopish muddati o'tdi",
                reference_type="agent",
                reference_id=agent_id,
            ),
        )