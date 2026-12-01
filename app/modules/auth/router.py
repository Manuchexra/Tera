from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import CurrentUser, ROLE_PERMISSIONS
from app.modules.auth import service
from app.modules.auth.schemas import (
    ChangePasswordRequest,
    LoginRequest,
    MeResponse,
    RefreshRequest,
    SwitchTaskRequest,
    TokenPair,
)
from app.modules.users.models import User, UserTask

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenPair)
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)) -> TokenPair:
    user = await service.authenticate(db, payload.phone, payload.password)
    device_id = str(user.id) if payload.remember_device else None  # soddalashtirilgan
    access, refresh = await service.issue_tokens(db, user, device_id)
    return TokenPair(access_token=access, refresh_token=refresh)


@router.post("/refresh", response_model=TokenPair)
async def refresh(payload: RefreshRequest) -> TokenPair:
    access, refresh = service.rotate_refresh(payload.refresh_token)
    return TokenPair(access_token=access, refresh_token=refresh)


@router.get("/me", response_model=MeResponse)
async def me(user: CurrentUser, db: AsyncSession = Depends(get_db)) -> MeResponse:
    db_user = await db.get(User, user["user_id"])
    tasks = await service.load_user_tasks(db, db_user.id)
    perms: set[str] = set()
    for role in tasks:
        perms |= ROLE_PERMISSIONS.get(role, set())
    return MeResponse(
        user_id=db_user.id,
        phone=db_user.phone,
        full_name=db_user.full_name,
        roles=tasks,
        tasks=tasks,
        active_task=tasks[0] if tasks else None,
        permissions=sorted(perms),
    )


@router.post("/switch-task")
async def switch_task(payload: SwitchTaskRequest, user: CurrentUser) -> dict:
    if payload.task not in service.VALID_TASKS:
        from app.core.exceptions import AppError
        raise AppError("Noto'g'ri vazifa", code="invalid_task")
    return {"active_task": payload.task}


@router.post("/change-password")
async def change_password(
    payload: ChangePasswordRequest,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> dict:
    db_user = await db.get(User, user["user_id"])
    await service.change_password(db, db_user, payload.old_password, payload.new_password)
    return {"status": "ok"}