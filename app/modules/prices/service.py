import uuid
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.events import write_event
from app.core.exceptions import NotFoundError
from app.modules.prices.models import PriceHistory
from app.modules.prices.schemas import PriceChangeRequest
from app.modules.products.models import Product


async def list_prices(db: AsyncSession) -> list[Product]:
    result = await db.scalars(select(Product).where(Product.is_active.is_(True)).order_by(Product.name))
    return list(result)


async def get_price_history(
    db: AsyncSession, product_id: UUID, *, limit: int = 100
) -> list[PriceHistory]:
    result = await db.scalars(
        select(PriceHistory)
        .where(PriceHistory.product_id == product_id)
        .order_by(PriceHistory.changed_at.desc())
        .limit(limit)
    )
    return list(result)


async def change_price(
    db: AsyncSession,
    payload: PriceChangeRequest,
    *,
    user_id: UUID,
    device_id: UUID | None = None,
) -> tuple[Product, PriceHistory]:
    product = await db.get(Product, payload.product_id)
    if product is None:
        raise NotFoundError("Mahsulot topilmadi")

    old_price = product.sale_price
    event_id = payload.event_id or uuid.uuid4()

    # Event yozish (o'zgarmas jurnal)
    event = await write_event(
        db,
        event_type="price.changed",
        aggregate_type="product",
        aggregate_id=product.id,
        occurred_at=datetime.now(UTC),
        event_id=event_id,
        payload={
            "product_id": str(product.id),
            "old_price": str(old_price),
            "new_price": str(payload.new_price),
            "reason": payload.reason,
        },
        user_id=user_id,
        device_id=device_id,
    )

    # Proyeksiya: mahsulot narxini yangilash
    product.sale_price = payload.new_price

    # Proyeksiya: tarixga yozish
    history = PriceHistory(
        product_id=product.id,
        old_price=old_price,
        new_price=payload.new_price,
        changed_by=user_id,
        reason=payload.reason,
        event_id=event.id,
        changed_at=event.occurred_at,
    )
    db.add(history)
    await db.flush()
    return product, history