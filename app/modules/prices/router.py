from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import CurrentUser, require_permission
from app.modules.prices import service
from app.modules.prices.schemas import (
    PriceChangeRequest,
    PriceHistoryOut,
    PriceOut,
)

router = APIRouter(prefix="/prices", tags=["prices"])


@router.get(
    "",
    response_model=list[PriceOut],
    dependencies=[Depends(require_permission("prices.view"))],
)
async def list_prices(db: AsyncSession = Depends(get_db)) -> list[PriceOut]:
    products = await service.list_prices(db)
    return [
        PriceOut(
            product_id=p.id,
            product_name=p.name,
            current_price=p.sale_price,
            raw_material_id=p.raw_material_id,
            weight_grams=p.weight_grams,
        )
        for p in products
    ]


@router.post(
    "/change",
    response_model=PriceHistoryOut,
    dependencies=[Depends(require_permission("prices.change"))],
)
async def change_price(
    payload: PriceChangeRequest,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> PriceHistoryOut:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    device_uuid = UUIDType(user["device_id"]) if user.get("device_id") else None
    _, history = await service.change_price(
        db, payload, user_id=user_uuid, device_id=device_uuid
    )
    return PriceHistoryOut.model_validate(history)


@router.get(
    "/{product_id}/history",
    response_model=list[PriceHistoryOut],
    dependencies=[Depends(require_permission("prices.view"))],
)
async def get_price_history(
    product_id: UUID,
    db: AsyncSession = Depends(get_db),
    limit: int = Query(default=100, ge=1, le=500),
) -> list[PriceHistoryOut]:
    items = await service.get_price_history(db, product_id, limit=limit)
    return [PriceHistoryOut.model_validate(h) for h in items]