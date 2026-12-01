from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.core.security import hash_password
from app.modules.users.models import User, UserTask
from app.modules.users.schemas import UserCreate, UserUpdate


async def create_user(db: AsyncSession, payload: UserCreate) -> User:
    exists = await db.scalar(select(User).where(User.phone == payload.phone))
    if exists:
        raise ConflictError("Bu telefon allaqachon ro'yxatdan o'tgan")
    user = User(
        phone=payload.phone,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    await db.flush()
    for task in payload.tasks:
        db.add(UserTask(user_id=user.id, task=task))
    await db.flush()
    return user


async def update_user(db: AsyncSession, user_id: UUID, payload: UserUpdate) -> User:
    user = await db.get(User, user_id)
    if user is None:
        raise NotFoundError("Foydalanuvchi topilmadi")
    if payload.full_name is not None:
        user.full_name = payload.full_name
    if payload.is_active is not None:
        user.is_active = payload.is_active
    await db.flush()
    return user


async def list_users(db: AsyncSession) -> list[User]:
    result = await db.scalars(select(User).order_by(User.created_at.desc()))
    return list(result)