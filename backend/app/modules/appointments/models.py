"""Appointment database model."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import (
    Base,
    SoftDeleteMixin,
    TenantScopedMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)
from app.core.types import JSONType, UTCDateTime, UUIDType


class Appointment(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin, SoftDeleteMixin):
    """Staff-managed patient appointment stored in UTC with organization timezone context."""

    __tablename__ = "appointments"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_appointments_org_id_id"),
        ForeignKeyConstraint(
            ["organization_id", "patient_id"],
            ["patients.organization_id", "patients.id"],
            ondelete="CASCADE",
            name="fk_appointments_org_patient",
        ),
        Index("ix_appointments_org_scheduled", "organization_id", "scheduled_at"),
        Index("ix_appointments_org_status", "organization_id", "status"),
        CheckConstraint(
            "status IN ('scheduled','confirmed','completed','cancelled','rescheduled','no_show')",
            name="appointment_status_valid",
        ),
    )

    patient_id: Mapped[UUID] = mapped_column(UUIDType, nullable=False, index=True)
    assigned_staff_user_id: Mapped[UUID | None] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_by_user_id: Mapped[UUID | None] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    appointment_type: Mapped[str] = mapped_column(
        String(80), default="consultation", nullable=False
    )
    status: Mapped[str] = mapped_column(String(30), default="scheduled", nullable=False)
    scheduled_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    clinic_location: Mapped[str | None] = mapped_column(String(150), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    cancellation_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    reminder_intervals_hours: Mapped[list[int]] = mapped_column(
        JSONType, default=lambda: [24, 2], nullable=False
    )
    rescheduled_from_id: Mapped[UUID | None] = mapped_column(UUIDType, nullable=True)
