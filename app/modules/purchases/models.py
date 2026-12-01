import enum
import uuid
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    DateTime,
    Enum,
    ForeignKey,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class PurchaseTypeEnum(str, enum.Enum):
    RAW_MATERIAL = "raw_material"
    PACKAGING_MATERIAL = "packaging_material"


class PaymentTypeEnum(str, enum.Enum):
    CASH = "cash"
    TRANSFER = "transfer"
    DEBT = "debt"


class Purchase(Base):
    __tablename__ = "purchases"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    type: Mapped[PurchaseTypeEnum] = mapped_column(
        Enum(
            PurchaseTypeEnum,
            name="purchase_type_enum",
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
        index=True,
    )
    supplier_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("suppliers.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    raw_material_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("raw_materials.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    packaging_material_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("packaging_materials.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    road_expense: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00")
    )
    landed_cost: Mapped[Decimal] = mapped_column(
        Numeric(14, 4), nullable=False, default=Decimal("0.0000")
    )
    payment_type: Mapped[PaymentTypeEnum] = mapped_column(
        Enum(
            PaymentTypeEnum,
            name="payment_type_enum",
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
    )
    paid_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    debt_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    receipt_image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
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