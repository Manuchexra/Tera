from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.modules.finance.models import CashMovementTypeEnum, Expense
from app.modules.production.models import ProductionBatch, ProductionBatchItem
from app.modules.products.models import Product
from app.modules.purchases.models import Purchase, PurchaseTypeEnum
from app.modules.returns.models import Return, ReturnItem, ReturnStatusEnum
from app.modules.sales.models import Debt, DebtStatusEnum, Payment, Sale, SaleItem
from app.modules.stock.models import ItemTypeEnum, LocationTypeEnum, StockBalance
from app.modules.stores.models import Store
from app.modules.users.models import User, UserTask


async def _period_bounds(period: str) -> tuple[datetime, datetime, date, date]:
    """Period bo'yicha start/end."""
    now = datetime.now(UTC)
    today = now.date()

    if period == "today":
        start_date = end_date = today
    elif period == "week":
        start_date = today - timedelta(days=7)
        end_date = today
    elif period == "month":
        start_date = today.replace(day=1)
        end_date = today
    else:
        start_date = end_date = today

    start = datetime.combine(start_date, datetime.min.time(), tzinfo=UTC)
    end = datetime.combine(end_date, datetime.max.time(), tzinfo=UTC)
    return start, end, start_date, end_date


async def get_daily_report(db: AsyncSession, on_date: date | None = None) -> dict:
    target = on_date or date.today()
    start = datetime.combine(target, datetime.min.time(), tzinfo=UTC)
    end = start + timedelta(days=1)

    # Sales
    sales = await db.scalars(
        select(Sale).where(Sale.occurred_at >= start, Sale.occurred_at < end)
    )
    sales_list = list(sales)
    total_sales_amount = sum((s.net_amount for s in sales_list), Decimal("0.00"))
    total_cash = sum((s.paid_cash for s in sales_list), Decimal("0.00"))
    total_card = sum((s.paid_card for s in sales_list), Decimal("0.00"))
    new_debt = sum((s.debt_amount for s in sales_list), Decimal("0.00"))

    # Returns
    returns = await db.scalars(
        select(Return).where(Return.declared_at >= start, Return.declared_at < end)
    )
    total_returns = sum((r.total_value for r in returns), Decimal("0.00"))

    # Expenses
    expenses = await db.scalars(
        select(Expense).where(Expense.occurred_at >= start, Expense.occurred_at < end)
    )
    total_expenses = sum((e.amount for e in expenses), Decimal("0.00"))

    # Net profit (simplified)
    net_profit = total_sales_amount - total_expenses

    # Per-agent breakdown
    agent_data: dict[UUID, dict] = {}
    for s in sales_list:
        if s.agent_id not in agent_data:
            agent = await db.get(User, s.agent_id)
            agent_data[s.agent_id] = {
                "agent_id": s.agent_id,
                "agent_name": agent.full_name if agent else "—",
                "sales_amount": Decimal("0.00"),
                "sales_count": 0,
                "cash_collected": Decimal("0.00"),
                "new_debt": Decimal("0.00"),
            }
        agent_data[s.agent_id]["sales_amount"] += s.net_amount
        agent_data[s.agent_id]["sales_count"] += 1
        agent_data[s.agent_id]["cash_collected"] += s.paid_cash + s.paid_card
        agent_data[s.agent_id]["new_debt"] += s.debt_amount

    return {
        "date": target,
        "total_sales_amount": total_sales_amount,
        "total_sales_count": len(sales_list),
        "total_cash_collected": total_cash,
        "total_card_collected": total_card,
        "new_debt": new_debt,
        "total_returns_value": total_returns,
        "total_expenses": total_expenses,
        "net_profit": net_profit,
        "agents": list(agent_data.values()),
    }


async def get_summary(db: AsyncSession, period: str = "today") -> dict:
    start, end, start_date, end_date = await _period_bounds(period)

    sales = await db.scalars(
        select(Sale).where(Sale.occurred_at >= start, Sale.occurred_at <= end)
    )
    sales_list = list(sales)
    total_sales = sum((s.net_amount for s in sales_list), Decimal("0.00"))
    total_collected = sum(
        (s.paid_cash + s.paid_card for s in sales_list), Decimal("0.00")
    )
    total_debt_created = sum((s.debt_amount for s in sales_list), Decimal("0.00"))

    returns = await db.scalars(
        select(Return).where(Return.declared_at >= start, Return.declared_at <= end)
    )
    total_returns = sum((r.total_value for r in returns), Decimal("0.00"))

    expenses = await db.scalars(
        select(Expense).where(Expense.occurred_at >= start, Expense.occurred_at <= end)
    )
    total_expenses = sum((e.amount for e in expenses), Decimal("0.00"))

    return {
        "period": period,
        "start_date": start_date,
        "end_date": end_date,
        "total_sales": total_sales,
        "total_collected": total_collected,
        "total_debt_created": total_debt_created,
        "total_returns": total_returns,
        "total_expenses": total_expenses,
        "net_profit": total_sales - total_expenses,
    }


async def get_store_report(db: AsyncSession, store_id: UUID) -> dict:
    store = await db.get(Store, store_id)
    if store is None:
        raise NotFoundError("Do'kon topilmadi")

    # Opening debt: 30 days ago
    now = datetime.now(UTC)
    month_ago = now - timedelta(days=30)

    sales = await db.scalars(
        select(Sale).where(Sale.store_id == store_id, Sale.occurred_at >= month_ago)
    )
    sales_list = list(sales)
    total_sales = sum((s.net_amount for s in sales_list), Decimal("0.00"))

    payments = await db.scalars(
        select(Payment).where(
            Payment.store_id == store_id, Payment.occurred_at >= month_ago
        )
    )
    total_payments = sum((p.amount for p in payments), Decimal("0.00"))

    returns = await db.scalars(
        select(Return).where(
            Return.store_id == store_id, Return.declared_at >= month_ago
        )
    )
    returns_list = list(returns)
    total_returns = sum((r.total_value for r in returns_list), Decimal("0.00"))

    # Current debt
    debts = await db.scalars(
        select(Debt).where(
            Debt.store_id == store_id,
            Debt.status.in_([DebtStatusEnum.OPEN, DebtStatusEnum.PARTIALLY_PAID]),
        )
    )
    closing_debt = sum((d.remaining_amount for d in debts), Decimal("0.00"))

    # Return rate
    total_sold = 0
    for s in sales_list:
        items = await db.scalars(select(SaleItem).where(SaleItem.sale_id == s.id))
        total_sold += sum(i.quantity for i in items)

    total_returned = sum(r.total_quantity for r in returns_list)
    return_rate = (
        (Decimal(total_returned) / Decimal(total_sold) * Decimal("100")).quantize(
            Decimal("0.01")
        )
        if total_sold > 0
        else Decimal("0.00")
    )

    # Last visit (last sale date)
    last_visit = sales_list[0].occurred_at if sales_list else None

    return {
        "store_id": store_id,
        "store_name": store.name,
        "opening_debt": closing_debt,  # simplified
        "total_sales": total_sales,
        "total_payments": total_payments,
        "total_returns": total_returns,
        "closing_debt": closing_debt,
        "visit_count": len(sales_list),
        "last_visit_at": last_visit,
        "return_rate_percent": return_rate,
    }


async def get_products_report(db: AsyncSession) -> list[dict]:
    products = await db.scalars(select(Product).where(Product.is_active.is_(True)))
    result = []

    for p in products:
        # Sales
        sale_items = await db.scalars(
            select(SaleItem).where(SaleItem.product_id == p.id)
        )
        items = list(sale_items)
        total_sold = sum(i.quantity for i in items)
        total_sold_amount = sum(i.total_price for i in items)

        # Returns
        return_items = await db.scalars(
            select(ReturnItem).where(ReturnItem.product_id == p.id)
        )
        total_returned = sum(i.quantity for i in return_items)

        # Production cost (avg)
        batch_items = await db.scalars(
            select(ProductionBatchItem).where(ProductionBatchItem.product_id == p.id)
        )
        batch_list = list(batch_items)
        total_produced = sum(bi.quantity for bi in batch_list)
        total_cost = sum(bi.total_cost for bi in batch_list)
        avg_cost = (
            (total_cost / total_produced).quantize(Decimal("0.01"))
            if total_produced > 0
            else Decimal("0.00")
        )

        gross_profit = (
            total_sold_amount - (avg_cost * total_sold)
            if total_sold > 0
            else Decimal("0.00")
        )
        markup = (
            ((p.sale_price - avg_cost) / avg_cost * Decimal("100")).quantize(
                Decimal("0.01")
            )
            if avg_cost > 0
            else Decimal("0.00")
        )

        result.append(
            {
                "product_id": p.id,
                "product_name": p.name,
                "total_sold_quantity": total_sold,
                "total_sold_amount": total_sold_amount,
                "total_returned_quantity": total_returned,
                "total_production_cost": total_cost,
                "gross_profit": gross_profit,
                "avg_markup_percent": markup,
            }
        )

    return result


async def get_returns_report(db: AsyncSession) -> dict:
    returns = await db.scalars(select(Return))
    returns_list = list(returns)

    by_status: dict[str, int] = {}
    by_reason: dict[str, int] = {}

    for r in returns_list:
        status = r.status.value
        by_status[status] = by_status.get(status, 0) + 1

        items = await db.scalars(select(ReturnItem).where(ReturnItem.return_id == r.id))
        for item in items:
            reason = item.reason.value
            by_reason[reason] = by_reason.get(reason, 0) + item.quantity

    # Top stores by return count
    store_counts: dict[UUID, int] = {}
    for r in returns_list:
        store_counts[r.store_id] = store_counts.get(r.store_id, 0) + 1

    top_stores = []
    for store_id, count in sorted(store_counts.items(), key=lambda x: -x[1])[:5]:
        store = await db.get(Store, store_id)
        top_stores.append(
            {"store_id": str(store_id), "store_name": store.name if store else "—", "count": count}
        )

    return {
        "total_returns_count": len(returns_list),
        "total_returns_value": sum((r.total_value for r in returns_list), Decimal("0.00")),
        "by_status": by_status,
        "by_reason": by_reason,
        "top_stores": top_stores,
    }


async def get_shortfalls_report(db: AsyncSession) -> dict:
    batches = await db.scalars(
        select(ProductionBatch).order_by(ProductionBatch.occurred_at.desc()).limit(50)
    )
    batch_list = list(batches)

    if not batch_list:
        return {
            "total_batches": 0,
            "total_input_kg": Decimal("0.00"),
            "total_shortfall_kg": Decimal("0.00"),
            "weighted_avg_percent": Decimal("0.00"),
            "min_percent": Decimal("0.00"),
            "max_percent": Decimal("0.00"),
            "recent_batches": [],
        }

    total_input = sum(b.input_weight_kg for b in batch_list)
    total_shortfall = sum(b.shortfall_kg for b in batch_list)
    weighted_avg = (
        (total_shortfall / total_input * Decimal("100")).quantize(Decimal("0.01"))
        if total_input > 0
        else Decimal("0.00")
    )

    percentages = [b.shortfall_percent for b in batch_list]

    recent = [
        {
            "batch_number": b.batch_number,
            "input_kg": str(b.input_weight_kg),
            "shortfall_kg": str(b.shortfall_kg),
            "shortfall_percent": str(b.shortfall_percent),
            "occurred_at": b.occurred_at.isoformat(),
        }
        for b in batch_list[:10]
    ]

    return {
        "total_batches": len(batch_list),
        "total_input_kg": total_input,
        "total_shortfall_kg": total_shortfall,
        "weighted_avg_percent": weighted_avg,
        "min_percent": min(percentages) if percentages else Decimal("0.00"),
        "max_percent": max(percentages) if percentages else Decimal("0.00"),
        "recent_batches": recent,
    }


async def get_agents_report(db: AsyncSession) -> list[dict]:
    agents = await db.scalars(
        select(User)
        .join(UserTask, UserTask.user_id == User.id)
        .where(UserTask.task == "agent", User.is_active.is_(True))
    )
    result = []

    for agent in agents:
        sales = await db.scalars(select(Sale).where(Sale.agent_id == agent.id))
        sales_list = list(sales)
        total_sales = sum((s.net_amount for s in sales_list), Decimal("0.00"))
        total_collected = sum(
            (s.paid_cash + s.paid_card for s in sales_list), Decimal("0.00")
        )
        total_debt_created = sum((s.debt_amount for s in sales_list), Decimal("0.00"))

        stores_visited = len({s.store_id for s in sales_list})

        collection_rate = (
            (total_collected / total_sales * Decimal("100")).quantize(Decimal("0.01"))
            if total_sales > 0
            else Decimal("0.00")
        )

        # Day closings
        from app.modules.day_closings.models import DayClosing, DayClosingStatusEnum

        day_closings = await db.scalars(
            select(DayClosing).where(DayClosing.agent_id == agent.id)
        )
        dc_list = list(day_closings)
        dc_count = len([d for d in dc_list if d.status == DayClosingStatusEnum.FINALIZED])
        dc_pending = len([d for d in dc_list if d.status != DayClosingStatusEnum.FINALIZED])

        # Debt over 31 days
        cutoff = datetime.now(UTC) - timedelta(days=31)
        old_debts = await db.scalars(
            select(Debt).where(
                Debt.store_id.in_([s.store_id for s in sales_list]),
                Debt.due_date < cutoff,
                Debt.status.in_([DebtStatusEnum.OPEN, DebtStatusEnum.PARTIALLY_PAID]),
            )
        )
        debt_over_31 = sum((d.remaining_amount for d in old_debts), Decimal("0.00"))

        result.append(
            {
                "agent_id": agent.id,
                "agent_name": agent.full_name,
                "total_sales": total_sales,
                "total_collected": total_collected,
                "total_debt_created": total_debt_created,
                "stores_visited": stores_visited,
                "collection_rate_percent": collection_rate,
                "day_closings_count": dc_count,
                "day_closings_pending": dc_pending,
                "debt_over_31_days": debt_over_31,
            }
        )

    return result


async def get_owner_dashboard(db: AsyncSession) -> dict:
    today = date.today()
    start = datetime.combine(today, datetime.min.time(), tzinfo=UTC)
    end = start + timedelta(days=1)

    sales = await db.scalars(
        select(Sale).where(Sale.occurred_at >= start, Sale.occurred_at < end)
    )
    sales_list = list(sales)
    today_sales = sum((s.net_amount for s in sales_list), Decimal("0.00"))
    today_collected = sum(
        (s.paid_cash + s.paid_card for s in sales_list), Decimal("0.00")
    )

    # Total outstanding debt
    debts = await db.scalars(
        select(Debt).where(
            Debt.status.in_([DebtStatusEnum.OPEN, DebtStatusEnum.PARTIALLY_PAID])
        )
    )
    total_debt = sum((d.remaining_amount for d in debts), Decimal("0.00"))

    # Total stock value (finished goods, simplified)
    stock_value = Decimal("0.00")

    # Pending approvals (placeholder)
    pending_approvals = 0

    # Overdue day closings
    from app.modules.day_closings.models import DayClosing, DayClosingStatusEnum

    overdue = await db.scalars(
        select(DayClosing).where(
            DayClosing.closing_date == today,
            DayClosing.status.in_(
                [DayClosingStatusEnum.DRAFT, DayClosingStatusEnum.SUBMITTED]
            ),
        )
    )
    overdue_count = len(list(overdue))

    # Active agents/stores
    active_agents = await db.scalar(
        select(func.count(User.id))
        .join(UserTask, UserTask.user_id == User.id)
        .where(UserTask.task == "agent", User.is_active.is_(True))
    )
    active_stores = await db.scalar(
        select(func.count(Store.id)).where(Store.is_active.is_(True))
    )

    return {
        "today_sales": today_sales,
        "today_collected": today_collected,
        "total_outstanding_debt": total_debt,
        "total_stock_value": stock_value,
        "pending_approvals": pending_approvals,
        "overdue_day_closings": overdue_count,
        "active_agents": active_agents or 0,
        "active_stores": active_stores or 0,
    }


async def get_desktop_dashboard(db: AsyncSession) -> dict:
    # Last 7 days
    today = date.today()
    last_7_days = []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        start = datetime.combine(d, datetime.min.time(), tzinfo=UTC)
        end = start + timedelta(days=1)

        sales = await db.scalars(
            select(Sale).where(Sale.occurred_at >= start, Sale.occurred_at < end)
        )
        sales_list = list(sales)
        total = sum((s.net_amount for s in sales_list), Decimal("0.00"))
        collected = sum((s.paid_cash + s.paid_card for s in sales_list), Decimal("0.00"))

        last_7_days.append(
            {
                "date": d.isoformat(),
                "total_sales": str(total),
                "total_collected": str(collected),
            }
        )

    # Agent table (simplified)
    agent_table = await get_agents_report(db)

    return {
        "last_7_days": last_7_days,
        "agent_table": agent_table[:20],
        "stale_data": False,
        "last_updated": datetime.now(UTC),
    }