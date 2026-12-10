"""Add public contact and data deletion request queue.

Revision ID: 0004_public_privacy_requests
Revises: 0003_industry_neutral_workspace
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0004_public_privacy_requests"
down_revision: str | None = "0003_industry_neutral_workspace"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "public_privacy_requests",
        sa.Column("request_type", sa.String(length=24), nullable=False),
        sa.Column("full_name", sa.String(length=150), nullable=True),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("organization_name", sa.String(length=200), nullable=True),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("confirmation_code", sa.String(length=48), nullable=False),
        sa.Column("tracking_key_hash", sa.String(length=64), nullable=False),
        sa.Column("meta_subject_hash", sa.String(length=64), nullable=True),
        sa.Column("public_note", sa.String(length=500), nullable=True),
        sa.Column("internal_note", sa.Text(), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "request_type IN ('contact','data_deletion')",
            name=op.f("ck_public_privacy_requests_public_privacy_request_type_valid"),
        ),
        sa.CheckConstraint(
            "status IN ('pending','verifying','in_progress','completed','unable_to_complete')",
            name=op.f("ck_public_privacy_requests_public_privacy_request_status_valid"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_public_privacy_requests")),
        sa.UniqueConstraint("confirmation_code", name="uq_public_privacy_confirmation_code"),
        sa.UniqueConstraint("meta_subject_hash", name="uq_public_privacy_meta_subject_hash"),
    )
    op.create_index("ix_public_privacy_requests_email", "public_privacy_requests", ["email"])
    op.create_index(
        "ix_public_privacy_requests_status_created",
        "public_privacy_requests",
        ["status", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_public_privacy_requests_status_created", table_name="public_privacy_requests")
    op.drop_index("ix_public_privacy_requests_email", table_name="public_privacy_requests")
    op.drop_table("public_privacy_requests")
