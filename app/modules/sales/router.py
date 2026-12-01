from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import CurrentUser, require_permission
from app.modules.sales import service
from app.modules.sales.schemas import (
    DebtOut,
    PaymentCreate,
    PaymentOut,
    SaleCreate,
    SaleItemOut,
    SaleOut,
)

router = APIRouter(prefix="/sales", tags=["sales"])


def _sale_to_out(sale, items) -> SaleOut:
    return SaleOut(
        id=sale.id,
        store_id=sale.store_id,
        agent_id=sale.agent_id,
        total_amount=sale.total_amount,
        discount_amount=sale.discount_amount,
        net_amount=sale.net_amount,
        paid_cash=sale.paid_cash,
        paid_card=sale.paid_card,
        debt_amount=sale.debt_amount,
        payment_type=sale.payment_type,
        note=sale.note,
        occurred_at=sale.occurred_at,
        created_at=sale.created_at,
        items=[SaleItemOut.model_validate(i) for i in items],
    )


@router.get(
    "",
    response_model=list[SaleOut],
    dependencies=[Depends(require_permission("sales.view"))],
)
async def list_sales(
    db: AsyncSession = Depends(get_db),
    store_id: UUID | None = Query(default=None),
    agent_id: UUID | None = Query(default=None),
) -> list[SaleOut]:
    items = await service.list_sales(db, store_id=store_id, agent_id=agent_id)
    out = []
    for s in items:
        s_items = await service.get_sale_items(db, s.id)
        out.append(_sale_to_out(s, s_items))
    return out


@router.post(
    "",
    response_model=SaleOut,
    status_code=201,
    dependencies=[Depends(require_permission("sales.create"))],
)
async def create_sale(
    payload: SaleCreate,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> SaleOut:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    device_uuid = UUIDType(user["device_id"]) if user.get("device_id") else None
    sale = await service.create_sale(
        db, payload, user_id=user_uuid, device_id=device_uuid
    )
    items = await service.get_sale_items(db, sale.id)
    return _sale_to_out(sale, items)


@router.get(
    "/{sale_id}",
    response_model=SaleOut,
    dependencies=[Depends(require_permission("sales.view"))],
)
async def get_sale(sale_id: UUID, db: AsyncSession = Depends(get_db)) -> SaleOut:
    sale = await service.get_sale(db, sale_id)
    items = await service.get_sale_items(db, sale_id)
    return _sale_to_out(sale, items)


@router.get(
    "/stores/{store_id}/debts",
    response_model=list[DebtOut],
    dependencies=[Depends(require_permission("debts.view"))],
)
async def get_store_debts(
    store_id: UUID, db: AsyncSession = Depends(get_db)
) -> list[DebtOut]:
    debts = await service.get_store_debts(db, store_id)
    return [DebtOut.model_validate(d) for d in debts]


@router.get(
    "/stores/{store_id}/balance",
    dependencies=[Depends(require_permission("debts.view"))],
)
async def get_store_balance(store_id: UUID, db: AsyncSession = Depends(get_db)) -> dict:
    return await service.get_store_balance(db, store_id)


@router.post(
    "/payments",
    response_model=PaymentOut,
    status_code=201,
    dependencies=[Depends(require_permission("debts.payment.create"))],
)
async def create_payment(
    payload: PaymentCreate,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> PaymentOut:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    device_uuid = UUIDType(user["device_id"]) if user.get("device_id") else None
    payment = await service.create_payment(
        db, payload, user_id=user_uuid, device_id=device_uuid
    )
    return PaymentOut.model_validate(payment)