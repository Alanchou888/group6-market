from datetime import date, datetime, time

from sqlalchemy import CheckConstraint, DateTime, Index, String, UniqueConstraint, func, literal_column, text
from sqlalchemy.dialects.postgresql import ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import MarketStatus
from app.db.base import Base, identity_pk, nonblank, one_of, ref
from app.modules.venues.models import Venue


class MarketEvent(Base):
    __tablename__ = "market_event"
    __table_args__ = (
        nonblank("market_name"),
        CheckConstraint("start_date <= end_date", name="date_order"),
        CheckConstraint("application_start <= application_end", name="application_order"),
        one_of("status", *MarketStatus),
        ExcludeConstraint(
            ("venue_id", "="),
            (func.daterange(literal_column("start_date"), literal_column("end_date"), literal_column("'[]'")), "&&"),
            where=text("status <> 'Cancelled'"),
            name="ex_market_event_venue_dates",
        ),
        Index("ix_market_event_venue_id", "venue_id"),
    )

    market_id: Mapped[int] = identity_pk()
    venue_id: Mapped[int] = ref("venue.venue_id")
    market_name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(String(1000))
    start_date: Mapped[date]
    end_date: Mapped[date]
    application_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    application_end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20), server_default="Planning")
    venue: Mapped[Venue] = relationship()


class EventSession(Base):
    __tablename__ = "event_session"
    __table_args__ = (
        CheckConstraint("start_time < end_time", name="time_order"),
        CheckConstraint("end_time < TIME '24:00'", name="civil_time"),
        UniqueConstraint("market_id", "session_date", "start_time"),
        ExcludeConstraint(
            ("market_id", "="),
            (func.tsrange(
                literal_column("session_date + start_time"),
                literal_column("session_date + end_time"),
                literal_column("'[)'"),
            ), "&&"),
            name="ex_event_session_market_time",
        ),
    )

    session_id: Mapped[int] = identity_pk()
    market_id: Mapped[int] = ref("market_event.market_id")
    session_date: Mapped[date]
    start_time: Mapped[time]
    end_time: Mapped[time]
