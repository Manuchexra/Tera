from uuid import UUID

from pydantic import BaseModel, Field


class UserCreate(BaseModel):
    phone: str
    full_name: str = Field(..., min_length=2)
    password: str = Field(..., min_length=8)
    tasks: list[str] = Field(default_factory=list)


class UserUpdate(BaseModel):
    full_name: str | None = None
    is_active: bool | None = None


class UserOut(BaseModel):
    id: UUID
    phone: str
    full_name: str
    is_active: bool
    tasks: list[str]

    model_config = {"from_attributes": True}