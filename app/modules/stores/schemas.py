from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field

from app.modules.stores.models import StoreLanguageEnum


class StoreLocationIn(BaseModel):
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)


class StoreLocationOut(BaseModel):
    latitude: float | None
    longitude: float | None


class StoreCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    address: str | None = Field(default=None, max_length=500)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    contact_name: str | None = Field(default=None, max_length=200)
    phone: str | None = Field(default=None, max_length=30)
    language: StoreLanguageEnum = StoreLanguageEnum.UZ
    credit_limit: Decimal = Field(default=Decimal("2000000.00"), ge=0)
    debt_term_days: int = Field(default=14, ge=0)
    discount_percent: Decimal = Field(default=Decimal("0.00"), ge=0, le=100)
    assigned_agent_id: UUID | None = None


class StoreUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    address: str | None = Field(default=None, max_length=500)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    contact_name: str | None = Field(default=None, max_length=200)
    phone: str | None = Field(default=None, max_length=30)
    language: StoreLanguageEnum | None = None
    credit_limit: Decimal | None = Field(default=None, ge=0)
    debt_term_days: int | None = Field(default=None, ge=0)
    discount_percent: Decimal | None = Field(default=None, ge=0, le=100)
    assigned_agent_id: UUID | None = None
    is_active: bool | None = None


class StoreOut(BaseModel):
    id: UUID
    name: str
    address: str | None
    latitude: float | None
    longitude: float | None
    contact_name: str | None
    phone: str | None
    language: StoreLanguageEnum
    credit_limit: Decimal
    debt_term_days: int
    discount_percent: Decimal
    assigned_agent_id: UUID | None
    telegram_chat_id: str | None
    telegram_linked_at: datetime | None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}