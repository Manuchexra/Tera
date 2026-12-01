from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class ProductMaterialIn(BaseModel):
    packaging_material_id: UUID
    quantity: int = Field(default=1, ge=1)


class ProductMaterialOut(BaseModel):
    packaging_material_id: UUID
    quantity: int

    model_config = {"from_attributes": True}


class ProductCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    raw_material_id: UUID
    weight_grams: int = Field(..., gt=0)
    sale_price: Decimal = Field(default=Decimal("0"), ge=0)
    barcode: str | None = Field(default=None, max_length=100)
    description: str | None = Field(default=None, max_length=1000)
    materials: list[ProductMaterialIn] = Field(default_factory=list)


class ProductUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    sale_price: Decimal | None = Field(default=None, ge=0)
    barcode: str | None = Field(default=None, max_length=100)
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool | None = None


class ProductOut(BaseModel):
    id: UUID
    name: str
    raw_material_id: UUID
    weight_grams: int
    sale_price: Decimal
    barcode: str | None
    description: str | None
    is_active: bool
    materials: list[ProductMaterialOut]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}