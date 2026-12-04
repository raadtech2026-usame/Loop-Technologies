"""Patient and patient notification consent database models."""

from datetime import date, datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import (
    Base,
    SoftDeleteMixin,
    TenantScopedMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)
from app.core.types import UTCDateTime, UUIDType


class Patient(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin, SoftDeleteMixin):
    """Patient follow-up record scoped strictly to an organization."""

    __tablename__ = "patients"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_patients_org_id_id"),
        Index("ix_patients_org_phone", "organization_id", "phone_number"),
        Index("ix_patients_org_name", "organization_id", "last_name", "first_name"),
        CheckConstraint(
            "preferred_language IN ('en','so','ar')",
            name="patient_language_valid",
        ),
        CheckConstraint(
            "consent_status IN ('opted_in','opted_out','pending')",
            name="patient_consent_status_valid",
        ),
    )

    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    gender: Mapped[str | None] = mapped_column(String(20), nullable=True)
    date_of_birth: Mapped[date | None] = mapped_column(Date, nullable=True)
    phone_number: Mapped[str] = mapped_column(String(32), nullable=False)
    alternative_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    preferred_language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    whatsapp_opt_in: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sms_opt_in: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    consent_status: Mapped[str] = mapped_column(String(20), default="opted_in", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_user_id: Mapped[UUID | None] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    consents: Mapped[list["PatientConsent"]] = relationship(
        back_populates="patient",
        cascade="all, delete-orphan",
    )


class PatientConsent(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin):
    """Auditable consent history per channel (opt-in / opt-out)."""

    __tablename__ = "patient_consents"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id", "patient_id"],
            ["patients.organization_id", "patients.id"],
            ondelete="CASCADE",
            name="fk_patient_consents_org_patient",
        ),
        CheckConstraint(
            "channel IN ('whatsapp','sms','all')",
            name="consent_channel_valid",
        ),
        CheckConstraint(
            "status IN ('opted_in','opted_out','pending')",
            name="consent_status_valid",
        ),
    )

    patient_id: Mapped[UUID] = mapped_column(UUIDType, nullable=False, index=True)
    channel: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    source: Mapped[str] = mapped_column(String(50), default="staff_registration", nullable=False)
    recorded_by_user_id: Mapped[UUID | None] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    recorded_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    notes: Mapped[str | None] = mapped_column(String(255), nullable=True)

    patient: Mapped["Patient"] = relationship(
        back_populates="consents",
        overlaps="patient_consents",
    )
