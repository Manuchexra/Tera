from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field

from app.modules.day_closings.models import DayClosingStatusEnum


class DayClosingItemIn(BaseModel):
    product_id: UUID
    counted_quantity: int = Field(..., ge=0)


class DayClosingItemOut(BaseModel):
    product_id: UUID
    opening_quantity: int
    loaded_quantity: int
    returned_quantity: int
    sold_quantity: int
    closing_quantity: int
    counted_quantity: int | None
    difference: int

    model_config = {"from_attributes": True}


class DayClosingPreviewOut(BaseModel):
    agent_id: UUID
    closing_date: date
    items: list[DayClosingItemOut]
    expected_cash: Decimal
    expected_cash_from_sales: Decimal
    expected_cash_from_payments: Decimal
    expected_cash_from_returns: Decimal
    road_expense: Decimal
    net_expected_cash: Decimal


class DayClosingSubmit(BaseModel):
    closing_date: date
    items: list[DayClosingItemIn]
    counted_cash: Decimal = Field(..., ge=0)
    road_expense: Decimal = Field(default=Decimal("0.00"), ge=0)
    cash_note: str | None = Field(default=None, max_length=2000)
    general_note: str | None = Field(default=None, max_length=2000)


class DayClosingReceive(BaseModel):
    counted_cash: Decimal = Field(..., ge=0)
    note: str | None = Field(default=None, max_length=2000)


class DayClosingFinalize(BaseModel):
    note: str | None = Field(default=None, max_length=2000)


class DayClosingOut(BaseModel):
    id: UUID
    agent_id: UUID
    closing_date: date
    status: DayClosingStatusEnum
    expected_cash: Decimal
    counted_cash: Decimal | None
    cash_difference: Decimal | None
    road_expense: Decimal
    cash_note: str | None
    general_note: str | None
    submitted_at: datetime | None
    received_at: datetime | None
    received_by: UUID | None
    finalized_at: datetime | None
    finalized_by: UUID | None
    created_at: datetime
    items: list[DayClosingItemOut]