from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import CurrentUser, require_permission
from app.modules.stock import service
from app.modules.stock.models import ItemTypeEnum, LocationTypeEnum
from app.modules.stock.schemas import (
    StockBalanceOut,
    StockCountCreate,
    StockCountItemOut,
    StockCountOut,
    StockMovementOut,
)

router = APIRouter(prefix="/stock", tags=["stock"])


@router.get(
    "/balances",
    response_model=list[StockBalanceOut],
    dependencies=[Depends(require_permission("stock.view"))],
)
async def list_balances(
    db: AsyncSession = Depends(get_db),
    location_type: LocationTypeEnum | None = Query(default=None),
    location_id: UUID | None = Query(default=None),
    item_type: ItemTypeEnum | None = Query(default=None),
    item_id: UUID | None = Query(default=None),
) -> list[StockBalanceOut]:
    items = await service.list_balances(
        db,
        location_type=location_type,
        location_id=location_id,
        item_type=item_type,
        item_id=item_id,
    )
    return [StockBalanceOut.model_validate(b) for b in items]


@router.get(
    "/movements",
    response_model=list[StockMovementOut],
    dependencies=[Depends(require_permission("stock.view"))],
)
async def list_movements(
    db: AsyncSession = Depends(get_db),
    item_type: ItemTypeEnum | None = Query(default=None),
    item_id: UUID | None = Query(default=None),
    location_type: LocationTypeEnum | None = Query(default=None),
    location_id: UUID | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
) -> list[StockMovementOut]:
    items = await service.list_movements(
        db,
        item_type=item_type,
        item_id=item_id,
        location_type=location_type,
        location_id=location_id,
        limit=limit,
    )
    return [StockMovementOut.model_validate(m) for m in items]


@router.post(
    "/counts",
    response_model=StockCountOut,
    status_code=201,
    dependencies=[Depends(require_permission("stock.count.create"))],
)
async def create_stock_count(
    payload: StockCountCreate,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> StockCountOut:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    device_uuid = UUIDType(user["device_id"]) if user.get("device_id") else None
    count = await service.create_stock_count(
        db, payload, user_id=user_uuid, device_id=device_uuid
    )
    items = await service.get_count_items(db, count.id)
    return StockCountOut(
        id=count.id,
        location_type=count.location_type,
        location_id=count.location_id,
        status=count.status,
        note=count.note,
        started_at=count.started_at,
        completed_at=count.completed_at,
        items=[StockCountItemOut.model_validate(i) for i in items],
    )


@router.get(
    "/counts",
    response_model=list[StockCountOut],
    dependencies=[Depends(require_permission("stock.view"))],
)
async def list_stock_counts(db: AsyncSession = Depends(get_db)) -> list[StockCountOut]:
    counts = await service.list_stock_counts(db)
    out = []
    for c in counts:
        items = await service.get_count_items(db, c.id)
        out.append(
            StockCountOut(
                id=c.id,
                location_type=c.location_type,
                location_id=c.location_id,
                status=c.status,
                note=c.note,
                started_at=c.started_at,
                completed_at=c.completed_at,
                items=[StockCountItemOut.model_validate(i) for i in items],
            )
        )
    return out


@router.get(
    "/counts/{count_id}",
    response_model=StockCountOut,
    dependencies=[Depends(require_permission("stock.view"))],
)
async def get_stock_count(
    count_id: UUID, db: AsyncSession = Depends(get_db)
) -> StockCountOut:
    count = await service.get_stock_count(db, count_id)
    items = await service.get_count_items(db, count_id)
    return StockCountOut(
        id=count.id,
        location_type=count.location_type,
        location_id=count.location_id,
        status=count.status,
        note=count.note,
        started_at=count.started_at,
        completed_at=count.completed_at,
        items=[StockCountItemOut.model_validate(i) for i in items],
    )