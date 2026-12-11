from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, Index, Numeric, String, UniqueConstraint, Uuid, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, identity_pk, nonnegative_amount, one_of, ref


class Inventory(Base):
    __tablename__ = "inventory"
    __table_args__ = (
        CheckConstraint("stocked_qty >= 0", name="stocked_nonnegative"),
        CheckConstraint("remaining_qty BETWEEN 0 AND stocked_qty", name="remaining_range"),
        nonnegative_amount("selling_price"),
        one_of("status", "OnSale", "OffSale"),
    )

    assignment_id: Mapped[int] = ref("booth_assignment.assignment_id", primary_key=True)
    product_id: Mapped[int] = ref("product.product_id", primary_key=True)
    stocked_qty: Mapped[int]
    remaining_qty: Mapped[int]
    selling_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    status: Mapped[str] = mapped_column(String(15), server_default="OnSale")


class CustomerOrder(Base):
    __tablename__ = "customer_order"
    __table_args__ = (
        UniqueConstraint("user_id", "request_token"),
        one_of("status", "Pending", "Completed", "Cancelled"),
        CheckConstraint(
            "(status = 'Completed') = (completed_time IS NOT NULL) AND "
            "(status = 'Cancelled') = (cancelled_time IS NOT NULL)",
            name="state_timestamps",
        ),
        CheckConstraint(
            "(completed_time IS NULL OR completed_time >= order_time) AND "
            "(cancelled_time IS NULL OR cancelled_time >= order_time)",
            name="timestamp_order",
        ),
        nonnegative_amount("total_amount"),
        Index("ix_customer_order_assignment_time", "assignment_id", "order_time"),
        Index("ix_customer_order_user_history", "user_id", text("order_time DESC"), text("order_id DESC")),
    )

    order_id: Mapped[int] = identity_pk()
    user_id: Mapped[int] = ref("app_user.user_id")
    assignment_id: Mapped[int] = ref("booth_assignment.assignment_id")
    order_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(15), server_default="Pending")
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    request_token: Mapped[UUID] = mapped_column(Uuid)


class OrderItem(Base):
    __tablename__ = "order_item"
    __table_args__ = (
        nonnegative_amount("unit_price"),
        CheckConstraint("qty > 0", name="qty_positive"),
    )

    order_id: Mapped[int] = ref("customer_order.order_id", primary_key=True)
    product_id: Mapped[int] = ref("product.product_id", primary_key=True)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    qty: Mapped[int]
