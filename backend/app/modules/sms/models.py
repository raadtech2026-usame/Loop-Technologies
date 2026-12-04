"""Tenant-scoped SMS integration configuration model."""

from typing import Any

from sqlalchemy import Boolean, CheckConstraint, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TenantScopedMixin, TimestampMixin, UUIDPrimaryKeyMixin
from app.core.types import JSONType


class SMSIntegration(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin):
    """Organization-specific SMS provider configuration with encrypted credentials."""

    __tablename__ = "sms_integrations"
    __table_args__ = (
        UniqueConstraint("organization_id", name="uq_sms_integrations_org_id"),
        CheckConstraint(
            "provider_name IN ('mock','twilio','africastalking','custom_http')",
            name="sms_provider_name_valid",
        ),
    )

    provider_name: Mapped[str] = mapped_column(String(50), default="mock", nullable=False)
    sender_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    supported_countries: Mapped[list[str]] = mapped_column(
        JSONType, default=lambda: ["SO", "KE", "ET", "DJ", "US", "GB"], nullable=False
    )
    encrypted_credentials: Mapped[str] = mapped_column(Text, default="", nullable=False)
    provider_settings: Mapped[dict[str, Any]] = mapped_column(
        JSONType, default=dict, nullable=False
    )
