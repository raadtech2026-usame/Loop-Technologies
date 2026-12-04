"""Rate limiter configuration backed by Redis (or in-memory during tests)."""

from slowapi import Limiter
from slowapi.util import get_remote_address

from app.core.config import get_settings


def _create_limiter() -> Limiter:
    settings = get_settings()
    storage_uri = (
        settings.redis_url if settings.environment not in ("test", "development") else "memory://"
    )
    return Limiter(
        key_func=get_remote_address,
        default_limits=[settings.rate_limit_default],
        storage_uri=storage_uri,
        enabled=settings.rate_limit_enabled and settings.environment != "test",
    )


limiter = _create_limiter()
