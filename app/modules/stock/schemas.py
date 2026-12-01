from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field

from app.modules.stock.models import (
    ItemTypeEnum,
    LocationTypeEnum,
    MovementDirectionEnum,
)


class StockBalanceOut(BaseModel):
    location_type: LocationTypeEnum
    location_id: UUID | None
    item_type: ItemTypeEnum
    item_id: UUID
    quantity: Decimal
    updated_at: datetime

    model_config = {"from_attributes": True}


class StockMovementOut(BaseModel):
    id: UUID
    direction: MovementDirectionEnum
    location_type: LocationTypeEnum
    location_id: UUID | None
    item_type: ItemTypeEnum
    item_id: UUID
    quantity: Decimal
    reference_type: str
    reference_id: UUID
    note: str | None
    occurred_at: datetime
    created_at: datetime

    model_config = {"from_attributes": True}


class StockCountItemIn(BaseModel):
    item_type: ItemTypeEnum
    item_id: UUID
    counted_quantity: Decimal = Field(..., ge=0)
    reason: str | None = Field(default=None, max_length=1000)


class StockCountCreate(BaseModel):
    location_type: LocationTypeEnum
    location_id: UUID | None = None
    note: str | None = Field(default=None, max_length=1000)
    items: list[StockCountItemIn]


class StockCountItemOut(BaseModel):
    item_type: ItemTypeEnum
    item_id: UUID
    system_quantity: Decimal
    counted_quantity: Decimal
    difference: Decimal
    reason: str | None

    model_config = {"from_attributes": True}


class StockCountOut(BaseModel):
    id: UUID
    location_type: LocationTypeEnum
    location_id: UUID | None
    status: str
    note: str | None
    started_at: datetime
    completed_at: datetime | None
    items: list[StockCountItemOut]

    model_config = {"from_attributes": True}