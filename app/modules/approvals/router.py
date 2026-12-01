from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import CurrentUser, require_permission
from app.modules.approvals import service
from app.modules.approvals.models import ApprovalStatusEnum, ApprovalTypeEnum
from app.modules.approvals.schemas import (
    ApprovalCreate,
    ApprovalOut,
    ApprovalResolve,
    OpenTasksOut,
)

router = APIRouter(tags=["approvals"])


@router.get(
    "/approvals",
    response_model=list[ApprovalOut],
    dependencies=[Depends(require_permission("approvals.view"))],
)
async def list_approvals(
    db: AsyncSession = Depends(get_db),
    status: ApprovalStatusEnum | None = Query(default=None),
    type_filter: ApprovalTypeEnum | None = Query(default=None, alias="type"),
) -> list[ApprovalOut]:
    items = await service.list_approvals(db, status=status, type_filter=type_filter)
    return [ApprovalOut.model_validate(a) for a in items]


@router.get(
    "/approvals/{approval_id}",
    response_model=ApprovalOut,
    dependencies=[Depends(require_permission("approvals.view"))],
)
async def get_approval(
    approval_id: UUID, db: AsyncSession = Depends(get_db)
) -> ApprovalOut:
    approval = await service.get_approval(db, approval_id)
    return ApprovalOut.model_validate(approval)


@router.post(
    "/approvals",
    response_model=ApprovalOut,
    status_code=201,
    dependencies=[Depends(require_permission("approvals.create"))],
)
async def create_approval(
    payload: ApprovalCreate,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> ApprovalOut:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    device_uuid = UUIDType(user["device_id"]) if user.get("device_id") else None
    approval = await service.create_approval(
        db, payload, user_id=user_uuid, device_id=device_uuid
    )
    return ApprovalOut.model_validate(approval)


@router.post(
    "/approvals/{approval_id}/approve",
    response_model=ApprovalOut,
    dependencies=[Depends(require_permission("approvals.resolve"))],
)
async def approve(
    approval_id: UUID,
    payload: ApprovalResolve,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> ApprovalOut:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    device_uuid = UUIDType(user["device_id"]) if user.get("device_id") else None
    approval = await service.approve(
        db, approval_id, payload, user_id=user_uuid, device_id=device_uuid
    )
    return ApprovalOut.model_validate(approval)


@router.post(
    "/approvals/{approval_id}/decline",
    response_model=ApprovalOut,
    dependencies=[Depends(require_permission("approvals.resolve"))],
)
async def decline(
    approval_id: UUID,
    payload: ApprovalResolve,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> ApprovalOut:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    device_uuid = UUIDType(user["device_id"]) if user.get("device_id") else None
    approval = await service.decline(
        db, approval_id, payload, user_id=user_uuid, device_id=device_uuid
    )
    return ApprovalOut.model_validate(approval)


@router.get(
    "/tasks/open",
    response_model=OpenTasksOut,
    dependencies=[Depends(require_permission("approvals.view"))],
)
async def get_open_tasks(db: AsyncSession = Depends(get_db)) -> OpenTasksOut:
    data = await service.get_open_tasks(db)
    return OpenTasksOut(**data)