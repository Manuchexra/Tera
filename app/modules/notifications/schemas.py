from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.modules.notifications.models import (
    NotificationCategoryEnum,
    NotificationStatusEnum,
    NotificationTypeEnum,
)


class NotificationCreate(BaseModel):
    user_id: UUID
    type: NotificationTypeEnum = NotificationTypeEnum.INFO
    category: NotificationCategoryEnum
    title: str = Field(..., max_length=300)
    body: str
    reference_type: str | None = None
    reference_id: UUID | None = None
    action_url: str | None = None
    extra_data: dict | None = None


class NotificationOut(BaseModel):
    id: UUID
    user_id: UUID
    type: NotificationTypeEnum
    category: NotificationCategoryEnum
    status: NotificationStatusEnum
    title: str
    body: str
    reference_type: str | None
    reference_id: UUID | None
    action_url: str | None
    is_push_sent: bool
    created_at: datetime
    read_at: datetime | None

    model_config = {"from_attributes": True}


class PushTokenIn(BaseModel):
    device_id: str = Field(..., max_length=255)
    push_token: str = Field(..., max_length=1024)
    platform: str | None = Field(default=None, max_length=50)


class NotificationCountOut(BaseModel):
    unread: int
    action_required: int
    reminders: int