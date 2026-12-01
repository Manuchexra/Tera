from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class DailyReportOut(BaseModel):
    date: date
    total_sales_amount: Decimal
    total_sales_count: int
    total_cash_collected: Decimal
    total_card_collected: Decimal
    new_debt: Decimal
    total_returns_value: Decimal
    total_expenses: Decimal
    net_profit: Decimal
    agents: list["AgentDailyOut"]


class AgentDailyOut(BaseModel):
    agent_id: UUID
    agent_name: str
    sales_amount: Decimal
    sales_count: int
    cash_collected: Decimal
    new_debt: Decimal


class SummaryOut(BaseModel):
    period: str
    start_date: date
    end_date: date
    total_sales: Decimal
    total_collected: Decimal
    total_debt_created: Decimal
    total_returns: Decimal
    total_expenses: Decimal
    net_profit: Decimal


class StoreReportOut(BaseModel):
    store_id: UUID
    store_name: str
    opening_debt: Decimal
    total_sales: Decimal
    total_payments: Decimal
    total_returns: Decimal
    closing_debt: Decimal
    visit_count: int
    last_visit_at: datetime | None
    return_rate_percent: Decimal


class ProductReportItemOut(BaseModel):
    product_id: UUID
    product_name: str
    total_sold_quantity: int
    total_sold_amount: Decimal
    total_returned_quantity: int
    total_production_cost: Decimal
    gross_profit: Decimal
    avg_markup_percent: Decimal


class ReturnReportOut(BaseModel):
    total_returns_count: int
    total_returns_value: Decimal
    by_status: dict[str, int]
    by_reason: dict[str, int]
    top_stores: list[dict]


class ShortfallReportOut(BaseModel):
    total_batches: int
    total_input_kg: Decimal
    total_shortfall_kg: Decimal
    weighted_avg_percent: Decimal
    min_percent: Decimal
    max_percent: Decimal
    recent_batches: list[dict]


class AgentReportOut(BaseModel):
    agent_id: UUID
    agent_name: str
    total_sales: Decimal
    total_collected: Decimal
    total_debt_created: Decimal
    stores_visited: int
    collection_rate_percent: Decimal
    day_closings_count: int
    day_closings_pending: int
    debt_over_31_days: Decimal


class OwnerDashboardOut(BaseModel):
    today_sales: Decimal
    today_collected: Decimal
    total_outstanding_debt: Decimal
    total_stock_value: Decimal
    pending_approvals: int
    overdue_day_closings: int
    active_agents: int
    active_stores: int


class DesktopDashboardOut(BaseModel):
    last_7_days: list[dict]
    agent_table: list[dict]
    stale_data: bool
    last_updated: datetime