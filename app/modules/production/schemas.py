from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class BatchItemIn(BaseModel):
    product_id: UUID
    quantity: int = Field(..., gt=0)


class ProductionBatchCreate(BaseModel):
    raw_material_id: UUID
    input_weight_kg: Decimal = Field(..., gt=0)
    waste_weight_kg: Decimal = Field(default=Decimal("0.000"), ge=0)
    items: list[BatchItemIn] = Field(..., min_length=1)
    workers: str | None = Field(default=None, max_length=500)
    work_duration_minutes: int | None = Field(default=None, ge=0)
    total_labor_cost: Decimal = Field(default=Decimal("0.00"), ge=0)
    event_id: UUID | None = None
    occurred_at: datetime | None = None


class BatchItemOut(BaseModel):
    product_id: UUID
    quantity: int
    weight_per_unit_grams: int
    total_weight_grams: int
    raw_material_cost: Decimal
    packaging_cost: Decimal
    labor_cost: Decimal
    total_cost: Decimal
    expiry_date: date | None

    model_config = {"from_attributes": True}


class BatchMaterialUsageOut(BaseModel):
    packaging_material_id: UUID
    quantity: int
    unit_price: Decimal
    total_cost: Decimal

    model_config = {"from_attributes": True}


class ProductionBatchOut(BaseModel):
    id: UUID
    batch_number: str
    raw_material_id: UUID
    input_weight_kg: Decimal
    waste_weight_kg: Decimal
    total_output_weight_kg: Decimal
    shortfall_kg: Decimal
    shortfall_percent: Decimal
    workers: str | None
    work_duration_minutes: int | None
    total_labor_cost: Decimal
    labor_cost_per_unit: Decimal
    status: str
    occurred_at: datetime
    created_at: datetime
    items: list[BatchItemOut]
    materials: list[BatchMaterialUsageOut]