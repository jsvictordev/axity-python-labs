"""SQLAlchemy mappings for users, orders and historical item snapshots."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Uuid,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base, UTCDateTime, utc_now
from .exceptions import InvalidOrderStateError, ValidationError

MIN_CANCELLATION_REASON_LENGTH = 5
MAX_CANCELLATION_REASON_LENGTH = 500

CENT = Decimal("0.01")
ZERO = Decimal("0.00")


class OrderStatus(StrEnum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    PROCESSING = "processing"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class User(Base):
    __tablename__ = "users"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    email: Mapped[str] = mapped_column(String(254), nullable=False, unique=True)
    password_hash: Mapped[str | None] = mapped_column(String(255))
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=true()
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), default=utc_now, onupdate=utc_now
    )

    orders: Mapped[list[Order]] = relationship(
        back_populates="user", passive_deletes="all"
    )


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint("currency IN ('MXN', 'USD', 'EUR')", name="currency"),
        CheckConstraint(
            "(cancelled_at IS NULL AND cancelled_by_user_id IS NULL "
            "AND cancellation_reason IS NULL) OR "
            "(status = 'cancelled' AND cancelled_at IS NOT NULL "
            "AND cancelled_by_user_id IS NOT NULL AND cancelled_by_user_id = user_id "
            "AND cancellation_reason IS NOT NULL "
            "AND length(cancellation_reason) BETWEEN 5 AND 500)",
            name="cancellation_audit",
        ),
        Index("ix_orders_user_created", "user_id", "created_at", "id"),
        Index("ix_orders_status_created", "status", "created_at", "id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    order_number: Mapped[str] = mapped_column(String(64), unique=True)
    status: Mapped[OrderStatus] = mapped_column(
        Enum(
            OrderStatus,
            values_callable=lambda statuses: [s.value for s in statuses],
            native_enum=False,
            create_constraint=True,
            validate_strings=True,
            name="status",
        ),
        default=OrderStatus.PENDING,
        server_default=OrderStatus.PENDING.value,
    )
    currency: Mapped[str] = mapped_column(
        String(3), default="MXN", server_default="MXN"
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), default=utc_now, onupdate=utc_now
    )

    cancelled_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    cancellation_reason: Mapped[str | None] = mapped_column(String(500))
    cancelled_by_user_id: Mapped[UUID | None] = mapped_column(Uuid)

    user: Mapped[User] = relationship(back_populates="orders")
    items: Mapped[list[OrderItem]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by=lambda: (OrderItem.created_at, OrderItem.id),
    )

    def cancel(self, reason: str, now: datetime) -> None:
        reason = reason.strip()
        if (
            not MIN_CANCELLATION_REASON_LENGTH
            <= len(reason)
            <= MAX_CANCELLATION_REASON_LENGTH
        ):
            raise ValidationError(
                "Cancellation reason must contain 5 to 500 characters."
            )
        if "\x00" in reason:
            raise ValidationError("Cancellation reason cannot contain NUL characters.")
        if self.status is OrderStatus.CANCELLED:
            if self.cancelled_at is None:
                raise InvalidOrderStateError(
                    "Historical cancellation has no audit data."
                )
            if self.cancellation_reason != reason:
                raise InvalidOrderStateError(
                    "Order is already cancelled with a different reason."
                )
            return
        if self.status not in (OrderStatus.PENDING, OrderStatus.CONFIRMED):
            raise InvalidOrderStateError(
                "Order cannot be cancelled in its current state."
            )
        self.status = OrderStatus.CANCELLED
        self.cancelled_at = self.updated_at = now
        self.cancellation_reason = reason
        self.cancelled_by_user_id = self.user_id

    @property
    def subtotal(self) -> Decimal:
        return sum((item.subtotal for item in self.items), ZERO)

    @property
    def total(self) -> Decimal:
        return self.subtotal

    @property
    def total_units(self) -> int:
        return sum(item.quantity for item in self.items)


class OrderItem(Base):
    __tablename__ = "order_items"
    __table_args__ = (
        CheckConstraint("quantity BETWEEN 1 AND 2147483647", name="quantity"),
        CheckConstraint(
            "unit_price >= 0 AND unit_price <= 9999999999.99", name="price"
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    order_id: Mapped[UUID] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"),
        index=True,
    )
    product_id: Mapped[str] = mapped_column(String(64))
    product_name: Mapped[str] = mapped_column(String(200))
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now)

    order: Mapped[Order] = relationship(back_populates="items")

    @property
    def subtotal(self) -> Decimal:
        return self.unit_price * self.quantity
