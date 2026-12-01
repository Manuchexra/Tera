import uuid
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.events import write_event
from app.core.exceptions import ConflictError, NotFoundError
from app.modules.stock.models import (
    ItemTypeEnum,
    LocationTypeEnum,
    MovementDirectionEnum,
    StockBalance,
    StockCount,
    StockCountItem,
    StockMovement,
)
from app.modules.stock.schemas import StockCountCreate


async def get_balance(
    db: AsyncSession,
    *,
    location_type: LocationTypeEnum,
    location_id: UUID | None,
    item_type: ItemTypeEnum,
    item_id: UUID,
) -> Decimal:
    balance = await db.scalar(
        select(StockBalance).where(
            StockBalance.location_type == location_type,
            StockBalance.location_id == location_id,
            StockBalance.item_type == item_type,
            StockBalance.item_id == item_id,
        )
    )
    return balance.quantity if balance else Decimal("0.000")


async def list_balances(
    db: AsyncSession,
    *,
    location_type: LocationTypeEnum | None = None,
    location_id: UUID | None = None,
    item_type: ItemTypeEnum | None = None,
    item_id: UUID | None = None,
) -> list[StockBalance]:
    stmt = select(StockBalance).order_by(
        StockBalance.location_type, StockBalance.item_type
    )
    if location_type is not None:
        stmt = stmt.where(StockBalance.location_type == location_type)
    if location_id is not None:
        stmt = stmt.where(StockBalance.location_id == location_id)
    if item_type is not None:
        stmt = stmt.where(StockBalance.item_type == item_type)
    if item_id is not None:
        stmt = stmt.where(StockBalance.item_id == item_id)
    result = await db.scalars(stmt)
    return list(result)


async def list_movements(
    db: AsyncSession,
    *,
    item_type: ItemTypeEnum | None = None,
    item_id: UUID | None = None,
    location_type: LocationTypeEnum | None = None,
    location_id: UUID | None = None,
    limit: int = 200,
) -> list[StockMovement]:
    stmt = select(StockMovement).order_by(StockMovement.occurred_at.desc()).limit(limit)
    if item_type is not None:
        stmt = stmt.where(StockMovement.item_type == item_type)
    if item_id is not None:
        stmt = stmt.where(StockMovement.item_id == item_id)
    if location_type is not None:
        stmt = stmt.where(StockMovement.location_type == location_type)
    if location_id is not None:
        stmt = stmt.where(StockMovement.location_id == location_id)
    result = await db.scalars(stmt)
    return list(result)


async def _apply_movement(
    db: AsyncSession,
    *,
    event_id: UUID,
    direction: MovementDirectionEnum,
    location_type: LocationTypeEnum,
    location_id: UUID | None,
    item_type: ItemTypeEnum,
    item_id: UUID,
    quantity: Decimal,
    reference_type: str,
    reference_id: UUID,
    note: str | None,
    occurred_at: datetime,
) -> StockMovement:
    """Harakatni yozadi va qoldiqni yangilaydi."""
    movement = StockMovement(
        event_id=event_id,
        direction=direction,
        location_type=location_type,
        location_id=location_id,
        item_type=item_type,
        item_id=item_id,
        quantity=quantity,
        reference_type=reference_type,
        reference_id=reference_id,
        note=note,
        occurred_at=occurred_at,
    )
    db.add(movement)

    balance = await db.scalar(
        select(StockBalance).where(
            StockBalance.location_type == location_type,
            StockBalance.location_id == location_id,
            StockBalance.item_type == item_type,
            StockBalance.item_id == item_id,
        )
    )
    if balance is None:
        balance = StockBalance(
            location_type=location_type,
            location_id=location_id,
            item_type=item_type,
            item_id=item_id,
            quantity=Decimal("0.000"),
        )
        db.add(balance)
        await db.flush()

    if direction == MovementDirectionEnum.IN:
        balance.quantity += quantity
    else:
        balance.quantity -= quantity

    await db.flush()
    return movement


async def record_purchase_in(
    db: AsyncSession,
    *,
    event_id: UUID,
    purchase_type: str,
    raw_material_id: UUID | None,
    packaging_material_id: UUID | None,
    quantity: Decimal,
    purchase_id: UUID,
    occurred_at: datetime,
) -> None:
    """Xarid qilingan tovarni omborga kiritadi."""
    if purchase_type == "raw_material" and raw_material_id is not None:
        await _apply_movement(
            db,
            event_id=event_id,
            direction=MovementDirectionEnum.IN,
            location_type=LocationTypeEnum.RAW_MATERIAL,
            location_id=None,
            item_type=ItemTypeEnum.RAW_MATERIAL,
            item_id=raw_material_id,
            quantity=quantity,
            reference_type="purchase",
            reference_id=purchase_id,
            note=None,
            occurred_at=occurred_at,
        )
    elif purchase_type == "packaging_material" and packaging_material_id is not None:
        await _apply_movement(
            db,
            event_id=event_id,
            direction=MovementDirectionEnum.IN,
            location_type=LocationTypeEnum.PACKAGING_MATERIAL,
            location_id=None,
            item_type=ItemTypeEnum.PACKAGING_MATERIAL,
            item_id=packaging_material_id,
            quantity=quantity,
            reference_type="purchase",
            reference_id=purchase_id,
            note=None,
            occurred_at=occurred_at,
        )


async def create_stock_count(
    db: AsyncSession,
    payload: StockCountCreate,
    *,
    user_id: UUID,
    device_id: UUID | None = None,
) -> StockCount:
    if payload.location_type == LocationTypeEnum.AGENT_CUSTODY and payload.location_id is None:
        raise ConflictError("Agent zimmasidagi sanoq uchun location_id (agent user_id) majburiy")

    count = StockCount(
        location_type=payload.location_type,
        location_id=payload.location_id,
        status="completed",
        note=payload.note,
    )
    db.add(count)
    await db.flush()

    event_id = uuid.uuid4()
    occurred_at = datetime.now(UTC)

    event = await write_event(
        db,
        event_type="stock.count.completed",
        aggregate_type="stock_count",
        aggregate_id=count.id,
        occurred_at=occurred_at,
        event_id=event_id,
        payload={
            "location_type": payload.location_type.value,
            "location_id": str(payload.location_id) if payload.location_id else None,
            "items": [
                {
                    "item_type": i.item_type.value,
                    "item_id": str(i.item_id),
                    "counted_quantity": str(i.counted_quantity),
                    "reason": i.reason,
                }
                for i in payload.items
            ],
        },
        user_id=user_id,
        device_id=device_id,
    )
    count.event_id = event.id

    for item in payload.items:
        system_qty = await get_balance(
            db,
            location_type=payload.location_type,
            location_id=payload.location_id,
            item_type=item.item_type,
            item_id=item.item_id,
        )
        difference = item.counted_quantity - system_qty
        count_item = StockCountItem(
            stock_count_id=count.id,
            item_type=item.item_type,
            item_id=item.item_id,
            system_quantity=system_qty,
            counted_quantity=item.counted_quantity,
            difference=difference,
            reason=item.reason,
        )
        db.add(count_item)

        if difference != 0:
            direction = (
                MovementDirectionEnum.IN if difference > 0 else MovementDirectionEnum.OUT
            )
            await _apply_movement(
                db,
                event_id=event.id,
                direction=direction,
                location_type=payload.location_type,
                location_id=payload.location_id,
                item_type=item.item_type,
                item_id=item.item_id,
                quantity=abs(difference),
                reference_type="stock_count",
                reference_id=count.id,
                note=item.reason,
                occurred_at=occurred_at,
            )

    count.completed_at = occurred_at
    await db.flush()
    return count


async def list_stock_counts(db: AsyncSession) -> list[StockCount]:
    result = await db.scalars(select(StockCount).order_by(StockCount.started_at.desc()))
    return list(result)


async def get_stock_count(db: AsyncSession, count_id: UUID) -> StockCount:
    count = await db.get(StockCount, count_id)
    if count is None:
        raise NotFoundError("Inventarizatsiya topilmadi")
    return count


async def get_count_items(db: AsyncSession, count_id: UUID) -> list[StockCountItem]:
    result = await db.scalars(
        select(StockCountItem).where(StockCountItem.stock_count_id == count_id)
    )
    return list(result)