import uuid
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.events import Event, write_event
from app.core.exceptions import ConflictError, NotFoundError
from app.modules.devices.models import Device
from app.modules.sync.models import (
    SyncConflict,
    SyncEvent,
    SyncEventStatusEnum,
)
from app.modules.sync.schemas import (
    RequestExceptionRequest,
    SyncEventItem,
)


async def push_events(
    db: AsyncSession,
    events: list[SyncEventItem],
    *,
    user_id: UUID,
    device_id: str | None = None,
) -> dict:
    """Offline eventlarni qabul qilish."""
    results = []
    applied = 0
    conflicts = 0
    duplicates = 0

    event_device_id = None
    if device_id is not None:
        event_device_id = await db.scalar(
            select(Device.id).where(
                Device.device_id == device_id,
                Device.user_id == user_id,
            )
        )

    for item in events:
        # Idempotentlik: event_id unikalligi
        existing = await db.scalar(
            select(SyncEvent).where(SyncEvent.event_id == item.event_id)
        )
        if existing is not None:
            results.append(
                {
                    "event_id": item.event_id,
                    "status": "duplicate",
                }
            )
            duplicates += 1
            continue

        # SyncEvent yaratish
        sync_event = SyncEvent(
            event_id=item.event_id,
            device_id=device_id,
            user_id=user_id,
            event_type=item.event_type,
            payload=item.payload,
            status=SyncEventStatusEnum.PENDING,
            device_time=item.device_time,
            recorded_at=datetime.now(UTC),
        )
        db.add(sync_event)
        await db.flush()

        # Event ni yozish
        try:
            event = await write_event(
                db,
                event_type=item.event_type,
                aggregate_type=_get_aggregate_type(item.event_type),
                aggregate_id=item.payload.get("aggregate_id", str(uuid.uuid4())),
                occurred_at=item.device_time or datetime.now(UTC),
                event_id=item.event_id,
                payload=item.payload,
                user_id=user_id,
                device_id=event_device_id,
            )
            sync_event.status = SyncEventStatusEnum.APPLIED
            sync_event.applied_event_id = event.id
            results.append({"event_id": item.event_id, "status": "applied"})
            applied += 1
        except ConflictError as exc:
            # Conflict
            sync_event.status = SyncEventStatusEnum.CONFLICT
            sync_event.error_message = str(exc)
            conflict = SyncConflict(
                sync_event_id=sync_event.id,
                user_id=user_id,
                error_code=getattr(exc, "code", "conflict"),
                error_message=str(exc),
            )
            db.add(conflict)
            results.append(
                {
                    "event_id": item.event_id,
                    "status": "conflict",
                    "error_code": getattr(exc, "code", "conflict"),
                    "error_message": str(exc),
                }
            )
            conflicts += 1
        except Exception as exc:
            sync_event.status = SyncEventStatusEnum.CONFLICT
            sync_event.error_message = str(exc)
            results.append(
                {
                    "event_id": item.event_id,
                    "status": "error",
                    "error_message": str(exc),
                }
            )
            conflicts += 1

    await db.flush()
    return {
        "total": len(events),
        "applied": applied,
        "conflicts": conflicts,
        "duplicates": duplicates,
        "results": results,
    }


def _get_aggregate_type(event_type: str) -> str:
    """Event turiga qarab aggregate turini aniqlash."""
    mapping = {
        "sale.created": "sale",
        "payment.created": "payment",
        "return.declared": "return",
        "return.accepted": "return",
        "loading.accepted": "loading",
        "expense.created": "expense",
        "production.batch.created": "production_batch",
        "purchase.created": "purchase",
        "stock.count.completed": "stock_count",
        "day_closing.submitted": "day_closing",
    }
    return mapping.get(event_type, "unknown")


async def list_sync_events(
    db: AsyncSession,
    *,
    user_id: UUID | None = None,
    status: SyncEventStatusEnum | None = None,
    limit: int = 100,
) -> list[SyncEvent]:
    stmt = select(SyncEvent).order_by(SyncEvent.recorded_at.desc()).limit(limit)
    if user_id is not None:
        stmt = stmt.where(SyncEvent.user_id == user_id)
    if status is not None:
        stmt = stmt.where(SyncEvent.status == status)
    result = await db.scalars(stmt)
    return list(result)


async def get_sync_status(db: AsyncSession, user_id: UUID) -> dict:
    pending = await db.scalar(
        select(func.count(SyncEvent.id)).where(
            SyncEvent.user_id == user_id,
            SyncEvent.status == SyncEventStatusEnum.PENDING,
        )
    )
    conflicts = await db.scalar(
        select(func.count(SyncConflict.id)).where(
            SyncConflict.user_id == user_id,
            SyncConflict.resolution.is_(None),
        )
    )
    last = await db.scalar(
        select(SyncEvent.recorded_at)
        .where(SyncEvent.user_id == user_id)
        .order_by(SyncEvent.recorded_at.desc())
        .limit(1)
    )
    return {
        "pending_count": pending or 0,
        "conflict_count": conflicts or 0,
        "last_event_at": last,
    }


async def pull_events(
    db: AsyncSession, since: datetime | None = None, limit: int = 200
) -> dict:
    """Delta olish: `since` dan keyingi eventlar."""
    stmt = select(Event).order_by(Event.recorded_at.asc()).limit(limit)
    if since is not None:
        stmt = stmt.where(Event.recorded_at > since)
    events = await db.scalars(stmt)
    events_list = list(events)

    next_since = (
        events_list[-1].recorded_at.isoformat()
        if events_list
        else (since.isoformat() if since else datetime.now(UTC).isoformat())
    )

    return {
        "events": [
            {
                "event_id": str(e.event_id),
                "event_type": e.event_type,
                "aggregate_type": e.aggregate_type,
                "aggregate_id": str(e.aggregate_id),
                "payload": e.payload,
                "occurred_at": e.occurred_at.isoformat(),
                "recorded_at": e.recorded_at.isoformat(),
            }
            for e in events_list
        ],
        "next_since": next_since,
    }


async def list_conflicts(
    db: AsyncSession, *, user_id: UUID | None = None, unresolved_only: bool = True
) -> list[SyncConflict]:
    stmt = select(SyncConflict).order_by(SyncConflict.created_at.desc())
    if user_id is not None:
        stmt = stmt.where(SyncConflict.user_id == user_id)
    if unresolved_only:
        stmt = stmt.where(SyncConflict.resolution.is_(None))
    result = await db.scalars(stmt)
    return list(result)


async def request_exception(
    db: AsyncSession,
    conflict_id: UUID,
    payload: RequestExceptionRequest,
    *,
    user_id: UUID,
) -> SyncConflict:
    conflict = await db.get(SyncConflict, conflict_id)
    if conflict is None:
        raise NotFoundError("Conflict topilmadi")
    if conflict.resolution is not None:
        raise ConflictError(f"Conflict allaqachon hal qilingan: {conflict.resolution}")

    conflict.resolution = "exception_requested"
    conflict.resolution_note = payload.note
    conflict.resolved_by = user_id
    conflict.resolved_at = datetime.now(UTC)
    await db.flush()
    return conflict


async def retry_conflict(
    db: AsyncSession,
    conflict_id: UUID,
    *,
    user_id: UUID,
    note: str | None = None,
) -> dict:
    conflict = await db.get(SyncConflict, conflict_id)
    if conflict is None:
        raise NotFoundError("Conflict topilmadi")

    sync_event = await db.get(SyncEvent, conflict.sync_event_id)
    if sync_event is None:
        raise NotFoundError("Sync event topilmadi")

    if sync_event.retry_count >= 3:
        raise ConflictError("Maksimal urinishlar soni oshib ketdi")

    sync_event.retry_count += 1
    sync_event.status = SyncEventStatusEnum.PENDING

    conflict.resolution = "retry"
    conflict.resolution_note = note or "Qayta urinish"
    conflict.resolved_by = user_id
    conflict.resolved_at = datetime.now(UTC)
    await db.flush()

    return {
        "sync_event_id": str(sync_event.id),
        "status": "pending",
        "message": "Qayta yuborish uchun tayyor",
    }