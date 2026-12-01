from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.modules.loadings.models import Loading, LoadingItem, LoadingStatusEnum
from app.modules.products.models import Product
from app.modules.stock.models import (
    ItemTypeEnum,
    LocationTypeEnum,
    StockBalance,
)
from app.modules.stores.models import Store
from app.modules.users.models import User, UserTask


async def _validate_agent(db: AsyncSession, agent_id: UUID) -> User:
    agent = await db.get(User, agent_id)
    if agent is None or not agent.is_active:
        raise NotFoundError("Agent topilmadi yoki faol emas")
    is_agent = await db.scalar(
        select(UserTask).where(UserTask.user_id == agent_id, UserTask.task == "agent")
    )
    if is_agent is None:
        raise NotFoundError("Bu foydalanuvchi agent vazifasiga ega emas")
    return agent


async def get_custody(db: AsyncSession, agent_id: UUID) -> list[dict]:
    """Agent zimmasidagi tovarlar."""
    rows = await db.execute(
        select(StockBalance, Product)
        .join(Product, Product.id == StockBalance.item_id)
        .where(
            StockBalance.location_type == LocationTypeEnum.AGENT_CUSTODY,
            StockBalance.location_id == agent_id,
            StockBalance.item_type == ItemTypeEnum.PRODUCT,
            StockBalance.quantity > 0,
        )
    )
    out = []
    for balance, product in rows:
        out.append(
            {
                "product_id": product.id,
                "product_name": product.name,
                "quantity": int(balance.quantity),
                "unit_price": product.sale_price,
                "total_value": (product.sale_price * Decimal(int(balance.quantity))).quantize(
                    Decimal("0.01")
                ),
            }
        )
    return out


async def get_route(db: AsyncSession, agent_id: UUID) -> list[dict]:
    """Agentga biriktirilgan do'konlar ro'yxati (marshrut)."""
    stores = await db.scalars(
        select(Store).where(Store.assigned_agent_id == agent_id, Store.is_active.is_(True))
    )
    out = []
    for store in stores:
        # Oxirgi tashrif (sotuvdan) — hozircha sotuv yo'q, shuning uchun None
        out.append(
            {
                "store_id": store.id,
                "store_name": store.name,
                "address": store.address,
                "latitude": store.latitude,
                "longitude": store.longitude,
                "visited": False,
                "last_visit_at": None,
                "debt_amount": Decimal("0.00"),
            }
        )
    return out


async def get_day(db: AsyncSession, agent_id: UUID, on_date: date | None = None) -> dict:
    """Agentning bir kundagi holati."""
    await _validate_agent(db, agent_id)
    target_date = on_date or date.today()
    start = datetime.combine(target_date, datetime.min.time(), tzinfo=UTC)
    end = start + timedelta(days=1)

    # Bugungi yuklashlar
    loadings = await db.scalars(
        select(Loading).where(
            Loading.agent_id == agent_id,
            Loading.status == LoadingStatusEnum.ACCEPTED,
            Loading.accepted_at >= start,
            Loading.accepted_at < end,
        )
    )
    loadings_list = list(loadings)
    total_items_loaded = sum(l.total_items for l in loadings_list)
    total_loadings_count = len(loadings_list)

    # Zimma (joriy)
    custody = await get_custody(db, agent_id)
    total_items_in_custody = sum(item["quantity"] for item in custody)

    # Marshrut
    route = await get_route(db, agent_id)

    # Sotuv hozircha yo'q
    return {
        "agent_id": agent_id,
        "date": target_date.isoformat(),
        "total_loadings_count": total_loadings_count,
        "total_items_loaded": total_items_loaded,
        "total_items_sold": 0,
        "total_items_in_custody": total_items_in_custody,
        "total_cash_collected": Decimal("0.00"),
        "total_debt_created": Decimal("0.00"),
        "route_stops": route,
    }


async def get_performance(db: AsyncSession, agent_id: UUID, month: str | None = None) -> dict:
    """Agentning oylik natijasi."""
    await _validate_agent(db, agent_id)

    if month:
        year, mon = month.split("-")
        month_start = datetime(int(year), int(mon), 1, tzinfo=UTC)
    else:
        today = date.today()
        month_start = datetime(today.year, today.month, 1, tzinfo=UTC)

    if month_start.month == 12:
        month_end = datetime(month_start.year + 1, 1, 1, tzinfo=UTC)
    else:
        month_end = datetime(month_start.year, month_start.month + 1, 1, tzinfo=UTC)

    # Oylik yuklashlar
    loadings = await db.scalars(
        select(Loading).where(
            Loading.agent_id == agent_id,
            Loading.status == LoadingStatusEnum.ACCEPTED,
            Loading.accepted_at >= month_start,
            Loading.accepted_at < month_end,
        )
    )
    loadings_list = list(loadings)

    total_loaded_value = sum(l.total_amount for l in loadings_list)

    # Sotuv hozircha yo'q
    return {
        "agent_id": agent_id,
        "month": month_start.strftime("%Y-%m"),
        "total_sales_amount": Decimal("0.00"),
        "total_collected_amount": Decimal("0.00"),
        "stores_visited": 0,
        "collection_rate_percent": Decimal("0.00"),
        "debt_over_31_days": Decimal("0.00"),
        "bonus_status": "not_applicable",
    }