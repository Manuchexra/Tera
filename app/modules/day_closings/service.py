import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.events import write_event
from app.core.exceptions import ConflictError, NotFoundError, PermissionDeniedError
from app.modules.day_closings.models import (
    DayClosing,
    DayClosingItem,
    DayClosingStatusEnum,
)
from app.modules.day_closings.schemas import (
    DayClosingFinalize,
    DayClosingPreviewOut,
    DayClosingReceive,
    DayClosingSubmit,
)
from app.modules.loadings.models import Loading, LoadingItem, LoadingStatusEnum
from app.modules.products.models import Product
from app.modules.returns.models import Return, ReturnItem, ReturnStatusEnum
from app.modules.sales.models import Payment, Sale, SaleItem
from app.modules.stock.models import ItemTypeEnum, LocationTypeEnum
from app.modules.stock.service import get_balance
from app.modules.stores.models import Store
from app.modules.users.models import User, UserTask


async def _validate_agent(db: AsyncSession, agent_id: UUID) -> User:
    agent = await db.get(User, agent_id)
    if agent is None or not agent.is_active:
        raise NotFoundError("Agent topilmadi yoki faol emas")
    is_agent = await db.scalar(
        select(UserTask).where(UserTask.user_id == agent_id, UserTask.task == "agent")
    )
    if is_agent is None:
        raise ConflictError("Bu foydalanuvchi agent vazifasiga ega emas")
    return agent


async def _get_agent_products(db: AsyncSession, agent_id: UUID) -> list[UUID]:
    """Agent zimmasida bo'lgan yoki kun davomida olgan barcha mahsulotlar."""
    result = set()

    # Custody products (qoldiq > 0)
    from app.modules.stock.models import StockBalance

    rows = await db.scalars(
        select(StockBalance.item_id).where(
            StockBalance.location_type == LocationTypeEnum.AGENT_CUSTODY,
            StockBalance.location_id == agent_id,
            StockBalance.item_type == ItemTypeEnum.PRODUCT,
        )
    )
    result.update(rows)

    return list(result)


async def _build_preview(
    db: AsyncSession, agent_id: UUID, closing_date: date
) -> dict:
    day_start = datetime.combine(closing_date, datetime.min.time(), tzinfo=UTC)
    day_end = day_start + timedelta(days=1)

    # Products: custody at start of day + anything loaded today
    product_ids: set[UUID] = set()

    # Loaded today
    loadings = list(await db.scalars(
        select(Loading).where(
            Loading.agent_id == agent_id,
            Loading.status == LoadingStatusEnum.ACCEPTED,
            Loading.accepted_at >= day_start,
            Loading.accepted_at < day_end,
        )
    ))
    for l in loadings:
        items = await db.scalars(select(LoadingItem).where(LoadingItem.loading_id == l.id))
        for i in items:
            product_ids.add(i.product_id)

    # Sold today
    sales = list(await db.scalars(
        select(Sale).where(
            Sale.agent_id == agent_id,
            Sale.occurred_at >= day_start,
            Sale.occurred_at < day_end,
        )
    ))
    for s in sales:
        items = await db.scalars(select(SaleItem).where(SaleItem.sale_id == s.id))
        for i in items:
            product_ids.add(i.product_id)

    # Returned today
    returns = list(await db.scalars(
        select(Return).where(
            Return.agent_id == agent_id,
            Return.declared_at >= day_start,
            Return.declared_at < day_end,
            Return.status.in_([ReturnStatusEnum.DECLARED, ReturnStatusEnum.ACCEPTED]),
        )
    ))
    for r in returns:
        items = await db.scalars(select(ReturnItem).where(ReturnItem.return_id == r.id))
        for i in items:
            product_ids.add(i.product_id)

    # Build items
    items_data = []
    for pid in product_ids:
        product = await db.get(Product, pid)
        if product is None:
            continue

        # Loaded today
        loaded = 0
        for l in loadings:
            l_items = await db.scalars(
                select(LoadingItem).where(LoadingItem.loading_id == l.id, LoadingItem.product_id == pid)
            )
            loaded += sum(i.quantity for i in l_items)

        # Sold today
        sold = 0
        for s in sales:
            s_items = await db.scalars(
                select(SaleItem).where(SaleItem.sale_id == s.id, SaleItem.product_id == pid)
            )
            sold += sum(i.quantity for i in s_items)

        # Returned today
        returned = 0
        for r in returns:
            r_items = await db.scalars(
                select(ReturnItem).where(ReturnItem.return_id == r.id, ReturnItem.product_id == pid)
            )
            returned += sum(i.quantity for i in r_items)

        # Current custody (should equal closing)
        current = await get_balance(
            db,
            location_type=LocationTypeEnum.AGENT_CUSTODY,
            location_id=agent_id,
            item_type=ItemTypeEnum.PRODUCT,
            item_id=pid,
        )
        current_int = int(current)

        # Opening = current - loaded + sold - returned + (something)
        # Simpler: opening = closing - loaded + sold + returned_out - returned_in
        # Actually: closing = opening + loaded - sold - returned_to_warehouse
        # Here returned counts as out from agent. So:
        # closing = opening + loaded - sold - returned
        # → opening = closing - loaded + sold + returned
        opening = current_int - loaded + sold + returned

        items_data.append({
            "product_id": pid,
            "opening_quantity": max(opening, 0),
            "loaded_quantity": loaded,
            "returned_quantity": returned,
            "sold_quantity": sold,
            "closing_quantity": current_int,
            "counted_quantity": None,
            "difference": 0,
        })

    # Cash calculation
    cash_from_sales = sum((s.paid_cash for s in sales), Decimal("0.00"))
    payments = await db.scalars(
        select(Payment).where(
            Payment.accepted_by == agent_id,
            Payment.payment_type == "cash",
            Payment.occurred_at >= day_start,
            Payment.occurred_at < day_end,
        )
    )
    cash_from_payments = sum((p.amount for p in payments), Decimal("0.00"))

    expected_cash = cash_from_sales + cash_from_payments

    return {
        "agent_id": agent_id,
        "closing_date": closing_date,
        "items": items_data,
        "expected_cash": expected_cash,
        "expected_cash_from_sales": cash_from_sales,
        "expected_cash_from_payments": cash_from_payments,
        "expected_cash_from_returns": Decimal("0.00"),
        "road_expense": Decimal("0.00"),
        "net_expected_cash": expected_cash,
    }


async def preview_day_closing(
    db: AsyncSession, agent_id: UUID, closing_date: date | None = None
) -> DayClosingPreviewOut:
    await _validate_agent(db, agent_id)
    target = closing_date or date.today()
    data = await _build_preview(db, agent_id, target)
    return DayClosingPreviewOut(**data)


async def list_day_closings(
    db: AsyncSession,
    *,
    agent_id: UUID | None = None,
    status: DayClosingStatusEnum | None = None,
) -> list[DayClosing]:
    stmt = select(DayClosing).order_by(DayClosing.closing_date.desc())
    if agent_id is not None:
        stmt = stmt.where(DayClosing.agent_id == agent_id)
    if status is not None:
        stmt = stmt.where(DayClosing.status == status)
    result = await db.scalars(stmt)
    return list(result)


async def get_day_closing(db: AsyncSession, dc_id: UUID) -> DayClosing:
    dc = await db.get(DayClosing, dc_id)
    if dc is None:
        raise NotFoundError("Kun yopish topilmadi")
    return dc


async def get_day_closing_items(db: AsyncSession, dc_id: UUID) -> list[DayClosingItem]:
    result = await db.scalars(
        select(DayClosingItem).where(DayClosingItem.day_closing_id == dc_id)
    )
    return list(result)


async def submit_day_closing(
    db: AsyncSession,
    payload: DayClosingSubmit,
    *,
    user_id: UUID,
    device_id: UUID | None = None,
) -> DayClosing:
    await _validate_agent(db, user_id)

    # Check if exists
    existing = await db.scalar(
        select(DayClosing).where(
            DayClosing.agent_id == user_id,
            DayClosing.closing_date == payload.closing_date,
        )
    )
    if existing is not None and existing.status != DayClosingStatusEnum.DRAFT:
        raise ConflictError(f"Bu kun allaqachon yopilgan: {existing.status.value}")

    # Build preview to compute expected values
    preview = await _build_preview(db, user_id, payload.closing_date)
    preview_items = {i["product_id"]: i for i in preview["items"]}

    # Verify submitted items match
    total_diff = 0
    items_to_create = []
    for item in payload.items:
        if item.product_id not in preview_items:
            raise ConflictError(f"Mahsulot kun balansida yo'q: {item.product_id}")
        p = preview_items[item.product_id]
        diff = item.counted_quantity - p["closing_quantity"]
        if diff != 0:
            total_diff += diff
        items_to_create.append({
            "product_id": item.product_id,
            "opening_quantity": p["opening_quantity"],
            "loaded_quantity": p["loaded_quantity"],
            "returned_quantity": p["returned_quantity"],
            "sold_quantity": p["sold_quantity"],
            "closing_quantity": p["closing_quantity"],
            "counted_quantity": item.counted_quantity,
            "difference": diff,
        })

    # Tovar farqi bo'lsa → 409
    if total_diff != 0:
        raise ConflictError(
            f"Tovar balansida farq bor: {total_diff}. Kun yopilmaydi."
        )

    # Cash
    expected_cash = preview["expected_cash"]
    cash_diff = payload.counted_cash - expected_cash
    net_expected = expected_cash - payload.road_expense

    if cash_diff != 0 and not payload.cash_note:
        raise ConflictError("Naqd pul farqi bor, izoh majburiy")

    occurred_at = datetime.now(UTC)

    if existing is None:
        dc = DayClosing(
            agent_id=user_id,
            closing_date=payload.closing_date,
            status=DayClosingStatusEnum.SUBMITTED,
            expected_cash=expected_cash,
            counted_cash=payload.counted_cash,
            cash_difference=cash_diff,
            road_expense=payload.road_expense,
            cash_note=payload.cash_note,
            general_note=payload.general_note,
            submitted_at=occurred_at,
        )
        db.add(dc)
        await db.flush()
    else:
        dc = existing
        dc.status = DayClosingStatusEnum.SUBMITTED
        dc.expected_cash = expected_cash
        dc.counted_cash = payload.counted_cash
        dc.cash_difference = cash_diff
        dc.road_expense = payload.road_expense
        dc.cash_note = payload.cash_note
        dc.general_note = payload.general_note
        dc.submitted_at = occurred_at
        await db.flush()

    for data in items_to_create:
        item = DayClosingItem(day_closing_id=dc.id, **data)
        db.add(item)

    event_id = uuid.uuid4()
    event = await write_event(
        db,
        event_type="day_closing.submitted",
        aggregate_type="day_closing",
        aggregate_id=dc.id,
        occurred_at=occurred_at,
        event_id=event_id,
        payload={
            "closing_date": payload.closing_date.isoformat(),
            "expected_cash": str(expected_cash),
            "counted_cash": str(payload.counted_cash),
            "cash_difference": str(cash_diff),
        },
        user_id=user_id,
        device_id=device_id,
    )
    dc.event_id = event.id
    await db.flush()
    return dc


async def receive_day_closing(
    db: AsyncSession,
    dc_id: UUID,
    payload: DayClosingReceive,
    *,
    user_id: UUID,
    device_id: UUID | None = None,
) -> DayClosing:
    dc = await get_day_closing(db, dc_id)
    if dc.status != DayClosingStatusEnum.SUBMITTED:
        raise ConflictError(f"Kun yopish holati noto'g'ri: {dc.status.value}")

    if dc.agent_id == user_id:
        raise PermissionDeniedError("Agent o'z kun yopishini qabul qila olmaydi")

    occurred_at = datetime.now(UTC)

    dc.counted_cash = payload.counted_cash
    if payload.counted_cash != dc.expected_cash:
        if not payload.note:
            raise ConflictError("Naqd farqi bor, izoh majburiy")
        dc.cash_difference = payload.counted_cash - dc.expected_cash
    else:
        dc.cash_difference = Decimal("0.00")

    dc.status = DayClosingStatusEnum.RECEIVED
    dc.received_at = occurred_at
    dc.received_by = user_id
    if payload.note:
        dc.general_note = (dc.general_note or "") + "\n" + payload.note
    await db.flush()

    await write_event(
        db,
        event_type="day_closing.received",
        aggregate_type="day_closing",
        aggregate_id=dc.id,
        occurred_at=occurred_at,
        event_id=uuid.uuid4(),
        payload={
            "counted_cash": str(payload.counted_cash),
            "cash_difference": str(dc.cash_difference),
        },
        user_id=user_id,
        device_id=device_id,
    )
    return dc


async def finalize_day_closing(
    db: AsyncSession,
    dc_id: UUID,
    payload: DayClosingFinalize,
    *,
    user_id: UUID,
    device_id: UUID | None = None,
) -> DayClosing:
    dc = await get_day_closing(db, dc_id)
    if dc.status != DayClosingStatusEnum.RECEIVED:
        raise ConflictError(f"Kun yopish holati noto'g'ri: {dc.status.value}")

    occurred_at = datetime.now(UTC)
    dc.status = DayClosingStatusEnum.FINALIZED
    dc.finalized_at = occurred_at
    dc.finalized_by = user_id
    if payload.note:
        dc.general_note = (dc.general_note or "") + "\n" + payload.note
    await db.flush()

    await write_event(
        db,
        event_type="day_closing.finalized",
        aggregate_type="day_closing",
        occurred_at=occurred_at,
        aggregate_id=dc.id,
        event_id=uuid.uuid4(),
        payload={},
        user_id=user_id,
        device_id=device_id,
    )
    return dc


async def get_overdue(
    db: AsyncSession, on_date: date | None = None
) -> list[DayClosing]:
    target = on_date or date.today()
    # Agents with loadings today but no finalized day closing
    cutoff = datetime.combine(target, datetime.min.time(), tzinfo=UTC) + timedelta(hours=21)

    result = await db.scalars(
        select(DayClosing).where(
            DayClosing.closing_date == target,
            DayClosing.status.in_([DayClosingStatusEnum.DRAFT, DayClosingStatusEnum.SUBMITTED]),
        )
    )
    return list(result)