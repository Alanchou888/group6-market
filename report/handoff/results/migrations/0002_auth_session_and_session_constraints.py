"""Persist revocable login sessions and complete the operating-session constraints."""

from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "auth_session",
        sa.Column("token_digest", sa.String(64), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("token_digest", name=op.f("pk_auth_session")),
        sa.ForeignKeyConstraint(
            ["user_id"], ["app_user.user_id"], name=op.f("fk_auth_session_user_id_app_user"),
            ondelete="RESTRICT", onupdate="RESTRICT",
        ),
    )
    op.create_index("ix_auth_session_user_id", "auth_session", ["user_id"])
    op.create_index("ix_auth_session_expires_at", "auth_session", ["expires_at"])
    op.create_unique_constraint(
        op.f("uq_event_session_market_id_session_date_start_time"),
        "event_session",
        ["market_id", "session_date", "start_time"],
    )
    op.create_check_constraint(op.f("ck_event_session_civil_time"), "event_session", "end_time < TIME '24:00'")
    op.drop_index("ix_event_session_market_date", table_name="event_session")


def downgrade() -> None:
    op.create_index("ix_event_session_market_date", "event_session", ["market_id", "session_date"])
    op.drop_constraint(op.f("ck_event_session_civil_time"), "event_session", type_="check")
    op.drop_constraint(op.f("uq_event_session_market_id_session_date_start_time"), "event_session", type_="unique")
    op.drop_table("auth_session")
