from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import CurrentUser, require_permission
from app.modules.loadings import service
from app.modules.loadings.models import LoadingStatusEnum
from app.modules.loadings.schemas import (
    LoadingAcceptRequest,
    LoadingCreate,
    LoadingItemOut,
    LoadingOut,
)

router = APIRouter(prefix="/loadings", tags=["loadings"])


def _to_out(loading, items) -> LoadingOut:
    return LoadingOut(
        id=loading.id,
        agent_id=loading.agent_id,
        status=loading.status,
        confirmation_type=loading.confirmation_type,
        total_items=loading.total_items,
        total_amount=loading.total_amount,
        note=loading.note,
        photo_url=loading.photo_url,
        created_by=loading.created_by,
        accepted_by=loading.accepted_by,
        created_at=loading.created_at,
        accepted_at=loading.accepted_at,
        items=[LoadingItemOut.model_validate(i) for i in items],
    )


@router.get(
    "",
    response_model=list[LoadingOut],
    dependencies=[Depends(require_permission("loadings.view"))],
)
async def list_loadings(
    db: AsyncSession = Depends(get_db),
    agent_id: UUID | None = Query(default=None),
    status: LoadingStatusEnum | None = Query(default=None),
) -> list[LoadingOut]:
    items = await service.list_loadings(db, agent_id=agent_id, status=status)
    out = []
    for l in items:
        l_items = await service.get_loading_items(db, l.id)
        out.append(_to_out(l, l_items))
    return out


@router.post(
    "",
    response_model=LoadingOut,
    status_code=201,
    dependencies=[Depends(require_permission("loadings.create"))],
)
async def create_loading(
    payload: LoadingCreate,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> LoadingOut:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    device_uuid = UUIDType(user["device_id"]) if user.get("device_id") else None
    loading = await service.create_loading(
        db, payload, user_id=user_uuid, device_id=device_uuid
    )
    items = await service.get_loading_items(db, loading.id)
    return _to_out(loading, items)


@router.get(
    "/{loading_id}",
    response_model=LoadingOut,
    dependencies=[Depends(require_permission("loadings.view"))],
)
async def get_loading(loading_id: UUID, db: AsyncSession = Depends(get_db)) -> LoadingOut:
    loading = await service.get_loading(db, loading_id)
    items = await service.get_loading_items(db, loading_id)
    return _to_out(loading, items)


@router.post(
    "/{loading_id}/accept",
    response_model=LoadingOut,
    dependencies=[Depends(require_permission("loadings.accept"))],
)
async def accept_loading(
    loading_id: UUID,
    payload: LoadingAcceptRequest,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> LoadingOut:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    device_uuid = UUIDType(user["device_id"]) if user.get("device_id") else None
    loading = await service.accept_loading(
        db, loading_id, payload, user_id=user_uuid, device_id=device_uuid
    )
    items = await service.get_loading_items(db, loading_id)
    return _to_out(loading, items)