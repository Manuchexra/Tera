from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import UnauthorizedError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.modules.users.models import User, UserTask

VALID_TASKS = {"owner", "accountant", "agent", "warehouse", "packer"}


async def authenticate(db: AsyncSession, phone: str, password: str) -> User:
    user = await db.scalar(select(User).where(User.phone == phone))
    if user is None or not user.is_active:
        raise UnauthorizedError("Telefon yoki parol xato")
    if not verify_password(password, user.password_hash):
        raise UnauthorizedError("Telefon yoki parol xato")
    return user


async def load_user_tasks(db: AsyncSession, user_id: UUID) -> list[str]:
    rows = await db.scalars(select(UserTask.task).where(UserTask.user_id == user_id))
    return list(rows)


async def issue_tokens(db: AsyncSession, user: User, device_id: str | None) -> tuple[str, str]:
    tasks = await load_user_tasks(db, user.id)
    access = create_access_token(str(user.id), device_id=device_id, roles=tasks)
    refresh = create_refresh_token(str(user.id), device_id=device_id, roles=tasks)
    return access, refresh


def rotate_refresh(refresh_token: str) -> tuple[str, str]:
    payload = decode_token(refresh_token, expected_type="refresh")
    user_id = payload["sub"]
    device_id = payload.get("device_id")
    roles = payload.get("roles", [])
    new_access = create_access_token(user_id, device_id=device_id, roles=roles)
    new_refresh = create_refresh_token(user_id, device_id=device_id, roles=roles)
    return new_access, new_refresh


async def change_password(db: AsyncSession, user: User, old: str, new: str) -> None:
    if not verify_password(old, user.password_hash):
        raise UnauthorizedError("Eski parol xato")
    user.password_hash = hash_password(new)
    await db.flush()