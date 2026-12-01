from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.modules.sync.models import SyncEventStatusEnum


class SyncEventItem(BaseModel):
    event_id: UUID
    event_type: str
    payload: dict[str, Any]
    device_time: datetime | None = None


class SyncPushRequest(BaseModel):
    device_id: str | None = None
    events: list[SyncEventItem] = Field(..., min_length=1)


class SyncPushResult(BaseModel):
    event_id: UUID
    status: str  # "applied", "conflict", "duplicate", "error"
    error_code: str | None = None
    error_message: str | None = None


class SyncPushResponse(BaseModel):
    total: int
    applied: int
    conflicts: int
    duplicates: int
    results: list[SyncPushResult]


class SyncEventOut(BaseModel):
    id: UUID
    event_id: UUID
    device_id: str | None
    user_id: UUID | None
    event_type: str
    status: SyncEventStatusEnum
    error_message: str | None
    applied_event_id: UUID | None
    device_time: datetime | None
    recorded_at: datetime
    retry_count: int

    model_config = {"from_attributes": True}


class SyncConflictOut(BaseModel):
    id: UUID
    sync_event_id: UUID
    error_code: str
    error_message: str
    resolution: str | None
    resolution_note: str | None
    resolved_by: UUID | None
    resolved_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class SyncStatusOut(BaseModel):
    pending_count: int
    conflict_count: int
    last_event_at: datetime | None


class SyncPullResponse(BaseModel):
    events: list[dict]
    next_since: str


class RequestExceptionRequest(BaseModel):
    note: str = Field(..., min_length=3, max_length=2000)


class RetryRequest(BaseModel):
    note: str | None = Field(default=None, max_length=2000)