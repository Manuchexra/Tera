from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import CurrentUser, require_permission
from app.modules.returns import service
from app.modules.returns.models import ReturnStatusEnum
from app.modules.returns.schemas import (
    LinkSaleRequest,
    ReturnAcceptRequest,
    ReturnCreate,
    ReturnItemOut,
    ReturnOut,
)

router = APIRouter(prefix="/returns", tags=["returns"])


def _to_out(ret, items) -> ReturnOut:
    return ReturnOut(
        id=ret.id,
        store_id=ret.store_id,
        sale_id=ret.sale_id,
        agent_id=ret.agent_id,
        status=ret.status,
        total_quantity=ret.total_quantity,
        total_value=ret.total_value,
        debt_reduced=ret.debt_reduced,
        is_linked=ret.is_linked,
        declared_at=ret.declared_at,
        accepted_at=ret.accepted_at,
        accepted_by=ret.accepted_by,
        note=ret.note,
        photo_url=ret.photo_url,
        created_at=ret.created_at,
        items=[ReturnItemOut.model_validate(i) for i in items],
    )


@router.get(
    "",
    response_model=list[ReturnOut],
    dependencies=[Depends(require_permission("returns.view"))],
)
async def list_returns(
    db: AsyncSession = Depends(get_db),
    store_id: UUID | None = Query(default=None),
    status: ReturnStatusEnum | None = Query(default=None),
) -> list[ReturnOut]:
    items = await service.list_returns(db, store_id=store_id, status=status)
    out = []
    for r in items:
        r_items = await service.get_return_items(db, r.id)
        out.append(_to_out(r, r_items))
    return out


@router.post(
    "",
    response_model=ReturnOut,
    status_code=201,
    dependencies=[Depends(require_permission("returns.declare"))],
)
async def declare_return(
    payload: ReturnCreate,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> ReturnOut:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    device_uuid = UUIDType(user["device_id"]) if user.get("device_id") else None
    ret = await service.declare_return(
        db, payload, user_id=user_uuid, device_id=device_uuid
    )
    items = await service.get_return_items(db, ret.id)
    return _to_out(ret, items)


@router.get(
    "/{return_id}",
    response_model=ReturnOut,
    dependencies=[Depends(require_permission("returns.view"))],
)
async def get_return(return_id: UUID, db: AsyncSession = Depends(get_db)) -> ReturnOut:
    ret = await service.get_return(db, return_id)
    items = await service.get_return_items(db, return_id)
    return _to_out(ret, items)


@router.post(
    "/{return_id}/accept",
    response_model=ReturnOut,
    dependencies=[Depends(require_permission("returns.inspect"))],
)
async def accept_return(
    return_id: UUID,
    payload: ReturnAcceptRequest,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> ReturnOut:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    device_uuid = UUIDType(user["device_id"]) if user.get("device_id") else None
    ret = await service.accept_return(
        db, return_id, payload, user_id=user_uuid, device_id=device_uuid
    )
    items = await service.get_return_items(db, return_id)
    return _to_out(ret, items)


@router.post(
    "/{return_id}/link-sale",
    response_model=ReturnOut,
    dependencies=[Depends(require_permission("returns.link"))],
)
async def link_sale(
    return_id: UUID,
    payload: LinkSaleRequest,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> ReturnOut:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    device_uuid = UUIDType(user["device_id"]) if user.get("device_id") else None
    ret = await service.link_sale(
        db, return_id, payload, user_id=user_uuid, device_id=device_uuid
    )
    items = await service.get_return_items(db, return_id)
    return _to_out(ret, items)


@router.get(
    "/stores/{store_id}/rate",
    dependencies=[Depends(require_permission("returns.view"))],
)
async def get_return_rate(store_id: UUID, db: AsyncSession = Depends(get_db)) -> dict:
    return await service.get_return_rate(db, store_id)