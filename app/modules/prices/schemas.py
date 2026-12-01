from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class PriceChangeRequest(BaseModel):
    product_id: UUID
    new_price: Decimal = Field(..., ge=0)
    reason: str = Field(..., min_length=3, max_length=1000)
    event_id: UUID | None = None  # ixtiyoriy, offline uchun


class PriceOut(BaseModel):
    product_id: UUID
    product_name: str
    current_price: Decimal
    raw_material_id: UUID
    weight_grams: int


class PriceHistoryOut(BaseModel):
    id: UUID
    product_id: UUID
    old_price: Decimal | None
    new_price: Decimal
    changed_by: UUID
    reason: str
    changed_at: datetime

    model_config = {"from_attributes": True}