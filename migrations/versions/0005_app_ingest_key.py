"""Add per-app ingest_key_hash to monitored_apps."""

import sqlalchemy as sa
from alembic import op

revision = "0005_app_ingest_key"
down_revision = "0004_app_registry"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "monitored_apps",
        sa.Column("ingest_key_hash", sa.String(64), nullable=True),
    )
    op.create_index(
        "uq_monitored_apps_ingest_key",
        "monitored_apps",
        ["ingest_key_hash"],
        unique=True,
        postgresql_where=sa.text("ingest_key_hash IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_monitored_apps_ingest_key", table_name="monitored_apps")
    op.drop_column("monitored_apps", "ingest_key_hash")
