from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import CurrentUser, require_permission
from app.modules.purchases import service
from app.modules.purchases.models import PurchaseTypeEnum
from app.modules.purchases.schemas import PurchaseCreate, PurchaseOut

router = APIRouter(prefix="/purchases", tags=["purchases"])


@router.get(
    "",
    response_model=list[PurchaseOut],
    dependencies=[Depends(require_permission("purchases.view"))],
)
async def list_purchases(
    db: AsyncSession = Depends(get_db),
    type_filter: PurchaseTypeEnum | None = Query(default=None, alias="type"),
) -> list[PurchaseOut]:
    items = await service.list_purchases(db, type_filter=type_filter)
    return [PurchaseOut.model_validate(p) for p in items]


@router.post(
    "",
    response_model=PurchaseOut,
    status_code=201,
    dependencies=[Depends(require_permission("purchases.create"))],
)
async def create_purchase(
    payload: PurchaseCreate,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> PurchaseOut:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    device_uuid = UUIDType(user["device_id"]) if user.get("device_id") else None
    purchase = await service.create_purchase(
        db, payload, user_id=user_uuid, device_id=device_uuid
    )
    return PurchaseOut.model_validate(purchase)


@router.get(
    "/{purchase_id}",
    response_model=PurchaseOut,
    dependencies=[Depends(require_permission("purchases.view"))],
)
async def get_purchase(purchase_id: UUID, db: AsyncSession = Depends(get_db)) -> PurchaseOut:
    purchase = await service.get_purchase(db, purchase_id)
    return PurchaseOut.model_validate(purchase)