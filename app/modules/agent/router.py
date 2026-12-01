from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import CurrentUser, require_permission
from app.modules.agent import service
from app.modules.agent.schemas import (
    AgentDayOut,
    AgentPerformanceOut,
    CustodyItemOut,
    RouteStopOut,
)

router = APIRouter(prefix="/agent", tags=["agent"])


@router.get(
    "/day",
    response_model=AgentDayOut,
    dependencies=[Depends(require_permission("route.view"))],
)
async def get_day(
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    on_date: date | None = Query(default=None, alias="date"),
) -> AgentDayOut:
    from uuid import UUID as UUIDType

    agent_id = UUIDType(user["user_id"])
    data = await service.get_day(db, agent_id, on_date)
    return AgentDayOut(**data)


@router.get(
    "/custody",
    response_model=list[CustodyItemOut],
    dependencies=[Depends(require_permission("route.view"))],
)
async def get_custody(
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> list[CustodyItemOut]:
    from uuid import UUID as UUIDType

    agent_id = UUIDType(user["user_id"])
    items = await service.get_custody(db, agent_id)
    return [CustodyItemOut(**item) for item in items]


@router.get(
    "/route",
    response_model=list[RouteStopOut],
    dependencies=[Depends(require_permission("route.view"))],
)
async def get_route(
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> list[RouteStopOut]:
    from uuid import UUID as UUIDType

    agent_id = UUIDType(user["user_id"])
    stops = await service.get_route(db, agent_id)
    return [RouteStopOut(**s) for s in stops]


@router.get(
    "/performance",
    response_model=AgentPerformanceOut,
    dependencies=[Depends(require_permission("route.view"))],
)
async def get_performance(
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    month: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
) -> AgentPerformanceOut:
    from uuid import UUID as UUIDType

    agent_id = UUIDType(user["user_id"])
    data = await service.get_performance(db, agent_id, month)
    return AgentPerformanceOut(**data)