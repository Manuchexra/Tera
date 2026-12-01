import enum
import uuid
from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class NotificationTypeEnum(str, enum.Enum):
    INFO = "info"
    WARNING = "warning"
    ACTION_REQUIRED = "action_required"
    REMINDER = "reminder"


class NotificationCategoryEnum(str, enum.Enum):
    APPROVAL = "approval"
    DEBT = "debt"
    STOCK = "stock"
    DAY_CLOSING = "day_closing"
    CORRECTION = "correction"
    PRICE = "price"
    RETURN = "return"
    SYNC = "sync"
    SYSTEM = "system"


class NotificationStatusEnum(str, enum.Enum):
    UNREAD = "unread"
    READ = "read"
    ACTIONED = "actioned"


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    type: Mapped[NotificationTypeEnum] = mapped_column(
        Enum(
            NotificationTypeEnum,
            name="notification_type_enum",
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
        default=NotificationTypeEnum.INFO,
        index=True,
    )
    category: Mapped[NotificationCategoryEnum] = mapped_column(
        Enum(
            NotificationCategoryEnum,
            name="notification_category_enum",
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
        index=True,
    )
    status: Mapped[NotificationStatusEnum] = mapped_column(
        Enum(
            NotificationStatusEnum,
            name="notification_status_enum",
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
        default=NotificationStatusEnum.UNREAD,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    reference_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    reference_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    action_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    extra_data: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    is_push_sent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    push_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)