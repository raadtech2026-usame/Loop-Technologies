"""Health and readiness probe endpoints."""

from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db

router = APIRouter(tags=["Health"])


@lru_cache(maxsize=1)
def _expected_migration_head() -> str | None:
    """Return the migration head bundled with this application image."""
    backend_dir = Path(__file__).resolve().parents[3]
    config = Config(str(backend_dir / "alembic.ini"))
    return ScriptDirectory.from_config(config).get_current_head()


class ComponentCheck(BaseModel):
    status: str
    detail: str | None = None


class HealthResponse(BaseModel):
    status: str
    service: str
    environment: str
    timestamp: datetime


class ReadinessResponse(BaseModel):
    status: str
    checks: dict[str, ComponentCheck]
    timestamp: datetime


@router.get("/health", response_model=HealthResponse, summary="Liveness probe")
@router.get("/health/live", response_model=HealthResponse, summary="Liveness probe")
async def health_check() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        environment=settings.environment,
        timestamp=datetime.now(UTC),
    )


@router.get("/ready", response_model=ReadinessResponse, summary="Readiness probe")
@router.get("/health/ready", response_model=ReadinessResponse, summary="Readiness probe")
async def readiness_check(
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> ReadinessResponse:
    settings = get_settings()
    checks: dict[str, ComponentCheck] = {}
    overall_ok = True

    # Database check
    try:
        await db.execute(text("SELECT 1"))
        checks["database"] = ComponentCheck(status="ok")
    except Exception as exc:
        overall_ok = False
        checks["database"] = ComponentCheck(status="error", detail=type(exc).__name__)

    # A reachable database with an absent or stale schema is not ready for traffic.
    try:
        result = await db.execute(text("SELECT version_num FROM alembic_version"))
        applied_revision = result.scalar_one_or_none()
        expected_revision = _expected_migration_head()
        if applied_revision is None or applied_revision != expected_revision:
            overall_ok = False
            checks["migrations"] = ComponentCheck(status="error", detail="schema_out_of_date")
        else:
            checks["migrations"] = ComponentCheck(status="ok")
    except Exception:
        overall_ok = False
        checks["migrations"] = ComponentCheck(status="error", detail="schema_unavailable")

    # Redis check (skipped when running isolated unit tests without Redis)
    if settings.environment == "test":
        checks["redis"] = ComponentCheck(status="ok", detail="test-mode")
    else:
        try:
            redis_client = Redis.from_url(settings.redis_url, socket_connect_timeout=1.5)
            await redis_client.ping()
            await redis_client.aclose()
            checks["redis"] = ComponentCheck(status="ok")
        except Exception as exc:
            overall_ok = False
            checks["redis"] = ComponentCheck(status="error", detail=type(exc).__name__)

    if not overall_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return ReadinessResponse(
        status="ready" if overall_ok else "degraded",
        checks=checks,
        timestamp=datetime.now(UTC),
    )
