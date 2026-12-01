from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field

from app.modules.packaging_materials.models import PackagingTypeEnum


class PackagingMaterialCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    type: PackagingTypeEnum = PackagingTypeEnum.PAKET
    unit_price: Decimal = Field(default=Decimal("0"), ge=0)
    min_stock: int = Field(default=0, ge=0)
    description: str | None = Field(default=None, max_length=1000)


class PackagingMaterialUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    type: PackagingTypeEnum | None = None
    unit_price: Decimal | None = Field(default=None, ge=0)
    min_stock: int | None = Field(default=None, ge=0)
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool | None = None


class PackagingMaterialOut(BaseModel):
    id: UUID
    name: str
    type: PackagingTypeEnum
    unit_price: Decimal
    min_stock: int
    description: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}