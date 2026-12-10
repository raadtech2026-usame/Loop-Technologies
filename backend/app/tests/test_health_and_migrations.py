"""Phase 1 tests: health probes, readiness, and Alembic migrations from empty DB."""

from pathlib import Path

from alembic.config import Config
from httpx import AsyncClient
from pydantic import ValidationError
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.ext.asyncio import AsyncSession

from alembic import command


async def test_health_endpoint(client: AsyncClient) -> None:
    response = await client.get("/health/live")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "Loop"
    assert "X-Request-ID" in response.headers

    versioned_response = await client.get("/api/v1/health/live")
    assert versioned_response.status_code == 200


async def test_readiness_endpoint(client: AsyncClient, db_session: AsyncSession) -> None:
    from app.api.v1.health import _expected_migration_head

    await db_session.execute(
        text("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)")
    )
    await db_session.execute(
        text("INSERT INTO alembic_version (version_num) VALUES (:version)"),
        {"version": _expected_migration_head()},
    )
    await db_session.commit()
    response = await client.get("/health/ready")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ready"
    assert payload["checks"]["database"]["status"] == "ok"

    versioned_response = await client.get("/api/v1/health/ready")
    assert versioned_response.status_code == 200


def test_production_configuration_rejects_development_defaults(
    monkeypatch: object,
) -> None:
    from app.core.config import Settings

    monkeypatch.setenv(  # type: ignore[attr-defined]
        "SECRET_KEY", "dev-insecure-secret-key-change-in-production-32chars"
    )
    monkeypatch.setenv(  # type: ignore[attr-defined]
        "ENCRYPTION_KEY", "MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA="
    )
    monkeypatch.setenv(  # type: ignore[attr-defined]
        "DATABASE_URL", "postgresql+psycopg://test:test@postgres:5432/loop_test"
    )
    monkeypatch.setenv("REDIS_URL", "redis://redis:6379/0")  # type: ignore[attr-defined]
    monkeypatch.setenv("FRONTEND_URL", "https://app.example.invalid")  # type: ignore[attr-defined]
    monkeypatch.setenv(  # type: ignore[attr-defined]
        "BACKEND_CORS_ORIGINS", '["https://app.example.invalid"]'
    )
    try:
        Settings(environment="production")
    except ValidationError as exc:
        assert "Production SECRET_KEY" in str(exc)
    else:
        raise AssertionError("Unsafe default production configuration was accepted")


def test_alembic_upgrade_and_downgrade_from_empty_db(tmp_path: Path, monkeypatch: object) -> None:
    db_path = tmp_path / "alembic_test.db"
    db_url = f"sqlite:///{db_path}"
    monkeypatch.setenv("DATABASE_URL", db_url)  # type: ignore[attr-defined]
    from app.core.config import get_settings

    get_settings.cache_clear()

    backend_dir = Path(__file__).resolve().parents[2]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(alembic_cfg, "head")

    engine = create_engine(db_url)
    tables = set(inspect(engine).get_table_names())
    expected_tables = {
        "organizations",
        "organization_memberships",
        "organization_invitations",
        "users",
        "user_sessions",
        "password_reset_tokens",
        "email_verification_tokens",
        "patients",
        "patient_consents",
        "appointments",
        "follow_ups",
        "medications",
        "medication_schedules",
        "reminders",
        "notification_templates",
        "notifications",
        "notification_attempts",
        "outbox_events",
        "whatsapp_integrations",
        "whatsapp_webhook_events",
        "public_privacy_requests",
        "sms_integrations",
        "subscription_plans",
        "organization_subscriptions",
        "audit_logs",
    }
    assert expected_tables.issubset(tables)

    command.downgrade(alembic_cfg, "base")
    tables_after_downgrade = set(inspect(engine).get_table_names())
    assert "patients" not in tables_after_downgrade

    command.upgrade(alembic_cfg, "head")
    engine.dispose()
    get_settings.cache_clear()
