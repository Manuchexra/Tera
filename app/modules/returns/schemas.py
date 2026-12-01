from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field

from app.modules.returns.models import (
    ReturnConditionEnum,
    ReturnReasonEnum,
    ReturnStatusEnum,
)


class ReturnItemIn(BaseModel):
    product_id: UUID
    quantity: int = Field(..., gt=0)
    reason: ReturnReasonEnum = ReturnReasonEnum.NOT_SOLD
    condition: ReturnConditionEnum = ReturnConditionEnum.SELLABLE


class ReturnCreate(BaseModel):
    store_id: UUID
    sale_id: UUID | None = None
    items: list[ReturnItemIn] = Field(..., min_length=1)
    note: str | None = Field(default=None, max_length=2000)
    photo_url: str | None = Field(default=None, max_length=500)
    event_id: UUID | None = None
    declared_at: datetime | None = None


class ReturnAcceptRequest(BaseModel):
    counted_items: list[dict] = Field(default_factory=list)
    note: str | None = Field(default=None, max_length=2000)
    photo_url: str | None = Field(default=None, max_length=500)
    event_id: UUID | None = None


class ReturnItemOut(BaseModel):
    product_id: UUID
    quantity: int
    unit_price: Decimal
    total_value: Decimal
    reason: ReturnReasonEnum
    condition: ReturnConditionEnum
    counted_quantity: int | None

    model_config = {"from_attributes": True}


class ReturnOut(BaseModel):
    id: UUID
    store_id: UUID
    sale_id: UUID | None
    agent_id: UUID
    status: ReturnStatusEnum
    total_quantity: int
    total_value: Decimal
    debt_reduced: Decimal
    is_linked: bool
    declared_at: datetime
    accepted_at: datetime | None
    accepted_by: UUID | None
    note: str | None
    photo_url: str | None
    created_at: datetime
    items: list[ReturnItemOut]


class LinkSaleRequest(BaseModel):
    sale_id: UUID
    event_id: UUID | None = None