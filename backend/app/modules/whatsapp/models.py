"""Tenant-scoped WhatsApp Business Platform Cloud API integration and webhook event models."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TenantScopedMixin, TimestampMixin, UUIDPrimaryKeyMixin
from app.core.types import JSONType, UTCDateTime, UUIDType


class WhatsAppIntegration(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin):
    """Per-organization WhatsApp Business Account & Phone Number Cloud API connection."""

    __tablename__ = "whatsapp_integrations"
    __table_args__ = (
        UniqueConstraint("organization_id", name="uq_whatsapp_integrations_org_id"),
        UniqueConstraint("phone_number_id", name="uq_whatsapp_integrations_phone_number_id"),
        CheckConstraint(
            "connection_status IN ('pending','connected','disconnected','error','token_expired')",
            name="whatsapp_connection_status_valid",
        ),
    )

    waba_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    phone_number_id: Mapped[str] = mapped_column(String(64), nullable=False)
    display_phone_number: Mapped[str] = mapped_column(String(32), nullable=False)
    business_name: Mapped[str] = mapped_column(String(200), nullable=False)
    connection_status: Mapped[str] = mapped_column(String(30), default="connected", nullable=False)
    encrypted_access_token: Mapped[str] = mapped_column(Text, nullable=False)
    token_expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    webhook_configured: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_validated_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    connected_by_user_id: Mapped[UUID | None] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class WhatsAppWebhookEvent(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Durable, deduplicated Meta WhatsApp webhook event log."""

    __tablename__ = "whatsapp_webhook_events"
    __table_args__ = (
        UniqueConstraint("dedup_key", name="uq_whatsapp_webhook_dedup_key"),
        Index("ix_whatsapp_webhook_status", "processing_status"),
        CheckConstraint(
            "processing_status IN ('received','processed','ignored','failed')",
            name="whatsapp_webhook_processing_status_valid",
        ),
    )

    organization_id: Mapped[UUID | None] = mapped_column(
        UUIDType, ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    waba_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    phone_number_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    dedup_key: Mapped[str] = mapped_column(String(128), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    processing_status: Mapped[str] = mapped_column(String(20), default="received", nullable=False)
    processed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    error_message: Mapped[str | None] = mapped_column(String(500), nullable=True)
