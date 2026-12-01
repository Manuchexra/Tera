import enum
import uuid
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class ReturnStatusEnum(str, enum.Enum):
    DECLARED = "declared"      # agent e'lon qildi, omborchi tekshiruvi kutilmoqda
    ACCEPTED = "accepted"      # omborchi qabul qildi, qarz yopildi
    WRITTEN_OFF = "written_off"  # hisobdan chiqarildi
    REJECTED = "rejected"      # rad etildi


class ReturnReasonEnum(str, enum.Enum):
    SLOW_SELLING = "slow_selling"
    NOT_SOLD = "not_sold"
    EXPIRED = "expired"
    DAMAGED = "damaged"
    QUALITY = "quality"


class ReturnConditionEnum(str, enum.Enum):
    SELLABLE = "sellable"        # qayta sotish mumkin
    DAMAGED = "damaged"          # shikastlangan
    EXPIRED = "expired"          # muddati o'tgan
    WRITE_OFF = "write_off"      # hisobdan chiqarish


class Return(Base):
    __tablename__ = "returns"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    store_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("stores.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    sale_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("sales.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    agent_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    status: Mapped[ReturnStatusEnum] = mapped_column(
        Enum(
            ReturnStatusEnum,
            name="return_status_enum",
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
        default=ReturnStatusEnum.DECLARED,
        index=True,
    )
    total_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    total_value: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    debt_reduced: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00")
    )
    is_linked: Mapped[bool] = mapped_column(default=False, nullable=False, index=True)
    declared_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    accepted_by: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    event_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("events.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
        index=True,
    )
    accept_event_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("events.id", ondelete="RESTRICT"),
        nullable=True,
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    photo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ReturnItem(Base):
    __tablename__ = "return_items"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    return_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("returns.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    product_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("products.id", ondelete="RESTRICT"),
        nullable=False,
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    total_value: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    reason: Mapped[ReturnReasonEnum] = mapped_column(
        Enum(
            ReturnReasonEnum,
            name="return_reason_enum",
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
    )
    condition: Mapped[ReturnConditionEnum] = mapped_column(
        Enum(
            ReturnConditionEnum,
            name="return_condition_enum",
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
        default=ReturnConditionEnum.SELLABLE,
    )
    counted_quantity: Mapped[int | None] = mapped_column(Integer, nullable=True)