"""Index customer history using the verified query order."""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index("ix_customer_order_user_history", "customer_order", ["user_id", sa.text("order_time DESC"), sa.text("order_id DESC")])


def downgrade():
    op.drop_index("ix_customer_order_user_history", table_name="customer_order")
