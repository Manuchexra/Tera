from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import CurrentUser
from app.modules.notifications import service
from app.modules.notifications.models import (
    NotificationCategoryEnum,
    NotificationStatusEnum,
)
from app.modules.notifications.schemas import (
    NotificationCountOut,
    NotificationOut,
    PushTokenIn,
)

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get(
    "",
    response_model=list[NotificationOut],
)
async def list_notifications(
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    status: NotificationStatusEnum | None = Query(default=None),
    category: NotificationCategoryEnum | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
) -> list[NotificationOut]:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    items = await service.list_notifications(
        db, user_uuid, status=status, category=category, limit=limit
    )
    return [NotificationOut.model_validate(n) for n in items]


@router.get(
    "/count",
    response_model=NotificationCountOut,
)
async def get_count(
    user: CurrentUser, db: AsyncSession = Depends(get_db)
) -> NotificationCountOut:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    data = await service.get_notification_count(db, user_uuid)
    return NotificationCountOut(**data)


@router.patch(
    "/{notification_id}/read",
    response_model=NotificationOut,
)
async def mark_read(
    notification_id: UUID,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> NotificationOut:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    notification = await service.mark_read(db, notification_id, user_uuid)
    return NotificationOut.model_validate(notification)


@router.post(
    "/read-all",
)
async def mark_all_read(
    user: CurrentUser, db: AsyncSession = Depends(get_db)
) -> dict:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    count = await service.mark_all_read(db, user_uuid)
    return {"updated": count}


@router.patch(
    "/{notification_id}/actioned",
    response_model=NotificationOut,
)
async def mark_actioned(
    notification_id: UUID,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> NotificationOut:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    notification = await service.mark_actioned(db, notification_id, user_uuid)
    return NotificationOut.model_validate(notification)


@router.post(
    "/push-token",
    status_code=201,
)
async def register_push_token(
    payload: PushTokenIn,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> dict:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    device = await service.register_push_token(
        db, user_uuid, payload.device_id, payload.push_token, payload.platform
    )
    return {"device_id": device.device_id, "status": "registered"}