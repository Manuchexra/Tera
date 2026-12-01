import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.events import write_event
from app.core.exceptions import ConflictError, NotFoundError
from app.modules.products.models import Product
from app.modules.sales.models import (
    Debt,
    DebtStatusEnum,
    Payment,
    PaymentAllocation,
    Sale,
    SaleItem,
    SalePaymentTypeEnum,
)
from app.modules.sales.schemas import PaymentCreate, SaleCreate
from app.modules.stock.models import ItemTypeEnum, LocationTypeEnum, MovementDirectionEnum
from app.modules.stock.service import _apply_movement, get_balance
from app.modules.stores.models import Store
from app.modules.users.models import User, UserTask
from app.modules.telegram.service import notify_payment_received, notify_sale_created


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
        raise ConflictError("Faqat agent sotuv qila oladi")


async def _get_store_debt_total(db: AsyncSession, store_id: UUID) -> Decimal:
    """Do'konning bahssiz qarz summasi."""
    rows = await db.scalars(
        select(Debt).where(
            Debt.store_id == store_id,
            Debt.is_disputed.is_(False),
            Debt.status.in_([DebtStatusEnum.OPEN, DebtStatusEnum.PARTIALLY_PAID]),
        )
    )
    return sum((d.remaining_amount for d in rows), Decimal("0.00"))


async def list_sales(
    db: AsyncSession,
    *,
    store_id: UUID | None = None,
    agent_id: UUID | None = None,
) -> list[Sale]:
    stmt = select(Sale).order_by(Sale.occurred_at.desc())
    if store_id is not None:
        stmt = stmt.where(Sale.store_id == store_id)
    if agent_id is not None:
        stmt = stmt.where(Sale.agent_id == agent_id)
    result = await db.scalars(stmt)
    return list(result)


async def get_sale(db: AsyncSession, sale_id: UUID) -> Sale:
    sale = await db.get(Sale, sale_id)
    if sale is None:
        raise NotFoundError("Sotuv topilmadi")
    return sale


async def get_sale_items(db: AsyncSession, sale_id: UUID) -> list[SaleItem]:
    result = await db.scalars(select(SaleItem).where(SaleItem.sale_id == sale_id))
    return list(result)


async def create_sale(
    db: AsyncSession,
    payload: SaleCreate,
    *,
    user_id: UUID,
    device_id: UUID | None = None,
) -> Sale:
    store = await _validate_store(db, payload.store_id)
    await _validate_agent(db, user_id)

    # Build items and check custody
    items: list[SaleItem] = []
    total_amount = Decimal("0.00")

    for item in payload.items:
        product = await db.get(Product, item.product_id)
        if product is None:
            raise NotFoundError(f"Mahsulot topilmadi: {item.product_id}")
        if not product.is_active:
            raise ConflictError(f"Mahsulot arxivlangan: {product.name}")

        custody = await get_balance(
            db,
            location_type=LocationTypeEnum.AGENT_CUSTODY,
            location_id=user_id,
            item_type=ItemTypeEnum.PRODUCT,
            item_id=item.product_id,
        )
        if custody < item.quantity:
            raise ConflictError(
                f"Zimmada yetarli emas: {product.name} (kerak {item.quantity}, bor {custody})"
            )

        unit_price = product.sale_price
        line_total = (unit_price * item.quantity).quantize(Decimal("0.01"))
        items.append(
            SaleItem(
                product_id=item.product_id,
                quantity=item.quantity,
                unit_price=unit_price,
                discount_amount=Decimal("0.00"),
                total_price=line_total,
            )
        )
        total_amount += line_total

    if payload.discount_amount > total_amount:
        raise ConflictError("Chegirma jami summadan oshib ketdi")
    net_amount = total_amount - payload.discount_amount

    total_paid = payload.paid_cash + payload.paid_card
    if total_paid > net_amount:
        raise ConflictError("To'langan summa jami summadan oshib ketdi")

    debt_amount = net_amount - total_paid

    # Credit limit check (if debt)
    if debt_amount > 0:
        current_debt = await _get_store_debt_total(db, payload.store_id)
        if current_debt + debt_amount > store.credit_limit:
            raise ConflictError(
                f"Qarz limiti oshib ketdi: joriy qarz {current_debt} + yangi {debt_amount} "
                f"> limit {store.credit_limit}"
            )

    # Payment type
    if total_paid == 0:
        payment_type = SalePaymentTypeEnum.DEBT
    elif debt_amount == 0:
        if payload.paid_cash > 0 and payload.paid_card > 0:
            payment_type = SalePaymentTypeEnum.MIXED
        elif payload.paid_card > 0:
            payment_type = SalePaymentTypeEnum.CARD
        else:
            payment_type = SalePaymentTypeEnum.CASH
    else:
        payment_type = SalePaymentTypeEnum.MIXED

    event_id = payload.event_id or uuid.uuid4()
    occurred_at = payload.occurred_at or datetime.now(UTC)

    event = await write_event(
        db,
        event_type="sale.created",
        aggregate_type="sale",
        aggregate_id=event_id,
        occurred_at=occurred_at,
        event_id=event_id,
        payload={
            "store_id": str(payload.store_id),
            "agent_id": str(user_id),
            "items": [
                {
                    "product_id": str(i.product_id),
                    "quantity": i.quantity,
                    "unit_price": str(i.unit_price),
                }
                for i in items
            ],
            "total_amount": str(total_amount),
            "discount_amount": str(payload.discount_amount),
            "net_amount": str(net_amount),
            "paid_cash": str(payload.paid_cash),
            "paid_card": str(payload.paid_card),
            "debt_amount": str(debt_amount),
            "payment_type": payment_type.value,
        },
        user_id=user_id,
        device_id=device_id,
        gps_lat=payload.gps_lat,
        gps_lng=payload.gps_lng,
    )

    sale = Sale(
        store_id=payload.store_id,
        agent_id=user_id,
        total_amount=total_amount,
        discount_amount=payload.discount_amount,
        net_amount=net_amount,
        paid_cash=payload.paid_cash,
        paid_card=payload.paid_card,
        debt_amount=debt_amount,
        payment_type=payment_type,
        note=payload.note,
        event_id=event.id,
        occurred_at=occurred_at,
        gps_lat=payload.gps_lat,
        gps_lng=payload.gps_lng,
    )
    db.add(sale)
    await db.flush()

    for item in items:
        item.sale_id = sale.id
        db.add(item)
    await db.flush()

    # Stock: agent custody OUT
    for item in items:
        await _apply_movement(
            db,
            event_id=event.id,
            direction=MovementDirectionEnum.OUT,
            location_type=LocationTypeEnum.AGENT_CUSTODY,
            location_id=user_id,
            item_type=ItemTypeEnum.PRODUCT,
            item_id=item.product_id,
            quantity=Decimal(item.quantity),
            reference_type="sale",
            reference_id=sale.id,
            note=None,
            occurred_at=occurred_at,
        )

    # Debt
    if debt_amount > 0:
        due_date = occurred_at + timedelta(days=store.debt_term_days)
        debt = Debt(
            store_id=payload.store_id,
            sale_id=sale.id,
            original_amount=debt_amount,
            paid_amount=Decimal("0.00"),
            remaining_amount=debt_amount,
            status=DebtStatusEnum.OPEN,
            due_date=due_date,
        )
        db.add(debt)
        await db.flush()

    await notify_sale_created(db, sale.id)
    return sale


async def create_payment(
    db: AsyncSession,
    payload: PaymentCreate,
    *,
    user_id: UUID,
    device_id: UUID | None = None,
) -> Payment:
    store = await _validate_store(db, payload.store_id)

    # Open debts (oldest first)
    rows = await db.scalars(
        select(Debt)
        .where(
            Debt.store_id == payload.store_id,
            Debt.status.in_([DebtStatusEnum.OPEN, DebtStatusEnum.PARTIALLY_PAID]),
            Debt.is_disputed.is_(False),
        )
        .order_by(Debt.due_date.asc())
    )
    debts = list(rows)

    total_debt = sum((d.remaining_amount for d in debts), Decimal("0.00"))
    if payload.amount > total_debt:
        raise ConflictError(
            f"To'lov summasi qarzdan oshib ketdi (qarz {total_debt}, to'lov {payload.amount})"
        )

    event_id = payload.event_id or uuid.uuid4()
    occurred_at = datetime.now(UTC)

    event = await write_event(
        db,
        event_type="payment.created",
        aggregate_type="payment",
        aggregate_id=event_id,
        occurred_at=occurred_at,
        event_id=event_id,
        payload={
            "store_id": str(payload.store_id),
            "amount": str(payload.amount),
            "payment_type": payload.payment_type,
        },
        user_id=user_id,
        device_id=device_id,
    )

    payment = Payment(
        store_id=payload.store_id,
        amount=payload.amount,
        payment_type=payload.payment_type,
        accepted_by=user_id,
        event_id=event.id,
        occurred_at=occurred_at,
        note=payload.note,
    )
    db.add(payment)
    await db.flush()

    # Allocate to oldest debts
    remaining = payload.amount
    for debt in debts:
        if remaining <= 0:
            break
        alloc = min(remaining, debt.remaining_amount)
        debt.paid_amount += alloc
        debt.remaining_amount -= alloc
        if debt.remaining_amount == 0:
            debt.status = DebtStatusEnum.PAID
        else:
            debt.status = DebtStatusEnum.PARTIALLY_PAID

        allocation = PaymentAllocation(
            payment_id=payment.id,
            debt_id=debt.id,
            amount=alloc,
        )
        db.add(allocation)
        remaining -= alloc

    await db.flush()
    await notify_payment_received(db, payment.id)
    return payment


async def get_store_debts(db: AsyncSession, store_id: UUID) -> list[Debt]:
    result = await db.scalars(
        select(Debt).where(Debt.store_id == store_id).order_by(Debt.due_date.asc())
    )
    return list(result)


async def get_store_balance(db: AsyncSession, store_id: UUID) -> dict:
    rows = await db.scalars(
        select(Debt).where(
            Debt.store_id == store_id,
            Debt.status.in_([DebtStatusEnum.OPEN, DebtStatusEnum.PARTIALLY_PAID]),
        )
    )
    debts = list(rows)
    total = sum((d.remaining_amount for d in debts), Decimal("0.00"))
    disputed = sum((d.remaining_amount for d in debts if d.is_disputed), Decimal("0.00"))
    return {
        "store_id": store_id,
        "total_debt": total,
        "disputed_debt": disputed,
        "undisputed_debt": total - disputed,
        "open_debts_count": len(debts),
    }