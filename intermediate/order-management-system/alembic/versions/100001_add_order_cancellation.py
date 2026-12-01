"""Add nullable cancellation audit data without rebuilding the orders table."""

import sqlalchemy as sa
from alembic import op

revision = "100001"
down_revision = "090001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("orders", sa.Column("cancelled_at", sa.DateTime(timezone=True)))
    op.add_column("orders", sa.Column("cancelled_by_user_id", sa.Uuid()))
    # Inline CHECK works on SQLite and PostgreSQL and preserves referencing rows.
    op.execute(
        "ALTER TABLE orders ADD COLUMN cancellation_reason VARCHAR(500) "
        "CONSTRAINT ck_orders_cancellation_audit CHECK ("
        "(cancelled_at IS NULL AND cancelled_by_user_id IS NULL "
        "AND cancellation_reason IS NULL) OR "
        "(status = 'cancelled' AND cancelled_at IS NOT NULL "
        "AND cancelled_by_user_id IS NOT NULL AND cancelled_by_user_id = user_id "
        "AND cancellation_reason IS NOT NULL "
        "AND length(cancellation_reason) BETWEEN 5 AND 500))"
    )


def downgrade() -> None:
    op.drop_column("orders", "cancellation_reason")
    op.drop_column("orders", "cancelled_by_user_id")
    op.drop_column("orders", "cancelled_at")
