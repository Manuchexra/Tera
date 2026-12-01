import uuid
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.events import write_event
from app.core.exceptions import ConflictError, NotFoundError
from app.modules.products.models import Product
from app.modules.returns.models import (
    Return,
    ReturnConditionEnum,
    ReturnItem,
    ReturnReasonEnum,
    ReturnStatusEnum,
)
from app.modules.returns.schemas import LinkSaleRequest, ReturnAcceptRequest, ReturnCreate
from app.modules.sales.models import Debt, DebtStatusEnum, Sale, SaleItem
from app.modules.stock.models import ItemTypeEnum, LocationTypeEnum, MovementDirectionEnum
from app.modules.stock.service import _apply_movement, get_balance
from app.modules.stores.models import Store
from app.modules.users.models import User, UserTask
from app.modules.telegram.service import notify_return_accepted


async def _validate_store(db: AsyncSession, store_id: UUID) -> Store:
    store = await db.get(Store, store_id)
    if store is None:
        raise NotFoundError("Do'kon topilmadi")
    if not store.is_active:
        raise ConflictError("Do'kon to'xtatilgan")
    return store


async def _validate_agent(db: AsyncSession, user_id: UUID) -> None:
    user = await db.get(User, user_id)
    if user is None or not user.is_active:
        raise ConflictError("Foydalanuvchi faol emas")
    is_agent = await db.scalar(
        select(UserTask).where(UserTask.user_id == user_id, UserTask.task == "agent")
    )
    if is_agent is None:
        raise ConflictError("Faqat agent qaytim e'lon qila oladi")


async def _get_sale_items(db: AsyncSession, sale_id: UUID) -> list[SaleItem]:
    rows = await db.scalars(select(SaleItem).where(SaleItem.sale_id == sale_id))
    return list(rows)


async def _get_store_open_debts(db: AsyncSession, store_id: UUID) -> list[Debt]:
    rows = await db.scalars(
        select(Debt)
        .where(
            Debt.store_id == store_id,
            Debt.status.in_([DebtStatusEnum.OPEN, DebtStatusEnum.PARTIALLY_PAID]),
            Debt.is_disputed.is_(False),
        )
        .order_by(Debt.due_date.asc())
    )
    return list(rows)


async def _apply_debt_reduction(
    db: AsyncSession, store_id: UUID, amount: Decimal
) -> Decimal:
    debts = await _get_store_open_debts(db, store_id)
    remaining = amount
    debt_reduced = Decimal("0.00")
    for debt in debts:
        if remaining <= 0:
            break
        allocation = min(remaining, debt.remaining_amount)
        debt.remaining_amount -= allocation
        debt.status = (
            DebtStatusEnum.PAID
            if debt.remaining_amount == 0
            else DebtStatusEnum.PARTIALLY_PAID
        )
        debt_reduced += allocation
        remaining -= allocation
    await db.flush()
    return debt_reduced


async def _compute_value(
    db: AsyncSession, sale_id: UUID | None, items: list
) -> tuple[Decimal, list[tuple[UUID, int, Decimal, Decimal]]]:
    """Har bir item uchun narxni aniqlaydi. sale_id bo'lsa, asl narxni ishlatadi."""
    sale_prices: dict[UUID, Decimal] = {}
    if sale_id is not None:
        sale_items = await _get_sale_items(db, sale_id)
        for si in sale_items:
            sale_prices[si.product_id] = si.unit_price

    total = Decimal("0.00")
    result = []
    for item in items:
        if sale_id is not None and item.product_id in sale_prices:
            price = sale_prices[item.product_id]
        else:
            product = await db.get(Product, item.product_id)
            if product is None:
                raise NotFoundError(f"Mahsulot topilmadi: {item.product_id}")
            price = product.sale_price
        line_total = (price * item.quantity).quantize(Decimal("0.01"))
        result.append((item.product_id, item.quantity, price, line_total))
        total += line_total
    return total, result


async def list_returns(
    db: AsyncSession,
    *,
    store_id: UUID | None = None,
    status: ReturnStatusEnum | None = None,
) -> list[Return]:
    stmt = select(Return).order_by(Return.declared_at.desc())
    if store_id is not None:
        stmt = stmt.where(Return.store_id == store_id)
    if status is not None:
        stmt = stmt.where(Return.status == status)
    result = await db.scalars(stmt)
    return list(result)


async def get_return(db: AsyncSession, return_id: UUID) -> Return:
    ret = await db.get(Return, return_id)
    if ret is None:
        raise NotFoundError("Qaytim topilmadi")
    return ret


async def get_return_items(db: AsyncSession, return_id: UUID) -> list[ReturnItem]:
    result = await db.scalars(select(ReturnItem).where(ReturnItem.return_id == return_id))
    return list(result)


async def declare_return(
    db: AsyncSession,
    payload: ReturnCreate,
    *,
    user_id: UUID,
    device_id: UUID | None = None,
) -> Return:
    store = await _validate_store(db, payload.store_id)
    await _validate_agent(db, user_id)

    # Validate sale if linked
    if payload.sale_id is not None:
        sale = await db.get(Sale, payload.sale_id)
        if sale is None:
            raise NotFoundError("Sotuv topilmadi")
        if sale.store_id != payload.store_id:
            raise ConflictError("Sotuv boshqa do'konga tegishli")

    # Check custody (agent has these items)
    for item in payload.items:
        custody = await get_balance(
            db,
            location_type=LocationTypeEnum.AGENT_CUSTODY,
            location_id=user_id,
            item_type=ItemTypeEnum.PRODUCT,
            item_id=item.product_id,
        )
        if custody < item.quantity:
            raise ConflictError(
                f"Zimmada yetarli emas: {item.product_id} (kerak {item.quantity}, bor {custody})"
            )

    # Check photo for expired/damaged
    has_damaged = any(
        i.condition in (ReturnConditionEnum.EXPIRED, ReturnConditionEnum.DAMAGED)
        for i in payload.items
    )
    if has_damaged and not payload.photo_url:
        raise ConflictError("Muddati o'tgan yoki shikastlangan qaytimda rasm majburiy")

    total_value, computed = await _compute_value(db, payload.sale_id, payload.items)
    total_quantity = sum(i.quantity for i in payload.items)

    event_id = payload.event_id or uuid.uuid4()
    declared_at = payload.declared_at or datetime.now(UTC)

    event = await write_event(
        db,
        event_type="return.declared",
        aggregate_type="return",
        aggregate_id=event_id,
        occurred_at=declared_at,
        event_id=event_id,
        payload={
            "store_id": str(payload.store_id),
            "sale_id": str(payload.sale_id) if payload.sale_id else None,
            "agent_id": str(user_id),
            "items": [
                {
                    "product_id": str(i.product_id),
                    "quantity": i.quantity,
                    "reason": i.reason.value,
                    "condition": i.condition.value,
                }
                for i in payload.items
            ],
            "total_value": str(total_value),
        },
        user_id=user_id,
        device_id=device_id,
    )

    ret = Return(
        store_id=payload.store_id,
        sale_id=payload.sale_id,
        agent_id=user_id,
        status=ReturnStatusEnum.DECLARED,
        total_quantity=total_quantity,
        total_value=total_value,
        debt_reduced=Decimal("0.00"),
        is_linked=payload.sale_id is not None,
        declared_at=declared_at,
        event_id=event.id,
        note=payload.note,
        photo_url=payload.photo_url,
    )
    db.add(ret)
    await db.flush()

    for item, (product_id, qty, price, line_total) in zip(payload.items, computed):
        ret_item = ReturnItem(
            return_id=ret.id,
            product_id=product_id,
            quantity=qty,
            unit_price=price,
            total_value=line_total,
            reason=item.reason,
            condition=item.condition,
        )
        db.add(ret_item)
    await db.flush()
    return ret


async def accept_return(
    db: AsyncSession,
    return_id: UUID,
    payload: ReturnAcceptRequest,
    *,
    user_id: UUID,
    device_id: UUID | None = None,
) -> Return:
    ret = await get_return(db, return_id)
    if ret.status != ReturnStatusEnum.DECLARED:
        raise ConflictError(f"Qaytim holati noto'g'ri: {ret.status.value}")

    items = await get_return_items(db, return_id)

    # Update counted quantities if provided
    counted_map: dict[str, int] = {}
    for c in payload.counted_items:
        pid = c.get("product_id")
        if pid:
            counted_map[str(pid)] = int(c.get("counted_quantity", 0))

    occurred_at = datetime.now(UTC)

    # Accept: stock movement IN (finished_goods)
    for item in items:
        counted = counted_map.get(str(item.product_id), item.quantity)
        item.counted_quantity = counted
        if counted > 0:
            await _apply_movement(
                db,
                event_id=ret.event_id,
                direction=MovementDirectionEnum.IN,
                location_type=LocationTypeEnum.FINISHED_GOODS,
                location_id=None,
                item_type=ItemTypeEnum.PRODUCT,
                item_id=item.product_id,
                quantity=Decimal(counted),
                reference_type="return",
                reference_id=ret.id,
                note=payload.note,
                occurred_at=occurred_at,
            )
            # Agent custody OUT
            await _apply_movement(
                db,
                event_id=ret.event_id,
                direction=MovementDirectionEnum.OUT,
                location_type=LocationTypeEnum.AGENT_CUSTODY,
                location_id=ret.agent_id,
                item_type=ItemTypeEnum.PRODUCT,
                item_id=item.product_id,
                quantity=Decimal(counted),
                reference_type="return",
                reference_id=ret.id,
                note=None,
                occurred_at=occurred_at,
            )

    # Debt reduction (only if linked)
    debt_reduced = Decimal("0.00")
    if ret.is_linked and ret.sale_id is not None:
        debt_reduced = await _apply_debt_reduction(db, ret.store_id, ret.total_value)

    # Write accept event
    accept_event_id = payload.event_id or uuid.uuid4()
    accept_event = await write_event(
        db,
        event_type="return.accepted",
        aggregate_type="return",
        aggregate_id=ret.id,
        occurred_at=occurred_at,
        event_id=accept_event_id,
        payload={
            "counted_items": [
                {
                    "product_id": str(i.product_id),
                    "counted_quantity": i.counted_quantity,
                }
                for i in items
            ],
            "debt_reduced": str(debt_reduced),
        },
        user_id=user_id,
        device_id=device_id,
    )

    ret.status = ReturnStatusEnum.ACCEPTED
    ret.accepted_at = occurred_at
    ret.accepted_by = user_id
    ret.debt_reduced = debt_reduced
    ret.accept_event_id = accept_event.id
    if payload.note:
        ret.note = (ret.note or "") + "\n" + payload.note
    if payload.photo_url:
        ret.photo_url = payload.photo_url
    await db.flush()
    await notify_return_accepted(db, ret.id)
    return ret


async def link_sale(
    db: AsyncSession,
    return_id: UUID,
    payload: LinkSaleRequest,
    *,
    user_id: UUID,
    device_id: UUID | None = None,
) -> Return:
    ret = await get_return(db, return_id)
    if ret.is_linked:
        raise ConflictError("Qaytim allaqachon bog'langan")
    sale = await db.get(Sale, payload.sale_id)
    if sale is None:
        raise NotFoundError("Sotuv topilmadi")
    if sale.store_id != ret.store_id:
        raise ConflictError("Sotuv boshqa do'konga tegishli")

    debt_reduced = Decimal("0.00")
    if ret.status == ReturnStatusEnum.ACCEPTED:
        debt_reduced = await _apply_debt_reduction(db, ret.store_id, ret.total_value)

    event_id = payload.event_id or uuid.uuid4()
    occurred_at = datetime.now(UTC)
    await write_event(
        db,
        event_type="return.linked",
        aggregate_type="return",
        aggregate_id=ret.id,
        occurred_at=occurred_at,
        event_id=event_id,
        payload={
            "sale_id": str(payload.sale_id),
            "debt_reduced": str(debt_reduced),
        },
        user_id=user_id,
        device_id=device_id,
    )

    ret.sale_id = payload.sale_id
    ret.is_linked = True
    ret.debt_reduced += debt_reduced
    await db.flush()
    return ret


async def get_return_rate(db: AsyncSession, store_id: UUID) -> dict:
    """Oxirgi 30 kundagi qaytim foizi."""
    from datetime import timedelta

    since = datetime.now(UTC) - timedelta(days=30)

    returns = await db.scalars(
        select(Return).where(
            Return.store_id == store_id,
            Return.declared_at >= since,
            Return.status.in_([ReturnStatusEnum.ACCEPTED, ReturnStatusEnum.DECLARED]),
        )
    )
    total_returned = sum(r.total_quantity for r in returns)

    sales = await db.scalars(
        select(Sale).where(Sale.store_id == store_id, Sale.occurred_at >= since)
    )
    total_sold = 0
    for s in sales:
        items = await _get_sale_items(db, s.id)
        total_sold += sum(i.quantity for i in items)

    if total_sold == 0:
        return {"store_id": store_id, "return_rate": Decimal("0.00"), "warning": False}

    rate = (Decimal(total_returned) / Decimal(total_sold) * Decimal("100")).quantize(
        Decimal("0.01")
    )
    return {
        "store_id": store_id,
        "return_rate": rate,
        "warning": rate > Decimal("50.00"),
    }