from decimal import Decimal

from sqlalchemy import CheckConstraint, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, active_status, identity_pk, nonblank, nonnegative_amount, ref


class Sponsor(Base):
    __tablename__ = "sponsor"
    __table_args__ = (nonblank("sponsor_name"), active_status())

    sponsor_id: Mapped[int] = identity_pk()
    sponsor_name: Mapped[str] = mapped_column(String(100))
    contact_name: Mapped[str | None] = mapped_column(String(50))
    phone: Mapped[str | None] = mapped_column(String(20))
    email: Mapped[str | None] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(15), server_default="Active")


class EventSponsor(Base):
    __tablename__ = "event_sponsor"
    __table_args__ = (
        nonnegative_amount("sponsor_amount"),
        CheckConstraint(
            "sponsor_amount > 0 OR coalesce(sponsor_content ~ '[^[:space:]]', false)",
            name="has_contribution",
        ),
    )

    market_id: Mapped[int] = ref("market_event.market_id", primary_key=True)
    sponsor_id: Mapped[int] = ref("sponsor.sponsor_id", primary_key=True)
    sponsor_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), server_default="0")
    sponsor_content: Mapped[str | None] = mapped_column(String(500))


class StaffAssignment(Base):
    __tablename__ = "staff_assignment"
    __table_args__ = (nonblank("duty"),)

    market_id: Mapped[int] = ref("market_event.market_id", primary_key=True)
    user_id: Mapped[int] = ref("app_user.user_id", primary_key=True)
    duty: Mapped[str] = mapped_column(String(100))


class Equipment(Base):
    __tablename__ = "equipment"
    __table_args__ = (
        nonblank("equipment_name"),
        CheckConstraint("total_qty >= 0", name="total_nonnegative"),
        active_status(),
    )

    equipment_id: Mapped[int] = identity_pk()
    equipment_name: Mapped[str] = mapped_column(String(100))
    total_qty: Mapped[int]
    status: Mapped[str] = mapped_column(String(15), server_default="Active")


class EventEquipment(Base):
    __tablename__ = "event_equipment"
    __table_args__ = (CheckConstraint("qty > 0", name="qty_positive"),)

    market_id: Mapped[int] = ref("market_event.market_id", primary_key=True)
    equipment_id: Mapped[int] = ref("equipment.equipment_id", primary_key=True)
    qty: Mapped[int]
