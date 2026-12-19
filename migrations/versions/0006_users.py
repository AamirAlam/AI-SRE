"""Add users table for email-based registration and session scoping."""

import sqlalchemy as sa
from alembic import op

revision = "0006_users"
down_revision = "0005_app_ingest_key"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("org", sa.String(63), nullable=False),
        sa.Column("password_hash", sa.String(128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("uq_users_email", "users", ["email"], unique=True)
    op.create_index("uq_users_org", "users", ["org"], unique=True)


def downgrade() -> None:
    op.drop_index("uq_users_org", table_name="users")
    op.drop_index("uq_users_email", table_name="users")
    op.drop_table("users")
