from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import require_permission
from app.modules.users import service
from app.modules.users.schemas import UserCreate, UserOut, UserUpdate

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=list[UserOut], dependencies=[Depends(require_permission("users.view"))])
async def list_users(db: AsyncSession = Depends(get_db)) -> list[UserOut]:
    users = await service.list_users(db)
    return [UserOut(id=u.id, phone=u.phone, full_name=u.full_name, is_active=u.is_active, tasks=[]) for u in users]


@router.post("", response_model=UserOut, dependencies=[Depends(require_permission("users.create"))])
async def create_user(payload: UserCreate, db: AsyncSession = Depends(get_db)) -> UserOut:
    user = await service.create_user(db, payload)
    return UserOut(
        id=user.id, phone=user.phone, full_name=user.full_name,
        is_active=user.is_active, tasks=payload.tasks,
    )


@router.patch("/{user_id}", response_model=UserOut, dependencies=[Depends(require_permission("users.update"))])
async def update_user(user_id: UUID, payload: UserUpdate, db: AsyncSession = Depends(get_db)) -> UserOut:
    user = await service.update_user(db, user_id, payload)
    return UserOut(id=user.id, phone=user.phone, full_name=user.full_name, is_active=user.is_active, tasks=[])