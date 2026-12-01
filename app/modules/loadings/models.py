import enum
import uuid
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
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


class LoadingStatusEnum(str, enum.Enum):
    PENDING = "pending"      # omborchi yaratdi, agent tasdiqlashi kutilmoqda
    ACCEPTED = "accepted"    # agent tasdiqladi
    CANCELLED = "cancelled"  # bekor qilindi


class LoadingConfirmationTypeEnum(str, enum.Enum):
    AGENT = "agent"           # agent o'z qurilmasidan tasdiqladi
    REMOTE = "remote"         # masofadan tasdiq (egasi yoki boshqa jamoa a'zosi)


class Loading(Base):
    __tablename__ = "loadings"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    agent_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    status: Mapped[LoadingStatusEnum] = mapped_column(
        Enum(
            LoadingStatusEnum,
            name="loading_status_enum",
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
        default=LoadingStatusEnum.PENDING,
        index=True,
    )
    confirmation_type: Mapped[LoadingConfirmationTypeEnum | None] = mapped_column(
        Enum(
            LoadingConfirmationTypeEnum,
            name="loading_confirmation_type_enum",
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=True,
    )
    total_items: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00")
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    photo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_by: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    accepted_by: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    event_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("events.id", ondelete="RESTRICT"),
        nullable=True,
    )
    accept_event_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("events.id", ondelete="RESTRICT"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    gps_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    gps_lng: Mapped[float | None] = mapped_column(Float, nullable=True)


class LoadingItem(Base):
    __tablename__ = "loading_items"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    loading_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("loadings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    product_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("products.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    total_price: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)