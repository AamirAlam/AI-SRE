"""Persist model reservations and settled usage."""

import sqlalchemy as sa
from alembic import op

revision = "0003_model_attempts"
down_revision = "0002_durable_worker"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "model_attempts",
        sa.Column("job_id", sa.Uuid(), sa.ForeignKey("jobs.id"), primary_key=True),
        sa.Column("attempt", sa.Integer, primary_key=True),
        sa.Column(
            "incident_id",
            sa.Uuid(),
            sa.ForeignKey("incidents.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("org", sa.String(63), nullable=False),
        sa.Column("adapter", sa.String(32), nullable=False),
        sa.Column("model", sa.String(100), nullable=False),
        sa.Column("prompt_version", sa.String(64), nullable=False),
        sa.Column("price_version", sa.String(64), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("retry_at", sa.DateTime(timezone=True)),
        sa.Column("outcome", sa.String(32), nullable=False),
        sa.Column("request_id", sa.String(100)),
        sa.Column("reserved_tokens", sa.Integer, nullable=False),
        sa.Column("reserved_microdollars", sa.Numeric(24, 9), nullable=False),
        sa.Column("input_tokens", sa.Integer),
        sa.Column("output_tokens", sa.Integer),
        sa.Column("cache_read_tokens", sa.Integer),
        sa.Column("cache_creation_tokens", sa.Integer),
        sa.Column("actual_microdollars", sa.Numeric(24, 9)),
    )
    op.create_index(
        "ix_model_attempts_org_started", "model_attempts", ["org", "started_at"]
    )


def downgrade() -> None:
    op.drop_table("model_attempts")
