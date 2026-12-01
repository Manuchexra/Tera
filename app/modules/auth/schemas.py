from uuid import UUID

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    phone: str = Field(..., examples=["+998901234567"])
    password: str = Field(..., min_length=6)
    remember_device: bool = False
    device_name: str | None = None


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: str


class SwitchTaskRequest(BaseModel):
    task: str = Field(..., examples=["agent", "warehouse", "packer", "accountant"])


class MeResponse(BaseModel):
    user_id: UUID
    phone: str
    full_name: str
    roles: list[str]
    tasks: list[str]
    active_task: str | None
    permissions: list[str]


class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str = Field(..., min_length=8)