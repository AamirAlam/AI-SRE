"""Add monitored_apps and deploy_events tables for live app registration."""

import sqlalchemy as sa
from alembic import op

revision = "0004_app_registry"
down_revision = "0003_model_attempts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "monitored_apps",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("org", sa.String(63), nullable=False),
        sa.Column("service", sa.String(63), nullable=False),
        sa.Column("environment", sa.String(63), nullable=False),
        sa.Column("health_url", sa.String(512)),
        sa.Column("prometheus_url", sa.String(512)),
        sa.Column("loki_url", sa.String(512)),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "uq_monitored_apps_scope",
        "monitored_apps",
        ["org", "service", "environment"],
        unique=True,
    )

    op.create_table(
        "deploy_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("org", sa.String(63), nullable=False),
        sa.Column("service", sa.String(63), nullable=False),
        sa.Column("environment", sa.String(63), nullable=False),
        sa.Column("version", sa.String(128), nullable=False),
        sa.Column("commit_sha", sa.String(64)),
        sa.Column("deployed_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_deploy_events_scope_time",
        "deploy_events",
        ["org", "service", "environment", sa.text("deployed_at DESC")],
    )


def downgrade() -> None:
    op.drop_index("ix_deploy_events_scope_time", table_name="deploy_events")
    op.drop_table("deploy_events")
    op.drop_index("uq_monitored_apps_scope", table_name="monitored_apps")
    op.drop_table("monitored_apps")
