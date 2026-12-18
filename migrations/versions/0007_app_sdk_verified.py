"""Add sdk_verified_at column to monitored_apps for strict integration verification."""

import sqlalchemy as sa
from alembic import op

revision = "0007_app_sdk_verified"
down_revision = "0006_users"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "monitored_apps",
        sa.Column("sdk_verified_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("monitored_apps", "sdk_verified_at")
