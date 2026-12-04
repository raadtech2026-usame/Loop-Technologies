"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import Literal
from urllib.parse import urlparse

from cryptography.fernet import Fernet
from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central typed settings for Loop backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_name: str = "Loop"
    environment: Literal["development", "test", "staging", "production"] = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"
    secret_key: str = Field(
        default="dev-insecure-secret-key-change-in-production-32chars",
        min_length=32,
    )
    encryption_key: str = Field(
        default="",
        description="Base64-encoded 32-byte Fernet key for encrypting integration credentials.",
    )
    frontend_url: str = "http://localhost:5173"
    backend_cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://localhost:3000"]
    )

    # JWT & Session Settings
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 30
    invitation_token_expire_hours: int = 72
    password_reset_token_expire_minutes: int = 60
    email_verification_token_expire_hours: int = 24

    # Database
    database_url: str = "postgresql+psycopg://medirecall:medirecall@localhost:5432/medirecall"
    database_pool_size: int = 10
    database_max_overflow: int = 20
    database_echo: bool = False

    # Redis & Celery
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    # Rate Limiting
    rate_limit_enabled: bool = True
    rate_limit_default: str = "120/minute"
    rate_limit_auth: str = "15/minute"

    # Meta WhatsApp Business Platform Cloud API
    meta_graph_api_version: str = "v21.0"
    meta_app_id: str = ""
    meta_app_secret: str = ""
    meta_webhook_verify_token: str = ""
    meta_oauth_redirect_uri: str = "http://localhost:5173/integrations/whatsapp/callback"

    # SMS
    sms_default_provider: str = "mock"
    sms_webhook_secret: str = ""

    # Observability
    log_level: str = "INFO"
    log_json: bool = False
    sentry_dsn: str = ""

    # Notification Engine
    notification_max_retries: int = 5
    notification_base_backoff_seconds: int = 60

    @field_validator("backend_cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, v: object) -> list[str]:
        if isinstance(v, str):
            v = v.strip()
            if v.startswith("["):
                import json

                parsed = json.loads(v)
                return [str(item) for item in parsed]
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        if isinstance(v, list):
            return [str(item) for item in v]
        return ["http://localhost:5173"]

    @model_validator(mode="after")
    def validate_production_settings(self) -> "Settings":
        """Reject unsafe defaults and local-only endpoints in production."""
        if self.environment != "production":
            return self

        normalized_secret = self.secret_key.strip().lower()
        if normalized_secret == "dev-insecure-secret-key-change-in-production-32chars" or any(
            marker in normalized_secret for marker in ("change_me", "change-me", "replace-me")
        ):
            raise ValueError("Production SECRET_KEY must be explicitly configured")

        try:
            Fernet(self.encryption_key.encode("utf-8"))
        except (ValueError, TypeError):
            raise ValueError("Production ENCRYPTION_KEY must be a valid Fernet key") from None

        database_host = urlparse(self.database_url).hostname
        redis_host = urlparse(self.redis_url).hostname
        local_hosts = {None, "localhost", "127.0.0.1", "::1"}
        if database_host in local_hosts or redis_host in local_hosts:
            raise ValueError("Production database and Redis URLs must use reachable service hosts")
        if not self.frontend_url.startswith("https://"):
            raise ValueError("Production FRONTEND_URL must use HTTPS")
        if not self.backend_cors_origins or any(
            not origin.startswith("https://") or origin == "*"
            for origin in self.backend_cors_origins
        ):
            raise ValueError("Production CORS origins must be explicit HTTPS origins")
        return self

    @property
    def sync_database_url(self) -> str:
        """Return synchronous SQLAlchemy URL for Alembic and Celery workers."""
        if self.database_url.startswith("postgresql+asyncpg://"):
            return self.database_url.replace("postgresql+asyncpg://", "postgresql+psycopg://", 1)
        if self.database_url.startswith("sqlite+aiosqlite://"):
            return self.database_url.replace("sqlite+aiosqlite://", "sqlite://", 1)
        return self.database_url


@lru_cache
def get_settings() -> Settings:
    """Cached settings singleton."""
    return Settings()
