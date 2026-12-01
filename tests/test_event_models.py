from datetime import datetime
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import Base
from app.core.events import Event, EventLink, write_event
from app.modules.devices.models import Device  # noqa: F401
from app.modules.users.models import User


def test_foundation_models_are_registered_with_expected_event_columns() -> None:
    expected_tables = {
        "users",
        "roles",
        "permissions",
        "role_permissions",
        "user_roles",
        "user_tasks",
        "devices",
        "events",
        "event_links",
    }

    assert expected_tables <= Base.metadata.tables.keys()
    assert {
        "id",
        "event_id",
        "event_type",
        "aggregate_type",
        "aggregate_id",
        "payload",
        "user_id",
        "device_id",
        "occurred_at",
        "recorded_at",
        "gps_lat",
        "gps_lng",
        "metadata",
        "created_at",
    } == set(Event.__table__.columns.keys())
    assert isinstance(Event.__table__.c.payload.type, JSONB)
    assert Event.__table__.c.event_id.unique is True
    assert User.__tablename__ == "users"
    assert EventLink.__tablename__ == "event_links"


@pytest.mark.asyncio
async def test_write_event_rejects_timezone_naive_business_time() -> None:
    with pytest.raises(ValueError, match="occurred_at must include a timezone"):
        await write_event(
            AsyncMock(spec=AsyncSession),
            event_type="sale.created",
            aggregate_type="sale",
            aggregate_id=uuid4(),
            occurred_at=datetime(2026, 1, 1),
        )