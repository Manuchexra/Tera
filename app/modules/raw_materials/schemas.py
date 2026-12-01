from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.modules.raw_materials.models import UnitEnum


class RawMaterialCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    unit: UnitEnum = UnitEnum.KG
    shelf_life_days: int = Field(default=0, ge=0)
    description: str | None = Field(default=None, max_length=1000)


class RawMaterialUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    unit: UnitEnum | None = None
    shelf_life_days: int | None = Field(default=None, ge=0)
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool | None = None


class RawMaterialOut(BaseModel):
    id: UUID
    name: str
    unit: UnitEnum
    shelf_life_days: int
    description: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}