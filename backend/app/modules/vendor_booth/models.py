from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Index, Numeric, String, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, active_status, identity_pk, nonblank, nonnegative_amount, one_of, ref


class VendorProfile(Base):
    __tablename__ = "vendor_profile"
    __table_args__ = (nonblank("brand_name"), nonblank("phone"), active_status())

    vendor_id: Mapped[int] = identity_pk()
    user_id: Mapped[int] = ref("app_user.user_id", unique=True)
    brand_name: Mapped[str] = mapped_column(String(50))
    description: Mapped[str | None] = mapped_column(String(500))
    phone: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(15), server_default="Active")


class Booth(Base):
    __tablename__ = "booth"
    __table_args__ = (
        UniqueConstraint("market_id", "booth_no"),
        nonblank("booth_no"),
        nonnegative_amount("rental_fee"),
        one_of("status", "Open", "Closed"),
    )

    booth_id: Mapped[int] = identity_pk()
    market_id: Mapped[int] = ref("market_event.market_id")
    booth_no: Mapped[str] = mapped_column(String(20))
    area: Mapped[str | None] = mapped_column(String(50))
    rental_fee: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    status: Mapped[str] = mapped_column(String(15), server_default="Open")


class BoothApplication(Base):
    __tablename__ = "booth_application"
    __table_args__ = (
        UniqueConstraint("vendor_id", "market_id"),
        one_of("status", "Pending", "Approved", "Waitlisted", "Rejected", "Cancelled"),
    )

    application_id: Mapped[int] = identity_pk()
    vendor_id: Mapped[int] = ref("vendor_profile.vendor_id")
    market_id: Mapped[int] = ref("market_event.market_id")
    apply_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    application_note: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(20), server_default="Pending")


class BoothAssignment(Base):
    __tablename__ = "booth_assignment"
    __table_args__ = (
        one_of("status", "Active", "Cancelled"),
        Index("uq_booth_assignment_active_application", "application_id", unique=True, postgresql_where=text("status = 'Active'")),
        Index("uq_booth_assignment_active_booth", "booth_id", unique=True, postgresql_where=text("status = 'Active'")),
        Index("ix_booth_assignment_booth_id", "booth_id"),
    )

    assignment_id: Mapped[int] = identity_pk()
    application_id: Mapped[int] = ref("booth_application.application_id")
    booth_id: Mapped[int] = ref("booth.booth_id")
    assigned_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    status: Mapped[str] = mapped_column(String(15), server_default="Active")


class ProductCategory(Base):
    __tablename__ = "product_category"
    __table_args__ = (nonblank("category_name"),)

    category_id: Mapped[int] = identity_pk()
    category_name: Mapped[str] = mapped_column(String(50), unique=True)


class Product(Base):
    __tablename__ = "product"
    __table_args__ = (nonblank("product_name"), nonnegative_amount("base_price"), active_status())

    product_id: Mapped[int] = identity_pk()
    vendor_id: Mapped[int] = ref("vendor_profile.vendor_id")
    category_id: Mapped[int] = ref("product_category.category_id")
    product_name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(String(500))
    base_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    status: Mapped[str] = mapped_column(String(15), server_default="Active")
