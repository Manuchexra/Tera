import enum
import uuid
from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, DateTime, Enum, Integer, Numeric, String, func
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class PackagingTypeEnum(str, enum.Enum):
    PAKET = "paket"
    ETIKET = "etiket"
    SKOTCH = "skotch"
    KAROBKA = "karobka"
    BOSHQA = "boshqa"


class PackagingMaterial(Base):
    __tablename__ = "packaging_materials"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200), unique=True, nullable=False, index=True)
    type: Mapped[PackagingTypeEnum] = mapped_column(
        Enum(
            PackagingTypeEnum,
            name="packaging_type_enum",
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
        default=PackagingTypeEnum.PAKET,
        index=True,
    )
    unit_price: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    min_stock: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    description: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )