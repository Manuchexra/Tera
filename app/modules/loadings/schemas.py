from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field

from app.modules.loadings.models import (
    LoadingConfirmationTypeEnum,
    LoadingStatusEnum,
)


class LoadingItemIn(BaseModel):
    product_id: UUID
    quantity: int = Field(..., gt=0)


class LoadingCreate(BaseModel):
    agent_id: UUID
    items: list[LoadingItemIn] = Field(..., min_length=1)
    note: str | None = Field(default=None, max_length=2000)
    event_id: UUID | None = None
    gps_lat: float | None = Field(default=None, ge=-90, le=90)
    gps_lng: float | None = Field(default=None, ge=-180, le=180)


class LoadingAcceptRequest(BaseModel):
    confirmation_type: LoadingConfirmationTypeEnum = LoadingConfirmationTypeEnum.AGENT
    photo_url: str | None = Field(default=None, max_length=500)
    note: str | None = Field(default=None, max_length=2000)
    event_id: UUID | None = None
    gps_lat: float | None = Field(default=None, ge=-90, le=90)
    gps_lng: float | None = Field(default=None, ge=-180, le=180)


class LoadingItemOut(BaseModel):
    product_id: UUID
    quantity: int
    unit_price: Decimal
    total_price: Decimal

    model_config = {"from_attributes": True}


class LoadingOut(BaseModel):
    id: UUID
    agent_id: UUID
    status: LoadingStatusEnum
    confirmation_type: LoadingConfirmationTypeEnum | None
    total_items: int
    total_amount: Decimal
    note: str | None
    photo_url: str | None
    created_by: UUID
    accepted_by: UUID | None
    created_at: datetime
    accepted_at: datetime | None
    items: list[LoadingItemOut]

    model_config = {"from_attributes": True}