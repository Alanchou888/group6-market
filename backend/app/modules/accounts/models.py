from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import Role
from app.db.base import Base, active_status, identity_pk, nonblank, one_of, ref


class AppUser(Base):
    __tablename__ = "app_user"
    __table_args__ = (
        nonblank("user_name"),
        CheckConstraint("email = btrim(email) AND email <> ''", name="email_trimmed"),
        nonblank("password_hash"),
        active_status(),
    )

    user_id: Mapped[int] = identity_pk()
    user_name: Mapped[str] = mapped_column(String(50))
    email: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(15), server_default="Active")
    role_assignments: Mapped[list["UserRole"]] = relationship(
        lazy="selectin", cascade="all, delete-orphan", order_by="UserRole.role"
    )

    @property
    def roles(self) -> list[str]:
        return sorted(assignment.role for assignment in self.role_assignments)


Index("uq_app_user_email_lower", func.lower(AppUser.email), unique=True)


class UserRole(Base):
    __tablename__ = "user_role"
    __table_args__ = (one_of("role", *Role),)

    user_id: Mapped[int] = ref("app_user.user_id", primary_key=True)
    role: Mapped[str] = mapped_column(String(20), primary_key=True)


class AuthSession(Base):
    """Authentication infrastructure, independent from the 19 business tables."""

    __tablename__ = "auth_session"
    __table_args__ = (
        Index("ix_auth_session_user_id", "user_id"),
        Index("ix_auth_session_expires_at", "expires_at"),
    )

    token_digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = ref("app_user.user_id")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
