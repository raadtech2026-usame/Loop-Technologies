"""Enable PostgreSQL Row-Level Security (RLS) policies on tenant-scoped tables.

Revision ID: 0002_postgresql_rls
Revises: 0001_initial_schema
Create Date: 2026-12-04 08:06:00.000000
"""

from collections.abc import Sequence

from alembic import context, op

revision: str = "0002_postgresql_rls"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TENANT_TABLES = [
    "patients",
    "patient_consents",
    "medications",
    "medication_schedules",
    "appointments",
    "follow_ups",
    "reminders",
    "notification_templates",
    "notifications",
    "notification_attempts",
    "outbox_events",
    "whatsapp_integrations",
    "sms_integrations",
]


def upgrade() -> None:
    if context.get_bind().dialect.name != "postgresql":
        return

    for table in TENANT_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;")
        # Defense-in-depth policy: when app.current_organization_id is set, enforce match;
        # when unset/empty (migrations, system workers before explicit scoping), allow only if unset.
        op.execute(
            f"""
            CREATE POLICY tenant_isolation_{table} ON {table}
            USING (
                NULLIF(current_setting('app.current_organization_id', true), '') IS NULL
                OR organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid
            )
            WITH CHECK (
                NULLIF(current_setting('app.current_organization_id', true), '') IS NULL
                OR organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid
            );
            """
        )


def downgrade() -> None:
    if context.get_bind().dialect.name != "postgresql":
        return

    for table in TENANT_TABLES:
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{table} ON {table};")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY;")
