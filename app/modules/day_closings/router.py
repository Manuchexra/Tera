from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import CurrentUser, require_permission
from app.modules.day_closings import service
from app.modules.day_closings.models import DayClosingStatusEnum
from app.modules.day_closings.schemas import (
    DayClosingFinalize,
    DayClosingItemOut,
    DayClosingOut,
    DayClosingPreviewOut,
    DayClosingReceive,
    DayClosingSubmit,
)

router = APIRouter(prefix="/day-closings", tags=["day-closings"])


def _to_out(dc, items) -> DayClosingOut:
    return DayClosingOut(
        id=dc.id,
        agent_id=dc.agent_id,
        closing_date=dc.closing_date,
        status=dc.status,
        expected_cash=dc.expected_cash,
        counted_cash=dc.counted_cash,
        cash_difference=dc.cash_difference,
        road_expense=dc.road_expense,
        cash_note=dc.cash_note,
        general_note=dc.general_note,
        submitted_at=dc.submitted_at,
        received_at=dc.received_at,
        received_by=dc.received_by,
        finalized_at=dc.finalized_at,
        finalized_by=dc.finalized_by,
        created_at=dc.created_at,
        items=[DayClosingItemOut.model_validate(i) for i in items],
    )


@router.get(
    "/preview",
    response_model=DayClosingPreviewOut,
    dependencies=[Depends(require_permission("dayclosing.view"))],
)
async def preview_day_closing(
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    on_date: date | None = Query(default=None, alias="date"),
) -> DayClosingPreviewOut:
    from uuid import UUID as UUIDType

    agent_id = UUIDType(user["user_id"])
    return await service.preview_day_closing(db, agent_id, on_date)


@router.post(
    "/submit",
    response_model=DayClosingOut,
    status_code=201,
    dependencies=[Depends(require_permission("dayclosing.submit"))],
)
async def submit_day_closing(
    payload: DayClosingSubmit,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> DayClosingOut:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    device_uuid = UUIDType(user["device_id"]) if user.get("device_id") else None
    dc = await service.submit_day_closing(
        db, payload, user_id=user_uuid, device_id=device_uuid
    )
    items = await service.get_day_closing_items(db, dc.id)
    return _to_out(dc, items)


@router.get(
    "",
    response_model=list[DayClosingOut],
    dependencies=[Depends(require_permission("dayclosing.view"))],
)
async def list_day_closings(
    db: AsyncSession = Depends(get_db),
    agent_id: UUID | None = Query(default=None),
    status: DayClosingStatusEnum | None = Query(default=None),
) -> list[DayClosingOut]:
    items = await service.list_day_closings(db, agent_id=agent_id, status=status)
    out = []
    for dc in items:
        dc_items = await service.get_day_closing_items(db, dc.id)
        out.append(_to_out(dc, dc_items))
    return out


@router.get(
    "/{dc_id}",
    response_model=DayClosingOut,
    dependencies=[Depends(require_permission("dayclosing.view"))],
)
async def get_day_closing(dc_id: UUID, db: AsyncSession = Depends(get_db)) -> DayClosingOut:
    dc = await service.get_day_closing(db, dc_id)
    items = await service.get_day_closing_items(db, dc_id)
    return _to_out(dc, items)


@router.post(
    "/{dc_id}/receive",
    response_model=DayClosingOut,
    dependencies=[Depends(require_permission("dayclosing.receive"))],
)
async def receive_day_closing(
    dc_id: UUID,
    payload: DayClosingReceive,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> DayClosingOut:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    device_uuid = UUIDType(user["device_id"]) if user.get("device_id") else None
    dc = await service.receive_day_closing(
        db, dc_id, payload, user_id=user_uuid, device_id=device_uuid
    )
    items = await service.get_day_closing_items(db, dc_id)
    return _to_out(dc, items)


@router.post(
    "/{dc_id}/finalize",
    response_model=DayClosingOut,
    dependencies=[Depends(require_permission("dayclosing.finalize"))],
)
async def finalize_day_closing(
    dc_id: UUID,
    payload: DayClosingFinalize,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> DayClosingOut:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    device_uuid = UUIDType(user["device_id"]) if user.get("device_id") else None
    dc = await service.finalize_day_closing(
        db, dc_id, payload, user_id=user_uuid, device_id=device_uuid
    )
    items = await service.get_day_closing_items(db, dc_id)
    return _to_out(dc, items)


@router.get(
    "/overdue",
    response_model=list[DayClosingOut],
    dependencies=[Depends(require_permission("dayclosing.view"))],
)
async def get_overdue(
    db: AsyncSession = Depends(get_db),
    on_date: date | None = Query(default=None, alias="date"),
) -> list[DayClosingOut]:
    items = await service.get_overdue(db, on_date)
    out = []
    for dc in items:
        dc_items = await service.get_day_closing_items(db, dc.id)
        out.append(_to_out(dc, dc_items))
    return out