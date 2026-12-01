import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.events import write_event
from app.core.exceptions import ConflictError, NotFoundError
from app.modules.approvals.models import (
    Approval,
    ApprovalStatusEnum,
    ApprovalTypeEnum,
)
from app.modules.approvals.schemas import ApprovalCreate


async def list_approvals(
    db: AsyncSession,
    *,
    status: ApprovalStatusEnum | None = None,
    type_filter: ApprovalTypeEnum | None = None,
) -> list[Approval]:
    stmt = select(Approval).order_by(Approval.requested_at.desc())
    if status is not None:
        stmt = stmt.where(Approval.status == status)
    if type_filter is not None:
        stmt = stmt.where(Approval.type == type_filter)
    result = await db.scalars(stmt)
    return list(result)


async def get_approval(db: AsyncSession, approval_id: UUID) -> Approval:
    approval = await db.get(Approval, approval_id)
    if approval is None:
        raise NotFoundError("Tasdiq topilmadi")
    return approval


async def create_approval(
    db: AsyncSession,
    payload: ApprovalCreate,
    *,
    user_id: UUID,
    device_id: UUID | None = None,
) -> Approval:
    approval = Approval(
        type=payload.type,
        reference_type=payload.reference_type,
        reference_id=payload.reference_id,
        requested_by=user_id,
        request_note=payload.request_note,
        photo_url=payload.photo_url,
    )
    db.add(approval)
    await db.flush()
    return approval


async def approve(
    db: AsyncSession,
    approval_id: UUID,
    payload,
    *,
    user_id: UUID,
    device_id: UUID | None = None,
) -> Approval:
    approval = await get_approval(db, approval_id)
    if approval.status != ApprovalStatusEnum.PENDING:
        raise ConflictError(f"Tasdiq holati noto'g'ri: {approval.status.value}")

    occurred_at = datetime.now(UTC)
    event = await write_event(
        db,
        event_type="approval.approved",
        aggregate_type="approval",
        aggregate_id=approval.id,
        occurred_at=occurred_at,
        event_id=uuid.uuid4(),
        payload={
            "type": approval.type.value,
            "reference_type": approval.reference_type,
            "reference_id": str(approval.reference_id),
        },
        user_id=user_id,
        device_id=device_id,
    )

    approval.status = ApprovalStatusEnum.APPROVED
    approval.resolved_by = user_id
    approval.resolved_at = occurred_at
    approval.resolution_note = payload.resolution_note
    approval.event_id = event.id
    await db.flush()
    return approval


async def decline(
    db: AsyncSession,
    approval_id: UUID,
    payload,
    *,
    user_id: UUID,
    device_id: UUID | None = None,
) -> Approval:
    approval = await get_approval(db, approval_id)
    if approval.status != ApprovalStatusEnum.PENDING:
        raise ConflictError(f"Tasdiq holati noto'g'ri: {approval.status.value}")

    occurred_at = datetime.now(UTC)
    event = await write_event(
        db,
        event_type="approval.declined",
        aggregate_type="approval",
        aggregate_id=approval.id,
        occurred_at=occurred_at,
        event_id=uuid.uuid4(),
        payload={
            "type": approval.type.value,
            "reference_type": approval.reference_type,
            "reference_id": str(approval.reference_id),
        },
        user_id=user_id,
        device_id=device_id,
    )

    approval.status = ApprovalStatusEnum.DECLINED
    approval.resolved_by = user_id
    approval.resolved_at = occurred_at
    approval.resolution_note = payload.resolution_note
    approval.event_id = event.id
    await db.flush()
    return approval


async def get_open_tasks(db: AsyncSession) -> dict:
    """Barcha ochiq vazifalar."""
    items = []

    # 1. Pending approvals
    pending = await db.scalars(
        select(Approval).where(Approval.status == ApprovalStatusEnum.PENDING)
    )
    for a in pending:
        items.append(
            {
                "type": "approval",
                "title": f"Tasdiq: {a.type.value}",
                "reference_id": a.id,
                "created_at": a.requested_at,
                "extra": {
                    "approval_type": a.type.value,
                    "reference_type": a.reference_type,
                    "reference_id": str(a.reference_id),
                },
            }
        )

    # 2. Overdue day closings
    from app.modules.day_closings.models import DayClosing, DayClosingStatusEnum

    today = datetime.now(UTC).date()
    overdue = await db.scalars(
        select(DayClosing).where(
            DayClosing.closing_date == today,
            DayClosing.status.in_(
                [DayClosingStatusEnum.DRAFT, DayClosingStatusEnum.SUBMITTED]
            ),
        )
    )
    for dc in overdue:
        items.append(
            {
                "type": "overdue_day_closing",
                "title": "Kun yopilmagan",
                "reference_id": dc.id,
                "created_at": dc.created_at,
                "extra": {"agent_id": str(dc.agent_id)},
            }
        )

    # 3. Debts over 31 days
    from app.modules.sales.models import Debt, DebtStatusEnum

    cutoff = datetime.now(UTC) - timedelta(days=31)
    old_debts = await db.scalars(
        select(Debt).where(
            Debt.due_date < cutoff,
            Debt.status.in_([DebtStatusEnum.OPEN, DebtStatusEnum.PARTIALLY_PAID]),
        )
    )
    for d in old_debts:
        items.append(
            {
                "type": "debt_over_31",
                "title": f"31+ kunlik qarz",
                "reference_id": d.id,
                "created_at": d.created_at,
                "extra": {
                    "store_id": str(d.store_id),
                    "remaining": str(d.remaining_amount),
                },
            }
        )

    # 4. Pending loadings (waiting for agent confirmation)
    from app.modules.loadings.models import Loading, LoadingStatusEnum

    pending_loadings = await db.scalars(
        select(Loading).where(Loading.status == LoadingStatusEnum.PENDING)
    )
    for l in pending_loadings:
        items.append(
            {
                "type": "pending_loading",
                "title": f"Yuklash tasdiqlanmagan",
                "reference_id": l.id,
                "created_at": l.created_at,
                "extra": {"agent_id": str(l.agent_id)},
            }
        )

    return {"total": len(items), "items": items}