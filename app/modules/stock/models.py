import enum
import uuid
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class LocationTypeEnum(str, enum.Enum):
    RAW_MATERIAL = "raw_material"
    PACKAGING_MATERIAL = "packaging_material"
    FINISHED_GOODS = "finished_goods"
    AGENT_CUSTODY = "agent_custody"


class ItemTypeEnum(str, enum.Enum):
    RAW_MATERIAL = "raw_material"
    PACKAGING_MATERIAL = "packaging_material"
    PRODUCT = "product"


class MovementDirectionEnum(str, enum.Enum):
    IN = "in"
    OUT = "out"


class StockMovement(Base):
    """Har bir kirim/chiqim harakati (proyeksiya — eventlardan hosil bo'ladi)."""

    __tablename__ = "stock_movements"
    __table_args__ = (
        Index("ix_stock_movements_location", "location_type", "location_id"),
        Index("ix_stock_movements_item", "item_type", "item_id"),
        Index("ix_stock_movements_occurred", "occurred_at"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("events.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    direction: Mapped[MovementDirectionEnum] = mapped_column(
        Enum(
            MovementDirectionEnum,
            name="movement_direction_enum",
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
    )
    location_type: Mapped[LocationTypeEnum] = mapped_column(
        Enum(
            LocationTypeEnum,
            name="location_type_enum",
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
    )
    location_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    item_type: Mapped[ItemTypeEnum] = mapped_column(
        Enum(
            ItemTypeEnum,
            name="item_type_enum",
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
    )
    item_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(16, 3), nullable=False)
    reference_type: Mapped[str] = mapped_column(String(50), nullable=False)
    reference_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class StockBalance(Base):
    """Joriy qoldiq (proyeksiya — tez so'rov uchun)."""

    __tablename__ = "stock_balances"
    __table_args__ = (
        UniqueConstraint(
            "location_type",
            "location_id",
            "item_type",
            "item_id",
            name="uq_stock_balance_key",
        ),
        Index("ix_stock_balances_lookup", "location_type", "item_type", "item_id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    location_type: Mapped[LocationTypeEnum] = mapped_column(
        Enum(
            LocationTypeEnum,
            name="location_type_enum",
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
    )
    location_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    item_type: Mapped[ItemTypeEnum] = mapped_column(
        Enum(
            ItemTypeEnum,
            name="item_type_enum",
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
    )
    item_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(
        Numeric(16, 3), nullable=False, default=Decimal("0.000")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class StockCount(Base):
    """Inventarizatsiya sessiyasi."""

    __tablename__ = "stock_counts"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    location_type: Mapped[LocationTypeEnum] = mapped_column(
        Enum(
            LocationTypeEnum,
            name="location_type_enum",
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
    )
    location_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    event_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("events.id", ondelete="RESTRICT"),
        nullable=True,
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class StockCountItem(Base):
    """Inventarizatsiyada sanalgan har bir narsa."""

    __tablename__ = "stock_count_items"
    __table_args__ = (
        UniqueConstraint("stock_count_id", "item_type", "item_id", name="uq_stock_count_item"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    stock_count_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("stock_counts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    item_type: Mapped[ItemTypeEnum] = mapped_column(
        Enum(
            ItemTypeEnum,
            name="item_type_enum",
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
    )
    item_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    system_quantity: Mapped[Decimal] = mapped_column(Numeric(16, 3), nullable=False)
    counted_quantity: Mapped[Decimal] = mapped_column(Numeric(16, 3), nullable=False)
    difference: Mapped[Decimal] = mapped_column(Numeric(16, 3), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)