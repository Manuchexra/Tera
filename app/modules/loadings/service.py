import uuid
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.events import write_event
from app.core.exceptions import ConflictError, NotFoundError, PermissionDeniedError
from app.modules.loadings.models import (
    Loading,
    LoadingConfirmationTypeEnum,
    LoadingItem,
    LoadingStatusEnum,
)
from app.modules.loadings.schemas import LoadingAcceptRequest, LoadingCreate
from app.modules.products.models import Product
from app.modules.stock.models import ItemTypeEnum, LocationTypeEnum, MovementDirectionEnum
from app.modules.stock.service import _apply_movement, get_balance
from app.modules.users.models import User, UserTask


async def _validate_agent(db: AsyncSession, agent_id: UUID) -> User:
    agent = await db.get(User, agent_id)
    if agent is None or not agent.is_active:
        raise NotFoundError("Agent topilmadi yoki faol emas")
    is_agent = await db.scalar(
        select(UserTask).where(UserTask.user_id == agent_id, UserTask.task == "agent")
    )
    if is_agent is None:
        raise ConflictError("Bu foydalanuvchi agent vazifasiga ega emas")
    return agent


async def _validate_product(db: AsyncSession, product_id: UUID) -> Product:
    product = await db.get(Product, product_id)
    if product is None:
        raise NotFoundError("Mahsulot topilmadi")
    if not product.is_active:
        raise ConflictError("Mahsulot arxivlangan")
    return product


async def list_loadings(
    db: AsyncSession,
    *,
    agent_id: UUID | None = None,
    status: LoadingStatusEnum | None = None,
) -> list[Loading]:
    stmt = select(Loading).order_by(Loading.created_at.desc())
    if agent_id is not None:
        stmt = stmt.where(Loading.agent_id == agent_id)
    if status is not None:
        stmt = stmt.where(Loading.status == status)
    result = await db.scalars(stmt)
    return list(result)


async def get_loading(db: AsyncSession, loading_id: UUID) -> Loading:
    loading = await db.get(Loading, loading_id)
    if loading is None:
        raise NotFoundError("Yuklash topilmadi")
    return loading


async def get_loading_items(db: AsyncSession, loading_id: UUID) -> list[LoadingItem]:
    result = await db.scalars(select(LoadingItem).where(LoadingItem.loading_id == loading_id))
    return list(result)


async def create_loading(
    db: AsyncSession,
    payload: LoadingCreate,
    *,
    user_id: UUID,
    device_id: UUID | None = None,
) -> Loading:
    await _validate_agent(db, payload.agent_id)

    items: list[LoadingItem] = []
    total_items = 0
    total_amount = Decimal("0")

    for item in payload.items:
        product = await _validate_product(db, item.product_id)
        available = await get_balance(
            db,
            location_type=LocationTypeEnum.FINISHED_GOODS,
            location_id=None,
            item_type=ItemTypeEnum.PRODUCT,
            item_id=item.product_id,
        )
        if available < item.quantity:
            raise ConflictError(
                f"Skladda yetarli emas: {product.name} (kerak {item.quantity}, bor {available})"
            )
        unit_price = product.sale_price
        total_price = (unit_price * item.quantity).quantize(Decimal("0.01"))
        items.append(
            LoadingItem(
                product_id=item.product_id,
                quantity=item.quantity,
                unit_price=unit_price,
                total_price=total_price,
            )
        )
        total_items += item.quantity
        total_amount += total_price

    event_id = payload.event_id or uuid.uuid4()
    occurred_at = datetime.now(UTC)

    loading = Loading(
        agent_id=payload.agent_id,
        status=LoadingStatusEnum.PENDING,
        total_items=total_items,
        total_amount=total_amount,
        note=payload.note,
        created_by=user_id,
        gps_lat=payload.gps_lat,
        gps_lng=payload.gps_lng,
    )
    db.add(loading)
    await db.flush()

    for item in items:
        item.loading_id = loading.id
        db.add(item)
    await db.flush()

    event = await write_event(
        db,
        event_type="loading.created",
        aggregate_type="loading",
        aggregate_id=loading.id,
        occurred_at=occurred_at,
        event_id=event_id,
        payload={
            "agent_id": str(payload.agent_id),
            "items": [
                {
                    "product_id": str(i.product_id),
                    "quantity": i.quantity,
                    "unit_price": str(i.unit_price),
                }
                for i in items
            ],
            "total_amount": str(total_amount),
        },
        user_id=user_id,
        device_id=device_id,
        gps_lat=payload.gps_lat,
        gps_lng=payload.gps_lng,
    )
    loading.event_id = event.id
    await db.flush()
    return loading


async def accept_loading(
    db: AsyncSession,
    loading_id: UUID,
    payload: LoadingAcceptRequest,
    *,
    user_id: UUID,
    device_id: UUID | None = None,
) -> Loading:
    loading = await get_loading(db, loading_id)
    if loading.status != LoadingStatusEnum.PENDING:
        raise ConflictError(f"Yuklash holati noto'g'ri: {loading.status.value}")

    # Ikki tomonlama tasdiq: yaratgan odam va tasdiqlovchi bir xil bo'lmasligi kerak
    if loading.created_by == user_id:
        raise PermissionDeniedError(
            "Yuklashni yaratgan odam o'zi tasdiqlay olmaydi (ikki tomonlama tasdiq)"
        )

    # Agent o'z yuklashini tasdiqlaydi yoki masofaviy tasdiq
    if payload.confirmation_type == LoadingConfirmationTypeEnum.AGENT:
        if loading.agent_id != user_id:
            raise PermissionDeniedError("Faqat agent o'z yuklashini tasdiqlay oladi")
        if payload.photo_url:
            raise ConflictError("Agent tasdig'ida rasm shart emas")
    else:  # REMOTE
        if not payload.photo_url:
            raise ConflictError("Masofaviy tasdiqda rasm majburiy")

    items = await get_loading_items(db, loading_id)
    occurred_at = datetime.now(UTC)

    event_id = payload.event_id or uuid.uuid4()
    event = await write_event(
        db,
        event_type="loading.accepted",
        aggregate_type="loading",
        aggregate_id=loading.id,
        occurred_at=occurred_at,
        event_id=event_id,
        payload={
            "confirmation_type": payload.confirmation_type.value,
            "photo_url": payload.photo_url,
        },
        user_id=user_id,
        device_id=device_id,
        gps_lat=payload.gps_lat,
        gps_lng=payload.gps_lng,
    )

    for item in items:
        await _apply_movement(
            db,
            event_id=event.id,
            direction=MovementDirectionEnum.OUT,
            location_type=LocationTypeEnum.FINISHED_GOODS,
            location_id=None,
            item_type=ItemTypeEnum.PRODUCT,
            item_id=item.product_id,
            quantity=Decimal(item.quantity),
            reference_type="loading",
            reference_id=loading.id,
            note=None,
            occurred_at=occurred_at,
        )
        await _apply_movement(
            db,
            event_id=event.id,
            direction=MovementDirectionEnum.IN,
            location_type=LocationTypeEnum.AGENT_CUSTODY,
            location_id=loading.agent_id,
            item_type=ItemTypeEnum.PRODUCT,
            item_id=item.product_id,
            quantity=Decimal(item.quantity),
            reference_type="loading",
            reference_id=loading.id,
            note=None,
            occurred_at=occurred_at,
        )

    loading.status = LoadingStatusEnum.ACCEPTED
    loading.confirmation_type = payload.confirmation_type
    loading.accepted_by = user_id
    loading.accepted_at = occurred_at
    loading.photo_url = payload.photo_url
    loading.accept_event_id = event.id
    if payload.note:
        loading.note = (loading.note or "") + "\n" + payload.note
    await db.flush()
    return loading