from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.modules.approvals.models import ApprovalStatusEnum, ApprovalTypeEnum


class ApprovalCreate(BaseModel):
    type: ApprovalTypeEnum
    reference_type: str = Field(..., max_length=50)
    reference_id: UUID
    request_note: str | None = Field(default=None, max_length=2000)
    photo_url: str | None = Field(default=None, max_length=500)


class ApprovalResolve(BaseModel):
    resolution_note: str = Field(..., min_length=3, max_length=2000)


class ApprovalOut(BaseModel):
    id: UUID
    type: ApprovalTypeEnum
    status: ApprovalStatusEnum
    reference_type: str
    reference_id: UUID
    requested_by: UUID
    requested_at: datetime
    resolved_by: UUID | None
    resolved_at: datetime | None
    resolution_note: str | None
    request_note: str | None
    photo_url: str | None

    model_config = {"from_attributes": True}


class TaskItemOut(BaseModel):
    type: str  # "approval", "overdue_day_closing", "pending_loading", "debt_over_31"
    title: str
    reference_id: UUID
    created_at: datetime | None
    extra: dict | None


class OpenTasksOut(BaseModel):
    total: int
    items: list[TaskItemOut]