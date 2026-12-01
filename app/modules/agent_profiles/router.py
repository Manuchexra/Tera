from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import require_permission
from app.modules.agent_profiles import service
from app.modules.agent_profiles.schemas import (
    AgentProfileCreate,
    AgentProfileOut,
    AgentProfileUpdate,
)

router = APIRouter(prefix="/agent-profiles", tags=["agent-profiles"])


@router.get(
    "",
    response_model=list[AgentProfileOut],
    dependencies=[Depends(require_permission("reference.view"))],
)
async def list_profiles(db: AsyncSession = Depends(get_db)) -> list[AgentProfileOut]:
    items = await service.list_profiles(db)
    return [AgentProfileOut.model_validate(p) for p in items]


@router.post(
    "",
    response_model=AgentProfileOut,
    status_code=201,
    dependencies=[Depends(require_permission("reference.create"))],
)
async def create_profile(
    payload: AgentProfileCreate, db: AsyncSession = Depends(get_db)
) -> AgentProfileOut:
    profile = await service.create_profile(db, payload)
    return AgentProfileOut.model_validate(profile)


@router.get(
    "/{profile_id}",
    response_model=AgentProfileOut,
    dependencies=[Depends(require_permission("reference.view"))],
)
async def get_profile(profile_id: UUID, db: AsyncSession = Depends(get_db)) -> AgentProfileOut:
    profile = await service.get_profile(db, profile_id)
    return AgentProfileOut.model_validate(profile)


@router.get(
    "/by-user/{user_id}",
    response_model=AgentProfileOut,
    dependencies=[Depends(require_permission("reference.view"))],
)
async def get_profile_by_user(
    user_id: UUID, db: AsyncSession = Depends(get_db)
) -> AgentProfileOut:
    profile = await service.get_profile_by_user(db, user_id)
    return AgentProfileOut.model_validate(profile)


@router.patch(
    "/{profile_id}",
    response_model=AgentProfileOut,
    dependencies=[Depends(require_permission("reference.update"))],
)
async def update_profile(
    profile_id: UUID, payload: AgentProfileUpdate, db: AsyncSession = Depends(get_db)
) -> AgentProfileOut:
    profile = await service.update_profile(db, profile_id, payload)
    return AgentProfileOut.model_validate(profile)


@router.delete(
    "/{profile_id}",
    status_code=204,
    dependencies=[Depends(require_permission("reference.archive"))],
)
async def delete_profile(profile_id: UUID, db: AsyncSession = Depends(get_db)) -> None:
    await service.delete_profile(db, profile_id)