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
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class BatchStatusEnum(str, enum.Enum):
    DRAFT = "draft"
    POSTED = "posted"


class ProductionBatch(Base):
    __tablename__ = "production_batches"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    batch_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    raw_material_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("raw_materials.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    input_weight_kg: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    waste_weight_kg: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), nullable=False, default=Decimal("0.000")
    )
    total_output_weight_kg: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    shortfall_kg: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    shortfall_percent: Mapped[Decimal] = mapped_column(Numeric(7, 4), nullable=False)
    workers: Mapped[str | None] = mapped_column(String(500), nullable=True)
    work_duration_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_labor_cost: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00")
    )
    labor_cost_per_unit: Mapped[Decimal] = mapped_column(
        Numeric(14, 4), nullable=False, default=Decimal("0.0000")
    )
    status: Mapped[BatchStatusEnum] = mapped_column(
        Enum(
            BatchStatusEnum,
            name="batch_status_enum",
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
        default=BatchStatusEnum.POSTED,
    )
    event_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("events.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
        index=True,
    )
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ProductionBatchItem(Base):
    """Bitta partiyadan chiqqan har bir tovar (50 g, 100 g va h.k.)."""

    __tablename__ = "production_batch_items"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    batch_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("production_batches.id", ondelete="CASCADE"),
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
    weight_per_unit_grams: Mapped[int] = mapped_column(Integer, nullable=False)
    total_weight_grams: Mapped[int] = mapped_column(Integer, nullable=False)

    raw_material_cost: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    packaging_cost: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    labor_cost: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    total_cost: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)

    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)


class BatchMaterialUsage(Base):
    """Partiyada ishlatilgan qadoq materiallari."""

    __tablename__ = "batch_material_usages"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    batch_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("production_batches.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    packaging_material_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("packaging_materials.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    total_cost: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)