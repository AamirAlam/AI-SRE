"""Create the durable intake schema."""

import sqlalchemy as sa
from alembic import op

revision = "0001_intake"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "incidents",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("org", sa.String(63), nullable=False),
        sa.Column("service", sa.String(63), nullable=False),
        sa.Column("environment", sa.String(63), nullable=False),
        sa.Column("alertname", sa.String(128), nullable=False),
        sa.Column("fingerprint", sa.String(64)),
        sa.Column("alert_identity", sa.String(133), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("stage", sa.String(32), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("occurrences", sa.Integer(), nullable=False),
        sa.Column("first_occurrence_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_occurrence_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True)),
        sa.Column("previous_incident_id", sa.Uuid(), sa.ForeignKey("incidents.id")),
    )
    alert_scope = ["org", "service", "environment", "alert_identity"]
    op.create_index(
        "uq_incidents_open_alert",
        "incidents",
        alert_scope,
        unique=True,
        postgresql_where=sa.text("closed_at IS NULL"),
    )
    op.create_index(
        "ix_incidents_alert_history",
        "incidents",
        [*alert_scope, sa.text("created_at DESC")],
    )
    op.create_table(
        "jobs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "incident_id",
            sa.Uuid(),
            sa.ForeignKey("incidents.id"),
            nullable=False,
            unique=True,
        ),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "intake_requests",
        sa.Column("org", sa.String(63), primary_key=True),
        sa.Column("source", sa.String(32), primary_key=True),
        sa.Column("request_key", sa.String(128), primary_key=True),
        sa.Column("payload_digest", sa.String(64), nullable=False),
        sa.Column(
            "incident_id", sa.Uuid(), sa.ForeignKey("incidents.id"), nullable=False
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_intake_requests_expires_at", "intake_requests", ["expires_at"])


def downgrade() -> None:
    op.drop_table("intake_requests")
    op.drop_table("jobs")
    op.drop_table("incidents")
