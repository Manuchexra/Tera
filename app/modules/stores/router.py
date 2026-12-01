from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import require_permission
from app.modules.stores import service
from app.modules.stores.schemas import (
    StoreCreate,
    StoreLocationIn,
    StoreOut,
    StoreUpdate,
)

router = APIRouter(prefix="/stores", tags=["stores"])


@router.get(
    "",
    response_model=list[StoreOut],
    dependencies=[Depends(require_permission("reference.view"))],
)
async def list_stores(
    db: AsyncSession = Depends(get_db),
    search: str | None = Query(default=None, max_length=200),
    is_active: bool | None = Query(default=None),
    assigned_agent_id: UUID | None = Query(default=None),
) -> list[StoreOut]:
    items = await service.list_stores(
        db, search=search, is_active=is_active, assigned_agent_id=assigned_agent_id
    )
    return [StoreOut.model_validate(s) for s in items]


@router.post(
    "",
    response_model=StoreOut,
    status_code=201,
    dependencies=[Depends(require_permission("reference.create"))],
)
async def create_store(payload: StoreCreate, db: AsyncSession = Depends(get_db)) -> StoreOut:
    store = await service.create_store(db, payload)
    return StoreOut.model_validate(store)


@router.get(
    "/{store_id}",
    response_model=StoreOut,
    dependencies=[Depends(require_permission("reference.view"))],
)
async def get_store(store_id: UUID, db: AsyncSession = Depends(get_db)) -> StoreOut:
    store = await service.get_store(db, store_id)
    return StoreOut.model_validate(store)


@router.patch(
    "/{store_id}",
    response_model=StoreOut,
    dependencies=[Depends(require_permission("reference.update"))],
)
async def update_store(
    store_id: UUID, payload: StoreUpdate, db: AsyncSession = Depends(get_db)
) -> StoreOut:
    store = await service.update_store(db, store_id, payload)
    return StoreOut.model_validate(store)


@router.patch(
    "/{store_id}/location",
    response_model=StoreOut,
    dependencies=[Depends(require_permission("reference.update"))],
)
async def set_location(
    store_id: UUID, payload: StoreLocationIn, db: AsyncSession = Depends(get_db)
) -> StoreOut:
    store = await service.set_location(db, store_id, payload.latitude, payload.longitude)
    return StoreOut.model_validate(store)


@router.delete(
    "/{store_id}",
    response_model=StoreOut,
    dependencies=[Depends(require_permission("reference.archive"))],
)
async def archive_store(store_id: UUID, db: AsyncSession = Depends(get_db)) -> StoreOut:
    store = await service.archive_store(db, store_id)
    return StoreOut.model_validate(store)