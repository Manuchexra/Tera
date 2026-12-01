from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import require_permission
from app.modules.reports import service
from app.modules.reports.schemas import (
    AgentReportOut,
    AgentDailyOut,
    DailyReportOut,
    DesktopDashboardOut,
    OwnerDashboardOut,
    ProductReportItemOut,
    ReturnReportOut,
    ShortfallReportOut,
    StoreReportOut,
    SummaryOut,
)

router = APIRouter(tags=["reports"])


@router.get(
    "/reports/daily",
    response_model=DailyReportOut,
    dependencies=[Depends(require_permission("reports.view"))],
)
async def get_daily_report(
    db: AsyncSession = Depends(get_db),
    on_date: date | None = Query(default=None, alias="date"),
) -> DailyReportOut:
    data = await service.get_daily_report(db, on_date)
    return DailyReportOut(**data)


@router.get(
    "/reports/summary",
    response_model=SummaryOut,
    dependencies=[Depends(require_permission("reports.view"))],
)
async def get_summary(
    db: AsyncSession = Depends(get_db),
    period: str = Query(default="today", pattern="^(today|week|month)$"),
) -> SummaryOut:
    data = await service.get_summary(db, period)
    return SummaryOut(**data)


@router.get(
    "/reports/stores/{store_id}",
    response_model=StoreReportOut,
    dependencies=[Depends(require_permission("reports.view"))],
)
async def get_store_report(
    store_id: UUID, db: AsyncSession = Depends(get_db)
) -> StoreReportOut:
    data = await service.get_store_report(db, store_id)
    return StoreReportOut(**data)


@router.get(
    "/reports/products",
    response_model=list[ProductReportItemOut],
    dependencies=[Depends(require_permission("reports.view"))],
)
async def get_products_report(
    db: AsyncSession = Depends(get_db),
) -> list[ProductReportItemOut]:
    data = await service.get_products_report(db)
    return [ProductReportItemOut(**item) for item in data]


@router.get(
    "/reports/returns",
    response_model=ReturnReportOut,
    dependencies=[Depends(require_permission("reports.view"))],
)
async def get_returns_report(db: AsyncSession = Depends(get_db)) -> ReturnReportOut:
    data = await service.get_returns_report(db)
    return ReturnReportOut(**data)


@router.get(
    "/reports/shortfalls",
    response_model=ShortfallReportOut,
    dependencies=[Depends(require_permission("reports.view"))],
)
async def get_shortfalls_report(
    db: AsyncSession = Depends(get_db),
) -> ShortfallReportOut:
    data = await service.get_shortfalls_report(db)
    return ShortfallReportOut(**data)


@router.get(
    "/reports/agents",
    response_model=list[AgentReportOut],
    dependencies=[Depends(require_permission("reports.view"))],
)
async def get_agents_report(
    db: AsyncSession = Depends(get_db),
) -> list[AgentReportOut]:
    data = await service.get_agents_report(db)
    return [AgentReportOut(**item) for item in data]


@router.get(
    "/dashboard/owner",
    response_model=OwnerDashboardOut,
    dependencies=[Depends(require_permission("reports.view"))],
)
async def get_owner_dashboard(
    db: AsyncSession = Depends(get_db),
) -> OwnerDashboardOut:
    data = await service.get_owner_dashboard(db)
    return OwnerDashboardOut(**data)


@router.get(
    "/dashboard/desktop",
    response_model=DesktopDashboardOut,
    dependencies=[Depends(require_permission("reports.view"))],
)
async def get_desktop_dashboard(
    db: AsyncSession = Depends(get_db),
) -> DesktopDashboardOut:
    data = await service.get_desktop_dashboard(db)
    return DesktopDashboardOut(**data)