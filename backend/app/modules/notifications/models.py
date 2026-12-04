"""Notification templates, delivery records, attempts, and outbox events."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TenantScopedMixin, TimestampMixin, UUIDPrimaryKeyMixin
from app.core.types import JSONType, UTCDateTime, UUIDType


class NotificationTemplate(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin):
    """Multi-language notification template per organization."""

    __tablename__ = "notification_templates"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "template_type",
            "channel",
            "language",
            name="uq_notif_template_org_type_chan_lang",
        ),
    )

    template_type: Mapped[str] = mapped_column(String(50), nullable=False)
    channel: Mapped[str] = mapped_column(String(20), nullable=False)
    language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    whatsapp_template_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    body_template: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Notification(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin):
    """Individual outbound notification record across WhatsApp or SMS."""

    __tablename__ = "notifications"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_notifications_org_id_id"),
        UniqueConstraint("idempotency_key", name="uq_notifications_idempotency_key"),
        ForeignKeyConstraint(
            ["organization_id", "patient_id"],
            ["patients.organization_id", "patients.id"],
            ondelete="CASCADE",
            name="fk_notifications_org_patient",
        ),
        Index("ix_notifications_org_status", "organization_id", "status"),
        Index("ix_notifications_provider_msg_id", "provider_message_id"),
        CheckConstraint(
            "channel IN ('whatsapp','sms')",
            name="notification_channel_valid",
        ),
        CheckConstraint(
            "status IN ('queued','processing','sent','delivered','read','failed','cancelled')",
            name="notification_status_valid",
        ),
    )

    patient_id: Mapped[UUID] = mapped_column(UUIDType, nullable=False, index=True)
    reminder_id: Mapped[UUID | None] = mapped_column(UUIDType, nullable=True, index=True)
    appointment_id: Mapped[UUID | None] = mapped_column(UUIDType, nullable=True, index=True)
    follow_up_id: Mapped[UUID | None] = mapped_column(UUIDType, nullable=True)
    medication_schedule_id: Mapped[UUID | None] = mapped_column(UUIDType, nullable=True)
    notification_type: Mapped[str] = mapped_column(String(50), nullable=False)
    channel: Mapped[str] = mapped_column(String(20), nullable=False)
    language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    recipient_phone: Mapped[str] = mapped_column(String(32), nullable=False)
    rendered_body: Mapped[str] = mapped_column(Text, nullable=False)
    template_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    template_variables: Mapped[dict[str, Any]] = mapped_column(
        JSONType, default=dict, nullable=False
    )
    status: Mapped[str] = mapped_column(String(20), default="queued", nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(180), nullable=False)
    provider_name: Mapped[str | None] = mapped_column(String(50), nullable=True)
    provider_message_id: Mapped[str | None] = mapped_column(String(180), nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_retries: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    next_retry_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    scheduled_for: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    read_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    failed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    last_error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    last_error_message: Mapped[str | None] = mapped_column(String(500), nullable=True)

    attempts: Mapped[list["NotificationAttempt"]] = relationship(
        back_populates="notification",
        cascade="all, delete-orphan",
    )


class NotificationAttempt(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin):
    """Per-attempt delivery log for debugging retries and provider errors."""

    __tablename__ = "notification_attempts"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id", "notification_id"],
            ["notifications.organization_id", "notifications.id"],
            ondelete="CASCADE",
            name="fk_notif_attempts_org_notif",
        ),
    )

    notification_id: Mapped[UUID] = mapped_column(UUIDType, nullable=False, index=True)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    provider_name: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    provider_message_id: Mapped[str | None] = mapped_column(String(180), nullable=True)
    http_status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    error_message: Mapped[str | None] = mapped_column(String(500), nullable=True)
    attempted_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)

    notification: Mapped["Notification"] = relationship(
        back_populates="attempts",
        overlaps="notification_attempts",
    )


class OutboxEvent(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin):
    """Transactional outbox table guaranteeing at-least-once background job dispatch."""

    __tablename__ = "outbox_events"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_outbox_events_idempotency_key"),
        Index("ix_outbox_events_status_available", "status", "available_at"),
        CheckConstraint(
            "status IN ('pending','processing','published','failed')",
            name="outbox_status_valid",
        ),
    )

    event_type: Mapped[str] = mapped_column(String(80), nullable=False)
    aggregate_type: Mapped[str] = mapped_column(String(80), nullable=False)
    aggregate_id: Mapped[UUID] = mapped_column(UUIDType, nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(180), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    available_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    last_error: Mapped[str | None] = mapped_column(String(500), nullable=True)
