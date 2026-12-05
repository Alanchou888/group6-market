from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, active_status, identity_pk, nonblank


class Venue(Base):
    __tablename__ = "venue"
    __table_args__ = (nonblank("venue_name"), nonblank("address"), active_status())

    venue_id: Mapped[int] = identity_pk()
    venue_name: Mapped[str] = mapped_column(String(100))
    postal_code: Mapped[str | None] = mapped_column(String(6))
    address: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(15), server_default="Active")
