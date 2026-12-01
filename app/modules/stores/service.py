from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.modules.stores.models import Store
from app.modules.stores.schemas import StoreCreate, StoreUpdate
from app.modules.users.models import User, UserTask


async def _validate_agent(db: AsyncSession, agent_id: UUID) -> None:
    agent = await db.get(User, agent_id)
    if agent is None or not agent.is_active:
        raise NotFoundError("Agent topilmadi yoki faol emas")
    is_agent = await db.scalar(
        select(UserTask).where(UserTask.user_id == agent_id, UserTask.task == "agent")
    )
    if is_agent is None:
        raise ConflictError("Bu foydalanuvchi agent vazifasiga ega emas")


async def list_stores(
    db: AsyncSession,
    *,
    search: str | None = None,
    is_active: bool | None = None,
    assigned_agent_id: UUID | None = None,
) -> list[Store]:
    stmt = select(Store).order_by(Store.name)
    if search:
        pattern = f"%{search.lower()}%"
        stmt = stmt.where(Store.name.ilike(pattern))
    if is_active is not None:
        stmt = stmt.where(Store.is_active == is_active)
    if assigned_agent_id is not None:
        stmt = stmt.where(Store.assigned_agent_id == assigned_agent_id)
    result = await db.scalars(stmt)
    return list(result)


async def get_store(db: AsyncSession, store_id: UUID) -> Store:
    store = await db.get(Store, store_id)
    if store is None:
        raise NotFoundError("Do'kon topilmadi")
    return store


async def create_store(db: AsyncSession, payload: StoreCreate) -> Store:
    if payload.assigned_agent_id is not None:
        await _validate_agent(db, payload.assigned_agent_id)
    store = Store(**payload.model_dump())
    db.add(store)
    await db.flush()
    await db.refresh(store)
    return store


async def update_store(db: AsyncSession, store_id: UUID, payload: StoreUpdate) -> Store:
    store = await get_store(db, store_id)
    data = payload.model_dump(exclude_unset=True)
    if data.get("assigned_agent_id") is not None:
        await _validate_agent(db, data["assigned_agent_id"])
    for key, value in data.items():
        setattr(store, key, value)
    await db.flush()
    await db.refresh(store)
    return store


async def set_location(
    db: AsyncSession, store_id: UUID, latitude: float, longitude: float
) -> Store:
    store = await get_store(db, store_id)
    store.latitude = latitude
    store.longitude = longitude
    await db.flush()
    await db.refresh(store)
    return store


async def archive_store(db: AsyncSession, store_id: UUID) -> Store:
    store = await get_store(db, store_id)
    store.is_active = False
    await db.flush()
    await db.refresh(store)
    return store