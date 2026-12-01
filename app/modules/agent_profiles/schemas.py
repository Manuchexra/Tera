from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class AgentProfileCreate(BaseModel):
    user_id: UUID
    discount_limit_percent: Decimal = Field(default=Decimal("0.00"), ge=0, le=100)
    bonus_percent: Decimal = Field(default=Decimal("0.00"), ge=0, le=100)
    default_route: str | None = Field(default=None, max_length=500)


class AgentProfileUpdate(BaseModel):
    discount_limit_percent: Decimal | None = Field(default=None, ge=0, le=100)
    bonus_percent: Decimal | None = Field(default=None, ge=0, le=100)
    default_route: str | None = Field(default=None, max_length=500)


class AgentProfileOut(BaseModel):
    id: UUID
    user_id: UUID
    discount_limit_percent: Decimal
    bonus_percent: Decimal
    default_route: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}