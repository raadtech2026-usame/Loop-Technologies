"""Durable reminder schedule records."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TenantScopedMixin, TimestampMixin, UUIDPrimaryKeyMixin
from app.core.types import UTCDateTime, UUIDType


class Reminder(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin):
    """Durable reminder record materialized in PostgreSQL as source of truth for Celery."""

    __tablename__ = "reminders"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_reminders_org_id_id"),
        UniqueConstraint("idempotency_key", name="uq_reminders_idempotency_key"),
        ForeignKeyConstraint(
            ["organization_id", "patient_id"],
            ["patients.organization_id", "patients.id"],
            ondelete="CASCADE",
            name="fk_reminders_org_patient",
        ),
        Index("ix_reminders_due_status", "status", "scheduled_for"),
        CheckConstraint(
            "reminder_type IN ('appointment_confirmation','appointment_reminder','followup_reminder','medication_reminder','appointment_cancellation','appointment_rescheduling')",
            name="reminder_type_valid",
        ),
        CheckConstraint(
            "status IN ('pending','dispatched','cancelled','skipped')",
            name="reminder_status_valid",
        ),
    )

    patient_id: Mapped[UUID] = mapped_column(UUIDType, nullable=False, index=True)
    appointment_id: Mapped[UUID | None] = mapped_column(UUIDType, nullable=True, index=True)
    follow_up_id: Mapped[UUID | None] = mapped_column(UUIDType, nullable=True, index=True)
    medication_schedule_id: Mapped[UUID | None] = mapped_column(UUIDType, nullable=True, index=True)
    reminder_type: Mapped[str] = mapped_column(String(50), nullable=False)
    scheduled_for: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(180), nullable=False)
    dispatched_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    cancelled_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
