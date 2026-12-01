import enum
import uuid
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class DayClosingStatusEnum(str, enum.Enum):
    DRAFT = "draft"           # agent to'ldirmoqda
    SUBMITTED = "submitted"   # agent topshirdi, hisobchi kutilmoqda
    RECEIVED = "received"     # hisobchi qabul qildi
    FINALIZED = "finalized"   # owner yakunladi


class DayClosing(Base):
    __tablename__ = "day_closings"
    __table_args__ = (
        UniqueConstraint("agent_id", "closing_date", name="uq_day_closing_agent_date"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    agent_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    closing_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    status: Mapped[DayClosingStatusEnum] = mapped_column(
        Enum(
            DayClosingStatusEnum,
            name="day_closing_status_enum",
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
        default=DayClosingStatusEnum.DRAFT,
        index=True,
    )

    # Cash
    expected_cash: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    counted_cash: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    cash_difference: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)

    # Road expense
    road_expense: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"))

    # Notes
    cash_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    general_note: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Timestamps
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    received_by: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    finalized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finalized_by: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )

    event_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("events.id", ondelete="RESTRICT"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class DayClosingItem(Base):
    """Tovar balansi: har bir tovar bo'yicha kun boshi/oxiri, sotilgan, qaytgan."""

    __tablename__ = "day_closing_items"
    __table_args__ = (
        UniqueConstraint("day_closing_id", "product_id", name="uq_day_closing_item_product"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    day_closing_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("day_closings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    product_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("products.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    opening_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    loaded_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    returned_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sold_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    closing_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    counted_quantity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    difference: Mapped[int] = mapped_column(Integer, nullable=False, default=0)