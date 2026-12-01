from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.modules.agent_profiles.models import AgentProfile
from app.modules.agent_profiles.schemas import AgentProfileCreate, AgentProfileUpdate
from app.modules.users.models import User, UserTask


async def _validate_agent_user(db: AsyncSession, user_id: UUID) -> None:
    user = await db.get(User, user_id)
    if user is None or not user.is_active:
        raise NotFoundError("Foydalanuvchi topilmadi yoki faol emas")
    is_agent = await db.scalar(
        select(UserTask).where(UserTask.user_id == user_id, UserTask.task == "agent")
    )
    if is_agent is None:
        raise ConflictError("Bu foydalanuvchi agent vazifasiga ega emas")


async def list_profiles(db: AsyncSession) -> list[AgentProfile]:
    result = await db.scalars(select(AgentProfile).order_by(AgentProfile.created_at))
    return list(result)


async def get_profile(db: AsyncSession, profile_id: UUID) -> AgentProfile:
    profile = await db.get(AgentProfile, profile_id)
    if profile is None:
        raise NotFoundError("Agent profili topilmadi")
    return profile


async def get_profile_by_user(db: AsyncSession, user_id: UUID) -> AgentProfile:
    profile = await db.scalar(select(AgentProfile).where(AgentProfile.user_id == user_id))
    if profile is None:
        raise NotFoundError("Bu foydalanuvchida agent profili yo'q")
    return profile


async def create_profile(db: AsyncSession, payload: AgentProfileCreate) -> AgentProfile:
    await _validate_agent_user(db, payload.user_id)
    exists = await db.scalar(
        select(AgentProfile).where(AgentProfile.user_id == payload.user_id)
    )
    if exists is not None:
        raise ConflictError("Bu foydalanuvchida agent profili allaqachon mavjud")
    profile = AgentProfile(**payload.model_dump())
    db.add(profile)
    await db.flush()
    await db.refresh(profile)
    return profile


async def update_profile(
    db: AsyncSession, profile_id: UUID, payload: AgentProfileUpdate
) -> AgentProfile:
    profile = await get_profile(db, profile_id)
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(profile, key, value)
    await db.flush()
    await db.refresh(profile)
    return profile


async def delete_profile(db: AsyncSession, profile_id: UUID) -> None:
    profile = await get_profile(db, profile_id)
    await db.delete(profile)
    await db.flush()