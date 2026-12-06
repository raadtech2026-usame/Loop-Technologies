"""Add industry-neutral workspace profiles and records.

Revision ID: 0003_industry_neutral_workspace
Revises: 0002_postgresql_rls
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0003_industry_neutral_workspace"
down_revision: str | None = "0002_postgresql_rls"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.add_column("organizations", sa.Column("industry", sa.String(80), nullable=True))
    op.add_column("organizations", sa.Column("workspace_profile", JSON_TYPE, nullable=True))
    # Existing tenants all used the healthcare product, including those whose
    # legacy facility_type was `other`; preserve their vertical modules.
    op.execute("UPDATE organizations SET industry = 'healthcare' WHERE industry IS NULL")
    op.execute(
        "UPDATE organizations SET workspace_profile = "
        "'{\"modules\":[\"contacts\",\"work_items\",\"messaging\",\"reports\",\"healthcare\"],"
        "\"labels\":{\"contact\":\"Patient\",\"contacts\":\"Patients\","
        "\"work_item\":\"Appointment\",\"work_items\":\"Appointments\"}}' "
        "WHERE workspace_profile IS NULL"
    )
    with op.batch_alter_table("organizations") as batch_op:
        batch_op.alter_column("industry", nullable=False)
        batch_op.alter_column("workspace_profile", nullable=False)

    with op.batch_alter_table("organization_memberships") as batch_op:
        batch_op.drop_constraint(
            op.f("ck_organization_memberships_membership_role_valid"),
            type_="check",
        )
        batch_op.create_check_constraint(
            op.f("ck_organization_memberships_membership_role_valid"),
            "role IN ('org_owner','org_admin','doctor','dentist','receptionist','nurse','staff',"
            "'manager','operator','member')",
        )

    op.create_table(
        "workspace_records",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("record_type", sa.String(50), nullable=False),
        sa.Column("display_name", sa.String(200), nullable=False),
        sa.Column("email", sa.String(255), nullable=True),
        sa.Column("phone", sa.String(32), nullable=True),
        sa.Column("attributes", JSON_TYPE, nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "id", name="uq_workspace_records_org_id_id"),
    )
    op.create_index("ix_workspace_records_org_type", "workspace_records", ["organization_id", "record_type"])
    op.create_index("ix_workspace_records_org_name", "workspace_records", ["organization_id", "display_name"])
    op.create_index("ix_workspace_records_organization_id", "workspace_records", ["organization_id"])
    op.create_index("ix_workspace_records_archived_at", "workspace_records", ["archived_at"])

    op.create_table(
        "workspace_work_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("record_id", sa.Uuid(), nullable=True),
        sa.Column("item_type", sa.String(80), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("assigned_user_id", sa.Uuid(), nullable=True),
        sa.Column("attributes", JSON_TYPE, nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('open','in_progress','done','cancelled')",
            name=op.f("ck_workspace_work_items_workspace_work_item_status_valid"),
        ),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id", "record_id"],
                                ["workspace_records.organization_id", "workspace_records.id"],
                                ondelete="CASCADE", name="fk_workspace_work_items_org_record"),
        sa.ForeignKeyConstraint(["assigned_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "id", name="uq_workspace_work_items_org_id_id"),
    )
    op.create_index("ix_workspace_items_org_start", "workspace_work_items", ["organization_id", "starts_at"])
    op.create_index("ix_workspace_items_org_status", "workspace_work_items", ["organization_id", "status"])
    op.create_index("ix_workspace_work_items_organization_id", "workspace_work_items", ["organization_id"])
    op.create_index("ix_workspace_work_items_record_id", "workspace_work_items", ["record_id"])
    op.create_index("ix_workspace_work_items_archived_at", "workspace_work_items", ["archived_at"])

    if op.get_bind().dialect.name == "postgresql":
        for table in ("workspace_records", "workspace_work_items"):
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            op.execute(
                f"CREATE POLICY tenant_isolation_{table} ON {table} "
                "USING (NULLIF(current_setting('app.current_organization_id', true), '') IS NULL "
                "OR organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid) "
                "WITH CHECK (NULLIF(current_setting('app.current_organization_id', true), '') IS NULL "
                "OR organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid)"
            )


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        for table in ("workspace_work_items", "workspace_records"):
            op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{table} ON {table}")
            op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
    op.drop_table("workspace_work_items")
    op.drop_table("workspace_records")
    with op.batch_alter_table("organization_memberships") as batch_op:
        batch_op.drop_constraint(
            op.f("ck_organization_memberships_membership_role_valid"),
            type_="check",
        )
        batch_op.create_check_constraint(
            op.f("ck_organization_memberships_membership_role_valid"),
            "role IN ('org_owner','org_admin','doctor','dentist','receptionist','nurse','staff')",
        )
    op.drop_column("organizations", "workspace_profile")
    op.drop_column("organizations", "industry")
