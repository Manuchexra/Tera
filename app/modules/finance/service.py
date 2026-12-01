import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.events import write_event
from app.core.exceptions import ConflictError, NotFoundError
from app.modules.finance.models import (
    BankAccount,
    BankTransaction,
    CashHandover,
    CashLedger,
    CashMovementTypeEnum,
    Expense,
)
from app.modules.finance.schemas import (
    BankStatementImport,
    CashHandoverAccept,
    CashHandoverCreate,
    ExpenseCreate,
)
from app.modules.purchases.models import Purchase, PurchaseTypeEnum
from app.modules.sales.models import Payment, Sale
from app.modules.users.models import User


async def _current_cash_balance(db: AsyncSession) -> Decimal:
    last = await db.scalar(
        select(CashLedger).order_by(CashLedger.occurred_at.desc()).limit(1)
    )
    return last.balance_after if last else Decimal("0.00")


async def _apply_cash_movement(
    db: AsyncSession,
    *,
    movement_type: CashMovementTypeEnum,
    amount: Decimal,
    reference_type: str,
    reference_id: UUID,
    note: str | None,
    event_id: UUID,
    occurred_at: datetime,
) -> CashLedger:
    current = await _current_cash_balance(db)
    balance_after = current + amount
    if balance_after < 0:
        raise ConflictError(
            f"Naqd kassada yetarli emas (joriy {current}, harakat {amount})"
        )
    entry = CashLedger(
        movement_type=movement_type,
        amount=amount,
        balance_after=balance_after,
        reference_type=reference_type,
        reference_id=reference_id,
        note=note,
        event_id=event_id,
        occurred_at=occurred_at,
    )
    db.add(entry)
    await db.flush()
    return entry


async def get_cash_overview(db: AsyncSession) -> dict:
    today = date.today()
    start = datetime.combine(today, datetime.min.time(), tzinfo=UTC)
    end = start + timedelta(days=1)

    current = await _current_cash_balance(db)

    today_entries = await db.scalars(
        select(CashLedger).where(
            CashLedger.occurred_at >= start,
            CashLedger.occurred_at < end,
        )
    )
    entries = list(today_entries)
    today_in = sum((e.amount for e in entries if e.amount > 0), Decimal("0.00"))
    today_out = sum((-e.amount for e in entries if e.amount < 0), Decimal("0.00"))

    return {
        "current_balance": current,
        "today_in": today_in,
        "today_out": today_out,
        "today_net": today_in - today_out,
    }


async def list_cash_ledger(
    db: AsyncSession,
    *,
    on_date: date | None = None,
    limit: int = 200,
) -> list[CashLedger]:
    stmt = select(CashLedger).order_by(CashLedger.occurred_at.desc()).limit(limit)
    if on_date is not None:
        start = datetime.combine(on_date, datetime.min.time(), tzinfo=UTC)
        end = start + timedelta(days=1)
        stmt = stmt.where(CashLedger.occurred_at >= start, CashLedger.occurred_at < end)
    result = await db.scalars(stmt)
    return list(result)


async def create_expense(
    db: AsyncSession,
    payload: ExpenseCreate,
    *,
    user_id: UUID,
    device_id: UUID | None = None,
) -> Expense:
    event_id = payload.event_id or uuid.uuid4()
    occurred_at = payload.occurred_at or datetime.now(UTC)

    current = await _current_cash_balance(db)
    if current < payload.amount:
        raise ConflictError(
            f"Naqd kassada yetarli emas (joriy {current}, harakat -{payload.amount})"
        )

    event = await write_event(
        db,
        event_type="expense.created",
        aggregate_type="expense",
        aggregate_id=event_id,
        occurred_at=occurred_at,
        event_id=event_id,
        payload={
            "category": payload.category.value,
            "subcategory": payload.subcategory,
            "route": payload.route,
            "amount": str(payload.amount),
        },
        user_id=user_id,
        device_id=device_id,
    )

    expense = Expense(
        category=payload.category,
        subcategory=payload.subcategory,
        route=payload.route,
        amount=payload.amount,
        paid_by=user_id,
        note=payload.note,
        receipt_url=payload.receipt_url,
        event_id=event.id,
        occurred_at=occurred_at,
    )
    db.add(expense)
    await db.flush()

    # Cash out
    await _apply_cash_movement(
        db,
        movement_type=CashMovementTypeEnum.EXPENSE,
        amount=-payload.amount,
        reference_type="expense",
        reference_id=expense.id,
        note=payload.note,
        event_id=event.id,
        occurred_at=occurred_at,
    )
    return expense


async def list_expenses(
    db: AsyncSession,
    *,
    on_date: date | None = None,
    limit: int = 200,
) -> list[Expense]:
    stmt = select(Expense).order_by(Expense.occurred_at.desc()).limit(limit)
    if on_date is not None:
        start = datetime.combine(on_date, datetime.min.time(), tzinfo=UTC)
        end = start + timedelta(days=1)
        stmt = stmt.where(Expense.occurred_at >= start, Expense.occurred_at < end)
    result = await db.scalars(stmt)
    return list(result)


async def create_handover(
    db: AsyncSession,
    payload: CashHandoverCreate,
    *,
    user_id: UUID,
    device_id: UUID | None = None,
) -> CashHandover:
    event_id = payload.event_id or uuid.uuid4()
    occurred_at = datetime.now(UTC)

    event = await write_event(
        db,
        event_type="cash_handover.declared",
        aggregate_type="cash_handover",
        aggregate_id=event_id,
        occurred_at=occurred_at,
        event_id=event_id,
        payload={"declared_amount": str(payload.declared_amount)},
        user_id=user_id,
        device_id=device_id,
    )

    handover = CashHandover(
        from_user_id=user_id,
        declared_amount=payload.declared_amount,
        status="pending",
        event_id=event.id,
        occurred_at=occurred_at,
        note=payload.note,
    )
    db.add(handover)
    await db.flush()
    return handover


async def accept_handover(
    db: AsyncSession,
    handover_id: UUID,
    payload: CashHandoverAccept,
    *,
    user_id: UUID,
    device_id: UUID | None = None,
) -> CashHandover:
    handover = await db.get(CashHandover, handover_id)
    if handover is None:
        raise NotFoundError("Topshirish topilmadi")
    if handover.status != "pending":
        raise ConflictError(f"Topshirish holati noto'g'ri: {handover.status}")
    if handover.from_user_id == user_id:
        raise ConflictError("O'z topshirishingizni qabul qila olmaysiz")

    occurred_at = datetime.now(UTC)
    diff = payload.counted_amount - handover.declared_amount

    if diff != 0 and not payload.note:
        raise ConflictError("Farq bor, izoh majburiy")

    handover.counted_amount = payload.counted_amount
    handover.difference = diff
    handover.status = "accepted"
    handover.to_user_id = user_id
    handover.accepted_at = occurred_at
    if payload.note:
        handover.note = (handover.note or "") + "\n" + payload.note
    await db.flush()

    acceptance_event = await write_event(
        db,
        event_type="cash_handover.accepted",
        aggregate_type="cash_handover",
        aggregate_id=handover.id,
        occurred_at=occurred_at,
        event_id=uuid.uuid4(),
        payload={
            "declared_amount": str(handover.declared_amount),
            "counted_amount": str(payload.counted_amount),
            "difference": str(diff),
        },
        user_id=user_id,
        device_id=device_id,
    )

    # Cash in (actual counted)
    await _apply_cash_movement(
        db,
        movement_type=CashMovementTypeEnum.HANDOVER_IN,
        amount=payload.counted_amount,
        reference_type="cash_handover",
        reference_id=handover.id,
        note=payload.note,
        event_id=acceptance_event.id,
        occurred_at=occurred_at,
    )
    return handover


async def list_handovers(
    db: AsyncSession, *, status: str | None = None
) -> list[CashHandover]:
    stmt = select(CashHandover).order_by(CashHandover.occurred_at.desc())
    if status is not None:
        stmt = stmt.where(CashHandover.status == status)
    result = await db.scalars(stmt)
    return list(result)


async def get_bank_accounts(db: AsyncSession) -> list[BankAccount]:
    result = await db.scalars(select(BankAccount).where(BankAccount.is_active.is_(True)))
    return list(result)


async def import_bank_statement(
    db: AsyncSession,
    payload: BankStatementImport,
    *,
    user_id: UUID,
    device_id: UUID | None = None,
) -> list[BankTransaction]:
    account = await db.get(BankAccount, payload.bank_account_id)
    if account is None:
        raise NotFoundError("Bank hisobi topilmadi")

    created = []
    occurred_at = datetime.now(UTC)
    for tx in payload.transactions:
        bank_tx = BankTransaction(
            bank_account_id=payload.bank_account_id,
            amount=tx.amount,
            direction=tx.direction,
            description=tx.description,
            transaction_date=tx.transaction_date,
            is_matched=False,
        )
        db.add(bank_tx)
        created.append(bank_tx)

        # Update account balance
        if tx.direction == "in":
            account.balance += tx.amount
        else:
            account.balance -= tx.amount
    await db.flush()

    await write_event(
        db,
        event_type="bank.statement_imported",
        aggregate_type="bank_account",
        aggregate_id=payload.bank_account_id,
        occurred_at=occurred_at,
        event_id=uuid.uuid4(),
        payload={"count": len(payload.transactions)},
        user_id=user_id,
        device_id=device_id,
    )
    return created


async def list_unmatched_bank_transactions(
    db: AsyncSession,
) -> list[BankTransaction]:
    result = await db.scalars(
        select(BankTransaction)
        .where(BankTransaction.is_matched.is_(False))
        .order_by(BankTransaction.transaction_date.desc())
    )
    return list(result)


async def match_bank_transaction(
    db: AsyncSession,
    tx_id: UUID,
    payment_id: UUID,
    *,
    user_id: UUID,
    device_id: UUID | None = None,
) -> BankTransaction:
    tx = await db.get(BankTransaction, tx_id)
    if tx is None:
        raise NotFoundError("Bank o'tkazmasi topilmadi")
    if tx.is_matched:
        raise ConflictError("O'tkazma allaqachon solishtirilgan")

    payment = await db.get(Payment, payment_id)
    if payment is None:
        raise NotFoundError("To'lov topilmadi")

    if tx.amount != payment.amount:
        raise ConflictError(
            f"Summalar mos emas (o'tkazma {tx.amount}, to'lov {payment.amount})"
        )

    tx.matched_payment_id = payment_id
    tx.is_matched = True
    await db.flush()

    await write_event(
        db,
        event_type="bank.transaction_matched",
        aggregate_type="bank_transaction",
        aggregate_id=tx.id,
        occurred_at=datetime.now(UTC),
        event_id=uuid.uuid4(),
        payload={"payment_id": str(payment_id), "amount": str(tx.amount)},
        user_id=user_id,
        device_id=device_id,
    )
    return tx


async def get_profit(db: AsyncSession, month: str | None = None) -> dict:
    if month:
        year, mon = month.split("-")
        start = datetime(int(year), int(mon), 1, tzinfo=UTC)
    else:
        today = date.today()
        start = datetime(today.year, today.month, 1, tzinfo=UTC)

    if start.month == 12:
        end = datetime(start.year + 1, 1, 1, tzinfo=UTC)
    else:
        end = datetime(start.year, start.month + 1, 1, tzinfo=UTC)

    # Sales
    sales = await db.scalars(
        select(Sale).where(Sale.occurred_at >= start, Sale.occurred_at < end)
    )
    total_sales = sum((s.net_amount for s in sales), Decimal("0.00"))

    # Cost: from production batches (sum of raw material cost)
    from app.modules.production.models import ProductionBatchItem

    batches = await db.scalars(
        select(ProductionBatchItem).where(
            ProductionBatchItem.batch_id.in_(
                select(Sale.sale_id)  # dummy, will be replaced
            )
        )
    ) if False else []

    # Simpler: total purchases in period = cost
    purchases = await db.scalars(
        select(Purchase).where(Purchase.occurred_at >= start, Purchase.occurred_at < end)
    )
    total_cost = sum((p.total_amount + p.road_expense for p in purchases), Decimal("0.00"))

    # Expenses
    expenses = await db.scalars(
        select(Expense).where(Expense.occurred_at >= start, Expense.occurred_at < end)
    )
    total_expenses = sum((e.amount for e in expenses), Decimal("0.00"))

    # Shortfall (from production)
    from app.modules.production.models import ProductionBatch

    prod_batches = await db.scalars(
        select(ProductionBatch).where(
            ProductionBatch.occurred_at >= start, ProductionBatch.occurred_at < end
        )
    )
    total_shortfall_kg = sum((b.shortfall_kg for b in prod_batches), Decimal("0.000"))

    gross_profit = total_sales - total_cost
    net_profit = gross_profit - total_expenses

    return {
        "month": start.strftime("%Y-%m"),
        "total_sales": total_sales,
        "total_cost": total_cost,
        "gross_profit": gross_profit,
        "total_expenses": total_expenses,
        "total_shortfall": total_shortfall_kg,
        "net_profit": net_profit,
    }