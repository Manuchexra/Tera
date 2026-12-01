from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel


class RouteStopOut(BaseModel):
    store_id: UUID
    store_name: str
    address: str | None
    latitude: float | None
    longitude: float | None
    visited: bool
    last_visit_at: datetime | None
    debt_amount: Decimal


class CustodyItemOut(BaseModel):
    product_id: UUID
    product_name: str
    quantity: int
    unit_price: Decimal
    total_value: Decimal


class AgentDayOut(BaseModel):
    agent_id: UUID
    date: str
    total_loadings_count: int
    total_items_loaded: int
    total_items_sold: int
    total_items_in_custody: int
    total_cash_collected: Decimal
    total_debt_created: Decimal
    route_stops: list[RouteStopOut]


class AgentPerformanceOut(BaseModel):
    agent_id: UUID
    month: str
    total_sales_amount: Decimal
    total_collected_amount: Decimal
    stores_visited: int
    collection_rate_percent: Decimal
    debt_over_31_days: Decimal
    bonus_status: str