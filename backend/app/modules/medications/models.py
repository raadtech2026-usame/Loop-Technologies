"""Medication catalog and patient medication reminder schedule models."""

from datetime import date
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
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
from app.core.types import JSONType, UUIDType


class Medication(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin):
    """Organization medication reference entry (non-prescriptive reminder label)."""

    __tablename__ = "medications"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_medications_org_id_id"),
        UniqueConstraint("organization_id", "name", name="uq_medications_org_name"),
    )

    name: Mapped[str] = mapped_column(String(150), nullable=False)
    default_instructions: Mapped[str | None] = mapped_column(Text, nullable=True)


class MedicationSchedule(
    Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin, SoftDeleteMixin
):
    """Staff-configured patient medication reminder schedule supporting multiple times daily."""

    __tablename__ = "medication_schedules"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_medication_schedules_org_id_id"),
        ForeignKeyConstraint(
            ["organization_id", "patient_id"],
            ["patients.organization_id", "patients.id"],
            ondelete="CASCADE",
            name="fk_med_schedules_org_patient",
        ),
        ForeignKeyConstraint(
            ["organization_id", "medication_id"],
            ["medications.organization_id", "medications.id"],
            ondelete="SET NULL",
            name="fk_med_schedules_org_medication",
        ),
        Index(
            "ix_med_schedules_org_status_dates",
            "organization_id",
            "status",
            "start_date",
            "end_date",
        ),
        CheckConstraint(
            "status IN ('active','paused','completed','cancelled')",
            name="medication_schedule_status_valid",
        ),
        CheckConstraint(
            "frequency IN ('once_daily','twice_daily','three_times_daily','custom')",
            name="medication_frequency_valid",
        ),
    )

    patient_id: Mapped[UUID] = mapped_column(UUIDType, nullable=False, index=True)
    medication_id: Mapped[UUID | None] = mapped_column(UUIDType, nullable=True)
    medication_name: Mapped[str] = mapped_column(String(150), nullable=False)
    instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    reminder_times: Mapped[list[str]] = mapped_column(JSONType, nullable=False)
    frequency: Mapped[str] = mapped_column(String(40), default="custom", nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)
    created_by_user_id: Mapped[UUID | None] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
