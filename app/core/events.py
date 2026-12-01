import uuid
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import DateTime, Float, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID as PGUUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.core.config import settings
from app.core.database import Base
from app.core.exceptions import AppError
from app.core.redis import redis_client



class Event(Base):
    __tablename__ = "events"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), unique=True, nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    aggregate_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    aggregate_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)

    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)

    user_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True, index=True)
    device_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)

    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    gps_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    gps_lng: Mapped[float | None] = mapped_column(Float, nullable=True)

    metadata_: Mapped[dict[str, Any]] = mapped_column("metadata", JSONB, nullable=False, default=dict)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class EventLink(Base):
    __tablename__ = "event_links"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_event_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("events.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    target_event_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("events.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    link_type: Mapped[str] = mapped_column(String(50), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


def _resolve_occurred_at(device_time: datetime | None, recorded_at: datetime) -> tuple[datetime, dict[str, Any]]:
    """20.2.4 qoidasi: device_time va server vaqti orasidagi farqga qarab occurred_at ni aniqlaydi."""
    meta: dict[str, Any] = {}
    if device_time is None:
        return recorded_at, {"time_source": "server"}

    device_time_utc = device_time.astimezone(UTC)
    delta = abs((recorded_at - device_time_utc).total_seconds())

    tolerance = settings.event_time_tolerance_minutes * 60
    max_drift = settings.event_time_max_drift_hours * 3600

    if delta <= tolerance:
        return device_time_utc, {"time_source": "device"}
    if delta <= max_drift:
        meta["time_suspicious"] = True
        meta["device_time"] = device_time_utc.isoformat()
        meta["drift_seconds"] = int(delta)
        return recorded_at, meta

    raise AppError(
        detail="Qurilma vaqti server vaqtidan 1 kundan ko'proq farq qiladi. Soatni to'g'rilang.",
        code="time_drift_too_large",
    )


async def write_event(
    db: AsyncSession,
    *,
    event_type: str,
    aggregate_type: str,
    aggregate_id: UUID,
    occurred_at: datetime,
    event_id: UUID | None = None,
    payload: dict[str, Any] | None = None,
    user_id: UUID | None = None,
    device_id: UUID | None = None,
    device_time: datetime | None = None,  # ← QO'SHING
    gps_lat: float | None = None,
    gps_lng: float | None = None,
    metadata: dict[str, Any] | None = None,
) -> Event:
    """
    Markaziy event yozish funksiyasi.

    - `occurred_at` majburiy va timezone-aware bo'lishi shart.
    - `event_id` berilmasa UUID4 generatsiya qilinadi.
    - `event_id` unikalligi tekshiriladi — takroriy yuborish xavfsiz (idempotent).
    """
    if occurred_at.tzinfo is None:
        raise ValueError("occurred_at must include a timezone")

    actual_event_id = event_id or uuid.uuid4()

    from sqlalchemy import select
    existing = await db.scalar(select(Event).where(Event.event_id == actual_event_id))
    if existing is not None:
        return existing

    recorded_at = datetime.now(UTC)
    merged_meta = dict(metadata or {})

    if device_time is not None and device_time.tzinfo is not None:
        device_time_utc = device_time.astimezone(UTC)
        delta = abs((recorded_at - device_time_utc).total_seconds())
        tolerance = settings.event_time_tolerance_minutes * 60
        max_drift = settings.event_time_max_drift_hours * 3600
        if delta > max_drift:
            raise AppError(
                detail="Qurilma vaqti server vaqtidan 1 kundan ko'proq farq qiladi. Soatni to'g'rilang.",
                code="time_drift_too_large",
            )
        if delta > tolerance:
            merged_meta["time_suspicious"] = True
            merged_meta["device_time"] = device_time_utc.isoformat()
            merged_meta["drift_seconds"] = int(delta)

    event = Event(
        event_id=actual_event_id,
        event_type=event_type,
        aggregate_type=aggregate_type,
        aggregate_id=aggregate_id,
        payload=payload or {},
        user_id=user_id,
        device_id=device_id,
        occurred_at=occurred_at,
        recorded_at=recorded_at,
        gps_lat=gps_lat,
        gps_lng=gps_lng,
        metadata_=merged_meta,
    )
    db.add(event)
    await db.flush()

    try:
        await redis_client.publish(
            "events:new",
            f'{{"event_id":"{event.id}","event_type":"{event_type}","aggregate_id":"{aggregate_id}"}}',
        )
    except Exception:
        pass

    return event


async def link_events(
    db: AsyncSession,
    *,
    source_event_id: UUID,
    target_event_id: UUID,
    link_type: str,
    reason: str,
) -> EventLink:
    link = EventLink(
        source_event_id=source_event_id,
        target_event_id=target_event_id,
        link_type=link_type,
        reason=reason,
    )
    db.add(link)
    await db.flush()
    return link