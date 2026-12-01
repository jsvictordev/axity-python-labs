"""Add an optional password hash for HTTP accounts."""

import sqlalchemy as sa
from alembic import op

revision = "090001"
down_revision = "080001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("password_hash", sa.String(255), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "password_hash")
