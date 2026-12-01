from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.modules.telegram.models import (
    TelegramMessageTypeEnum,
    TelegramObjectionStatusEnum,
)


class TelegramLinkOut(BaseModel):
    id: UUID
    store_id: UUID
    chat_id: str
    username: str | None
    is_active: bool
    linked_at: datetime

    model_config = {"from_attributes": True}


class TelegramMessageOut(BaseModel):
    id: UUID
    store_id: UUID
    chat_id: str
    message_type: TelegramMessageTypeEnum
    text: str
    is_delivered: bool
    delivery_error: str | None
    sent_at: datetime
    delivered_at: datetime | None

    model_config = {"from_attributes": True}


class TelegramObjectionOut(BaseModel):
    id: UUID
    store_id: UUID
    sale_id: UUID | None
    status: TelegramObjectionStatusEnum
    text: str
    photo_url: str | None
    resolution_note: str | None
    resolved_by: UUID | None
    resolved_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class TelegramObjectionCreate(BaseModel):
    store_id: UUID
    sale_id: UUID | None = None
    text: str = Field(..., min_length=5, max_length=2000)
    photo_url: str | None = Field(default=None, max_length=500)


class TelegramObjectionResolve(BaseModel):
    status: TelegramObjectionStatusEnum
    resolution_note: str = Field(..., min_length=3, max_length=2000)


class TelegramTelegramShopSummary(BaseModel):
    store_id: UUID
    store_name: str
    total_debt: str
    open_debts_count: int
    last_sale_date: datetime | None
    last_payment_date: datetime | None


class TelegramWebhookUpdate(BaseModel):
    update_id: int | None = None
    message: dict | None = None
    callback_query: dict | None = None