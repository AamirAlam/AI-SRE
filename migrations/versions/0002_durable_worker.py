"""Add durable job leases, checkpoints, and an ordered incident timeline."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0002_durable_worker"
down_revision = "0001_intake"
branch_labels = None
depends_on = None


def upgrade() -> None:
    clock = sa.func.clock_timestamp()
    op.add_column(
        "jobs",
        sa.Column(
            "available_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=clock,
        ),
    )
    op.execute("UPDATE jobs SET available_at = created_at")
    op.add_column(
        "jobs", sa.Column("attempt", sa.Integer(), nullable=False, server_default="0")
    )
    op.add_column("jobs", sa.Column("owner", sa.Uuid()))
    for name in (
        "lease_until",
        "heartbeat_at",
        "first_claimed_at",
        "deadline",
        "finished_at",
    ):
        op.add_column("jobs", sa.Column(name, sa.DateTime(timezone=True)))
    for name in ("checkpoint", "report"):
        op.add_column("jobs", sa.Column(name, JSONB()))
    op.create_index("ix_jobs_available", "jobs", ["status", "available_at"])
    events = op.create_table(
        "incident_events",
        sa.Column(
            "incident_id", sa.Uuid(), sa.ForeignKey("incidents.id"), primary_key=True
        ),
        sa.Column("seq", sa.Integer(), primary_key=True),
        sa.Column("event_id", sa.Uuid(), nullable=False, unique=True),
        sa.Column("event_type", sa.String(32), nullable=False),
        sa.Column("actor", sa.String(32), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("schema_version", sa.Integer(), nullable=False),
        sa.Column("data", JSONB(), nullable=False),
    )
    op.execute(
        events.insert().from_select(
            list(events.c.keys()),
            sa.select(
                sa.column("id"),
                sa.literal(1),
                sa.func.gen_random_uuid(),
                sa.literal("incident_accepted"),
                sa.literal("alertmanager"),
                sa.column("first_occurrence_at"),
                clock,
                sa.literal(1),
                sa.literal_column("""'{"backfilled": true}'::jsonb"""),
            ).select_from(sa.table("incidents")),
        )
    )


def downgrade() -> None:
    op.drop_table("incident_events")
    op.drop_index("ix_jobs_available", table_name="jobs")
    for name in (
        "report",
        "checkpoint",
        "finished_at",
        "deadline",
        "first_claimed_at",
        "heartbeat_at",
        "lease_until",
        "owner",
        "attempt",
        "available_at",
    ):
        op.drop_column("jobs", name)
