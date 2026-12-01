from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import CurrentUser, require_permission
from app.modules.telegram import service
from app.modules.telegram.models import TelegramObjectionStatusEnum
from app.modules.telegram.schemas import (
    TelegramLinkOut,
    TelegramObjectionCreate,
    TelegramObjectionOut,
    TelegramObjectionResolve,
    TelegramTelegramShopSummary,
)

router = APIRouter(prefix="/telegram", tags=["telegram"])


@router.post(
    "/webhook",
    include_in_schema=False,
)
async def webhook(request: Request, db: AsyncSession = Depends(get_db)) -> dict:
    update = await request.json()
    await service.handle_webhook_update(db, update)
    return {"ok": True}


@router.post(
    "/stores/{store_id}/link",
    response_model=TelegramLinkOut,
    dependencies=[Depends(require_permission("telegram.manage"))],
)
async def link_store(
    store_id: UUID,
    chat_id: str = Query(..., min_length=1),
    username: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> TelegramLinkOut:
    link = await service.link_store(db, store_id, chat_id, username)
    return TelegramLinkOut.model_validate(link)


@router.get(
    "/stores/{store_id}/summary",
    response_model=TelegramTelegramShopSummary,
    dependencies=[Depends(require_permission("telegram.view"))],
)
async def get_store_summary(
    store_id: UUID, db: AsyncSession = Depends(get_db)
) -> TelegramTelegramShopSummary:
    data = await service.get_store_debt_summary(db, store_id)
    return TelegramTelegramShopSummary(**data, last_sale_date=None, last_payment_date=None)


@router.get(
    "/objections",
    response_model=list[TelegramObjectionOut],
    dependencies=[Depends(require_permission("telegram.view"))],
)
async def list_objections(
    db: AsyncSession = Depends(get_db),
    store_id: UUID | None = Query(default=None),
    status: TelegramObjectionStatusEnum | None = Query(default=None),
) -> list[TelegramObjectionOut]:
    items = await service.list_objections(db, store_id=store_id, status=status)
    return [TelegramObjectionOut.model_validate(o) for o in items]


@router.post(
    "/objections",
    response_model=TelegramObjectionOut,
    status_code=201,
    dependencies=[Depends(require_permission("telegram.objection.create"))],
)
async def create_objection(
    payload: TelegramObjectionCreate, db: AsyncSession = Depends(get_db)
) -> TelegramObjectionOut:
    obj = await service.create_objection(db, payload)
    return TelegramObjectionOut.model_validate(obj)


@router.post(
    "/objections/{objection_id}/resolve",
    response_model=TelegramObjectionOut,
    dependencies=[Depends(require_permission("telegram.objection.resolve"))],
)
async def resolve_objection(
    objection_id: UUID,
    payload: TelegramObjectionResolve,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> TelegramObjectionOut:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    obj = await service.resolve_objection(
        db, objection_id, payload, user_id=user_uuid
    )
    return TelegramObjectionOut.model_validate(obj)