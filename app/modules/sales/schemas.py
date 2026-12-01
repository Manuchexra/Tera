from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.modules.sales.models import DebtStatusEnum, SalePaymentTypeEnum


class SaleItemIn(BaseModel):
    product_id: UUID
    quantity: int = Field(..., gt=0)


class SaleCreate(BaseModel):
    store_id: UUID
    items: list[SaleItemIn] = Field(..., min_length=1)
    discount_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    paid_cash: Decimal = Field(default=Decimal("0.00"), ge=0)
    paid_card: Decimal = Field(default=Decimal("0.00"), ge=0)
    note: str | None = Field(default=None, max_length=2000)
    event_id: UUID | None = None
    occurred_at: datetime | None = None
    gps_lat: float | None = Field(default=None, ge=-90, le=90)
    gps_lng: float | None = Field(default=None, ge=-180, le=180)

    @model_validator(mode="after")
    def _validate_payment(self) -> "SaleCreate":
        total_paid = self.paid_cash + self.paid_card
        if total_paid < 0:
            raise ValueError("To'lov summasi manfiy bo'lmasin")
        return self


class SaleItemOut(BaseModel):
    product_id: UUID
    quantity: int
    unit_price: Decimal
    discount_amount: Decimal
    total_price: Decimal

    model_config = {"from_attributes": True}


class SaleOut(BaseModel):
    id: UUID
    store_id: UUID
    agent_id: UUID
    total_amount: Decimal
    discount_amount: Decimal
    net_amount: Decimal
    paid_cash: Decimal
    paid_card: Decimal
    debt_amount: Decimal
    payment_type: SalePaymentTypeEnum
    note: str | None
    occurred_at: datetime
    created_at: datetime
    items: list[SaleItemOut]


class DebtOut(BaseModel):
    id: UUID
    store_id: UUID
    sale_id: UUID
    original_amount: Decimal
    paid_amount: Decimal
    remaining_amount: Decimal
    status: DebtStatusEnum
    due_date: datetime
    is_disputed: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class PaymentCreate(BaseModel):
    store_id: UUID
    amount: Decimal = Field(..., gt=0)
    payment_type: str = Field(..., pattern=r"^(cash|card)$")
    note: str | None = Field(default=None, max_length=2000)
    event_id: UUID | None = None


class PaymentOut(BaseModel):
    id: UUID
    store_id: UUID
    amount: Decimal
    payment_type: str
    accepted_by: UUID
    occurred_at: datetime
    note: str | None
    created_at: datetime

    model_config = {"from_attributes": True}