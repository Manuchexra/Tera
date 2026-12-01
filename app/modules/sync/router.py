from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import CurrentUser, require_permission
from app.modules.sync import service
from app.modules.sync.models import SyncEventStatusEnum
from app.modules.sync.schemas import (
    RequestExceptionRequest,
    RetryRequest,
    SyncConflictOut,
    SyncEventOut,
    SyncPullResponse,
    SyncPushRequest,
    SyncPushResponse,
    SyncStatusOut,
)

router = APIRouter(prefix="/sync", tags=["sync"])


@router.post(
    "/events",
    response_model=SyncPushResponse,
    dependencies=[Depends(require_permission("sync.push"))],
)
async def push_events(
    payload: SyncPushRequest,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> SyncPushResponse:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    result = await service.push_events(
        db, payload.events, user_id=user_uuid, device_id=payload.device_id
    )
    return SyncPushResponse(**result)


@router.get(
    "/pull",
    response_model=SyncPullResponse,
    dependencies=[Depends(require_permission("sync.pull"))],
)
async def pull_events(
    db: AsyncSession = Depends(get_db),
    since: datetime | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
) -> SyncPullResponse:
    result = await service.pull_events(db, since, limit)
    return SyncPullResponse(**result)


@router.get(
    "/status",
    response_model=SyncStatusOut,
    dependencies=[Depends(require_permission("sync.view"))],
)
async def get_status(
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> SyncStatusOut:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    data = await service.get_sync_status(db, user_uuid)
    return SyncStatusOut(**data)


@router.get(
    "/events",
    response_model=list[SyncEventOut],
    dependencies=[Depends(require_permission("sync.view"))],
)
async def list_sync_events(
    db: AsyncSession = Depends(get_db),
    status: SyncEventStatusEnum | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> list[SyncEventOut]:
    items = await service.list_sync_events(db, status=status, limit=limit)
    return [SyncEventOut.model_validate(e) for e in items]


@router.get(
    "/conflicts",
    response_model=list[SyncConflictOut],
    dependencies=[Depends(require_permission("sync.view"))],
)
async def list_conflicts(
    db: AsyncSession = Depends(get_db),
    unresolved_only: bool = Query(default=True),
) -> list[SyncConflictOut]:
    items = await service.list_conflicts(db, unresolved_only=unresolved_only)
    return [SyncConflictOut.model_validate(c) for c in items]


@router.post(
    "/conflicts/{conflict_id}/request-exception",
    response_model=SyncConflictOut,
    dependencies=[Depends(require_permission("sync.resolve"))],
)
async def request_exception(
    conflict_id: UUID,
    payload: RequestExceptionRequest,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> SyncConflictOut:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    conflict = await service.request_exception(
        db, conflict_id, payload, user_id=user_uuid
    )
    return SyncConflictOut.model_validate(conflict)


@router.post(
    "/conflicts/{conflict_id}/retry",
    dependencies=[Depends(require_permission("sync.resolve"))],
)
async def retry_conflict(
    conflict_id: UUID,
    payload: RetryRequest,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> dict:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    return await service.retry_conflict(
        db, conflict_id, user_id=user_uuid, note=payload.note
    )