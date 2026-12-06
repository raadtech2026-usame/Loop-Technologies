"""Organization, membership, and invitation database models."""

from datetime import datetime
from typing import TYPE_CHECKING, Any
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
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin
from app.core.permissions import Role
from app.core.types import JSONType, UTCDateTime, UUIDType

if TYPE_CHECKING:
    from app.modules.users.models import User


class Organization(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Tenant workspace shared by organizations in any industry."""

    __tablename__ = "organizations"
    __table_args__ = (
        CheckConstraint(
            "facility_type IN ('hospital','dental_clinic','medical_clinic','healthcare_center','other')",
            name="facility_type_valid",
        ),
    )

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    industry: Mapped[str] = mapped_column(String(80), default="healthcare", nullable=False)
    workspace_profile: Mapped[dict[str, Any]] = mapped_column(
        JSONType,
        default=lambda: {
            "modules": ["contacts", "work_items", "messaging", "reports", "healthcare"],
            "labels": {"contact": "Patient", "contacts": "Patients", "work_item": "Appointment", "work_items": "Appointments"},
        },
        nullable=False,
    )
    # Deprecated compatibility field. New workspaces use `industry`.
    facility_type: Mapped[str] = mapped_column(String(50), default="medical_clinic", nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    default_language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    country: Mapped[str] = mapped_column(String(64), default="SO", nullable=False)
    working_hours: Mapped[dict[str, Any]] = mapped_column(
        JSONType,
        default=lambda: {
            "monday": {"open": "08:00", "close": "17:00", "enabled": True},
            "tuesday": {"open": "08:00", "close": "17:00", "enabled": True},
            "wednesday": {"open": "08:00", "close": "17:00", "enabled": True},
            "thursday": {"open": "08:00", "close": "17:00", "enabled": True},
            "friday": {"open": "08:00", "close": "17:00", "enabled": True},
            "saturday": {"open": "09:00", "close": "13:00", "enabled": True},
            "sunday": {"open": "00:00", "close": "00:00", "enabled": False},
        },
        nullable=False,
    )
    reminder_settings: Mapped[dict[str, Any]] = mapped_column(
        JSONType,
        default=lambda: {
            "appointment_reminder_hours": [24, 2],
            "followup_reminder_hours": [24],
            "medication_reminder_lead_minutes": 0,
            "default_channels": ["whatsapp", "sms"],
        },
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    memberships: Mapped[list["OrganizationMembership"]] = relationship(
        back_populates="organization",
        cascade="all, delete-orphan",
    )


class OrganizationMembership(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Links a user to an organization with a tenant-scoped role."""

    __tablename__ = "organization_memberships"
    __table_args__ = (
        UniqueConstraint("organization_id", "user_id", name="uq_org_membership_org_user"),
        UniqueConstraint("organization_id", "id", name="uq_org_membership_org_id_id"),
        CheckConstraint(
            "role IN ('org_owner','org_admin','doctor','dentist','receptionist','nurse','staff',"
            "'manager','operator','member')",
            name="membership_role_valid",
        ),
    )

    organization_id: Mapped[UUID] = mapped_column(
        UUIDType, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[UUID] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(40), default=Role.STAFF.value, nullable=False)
    title: Mapped[str | None] = mapped_column(String(100), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    organization: Mapped["Organization"] = relationship(back_populates="memberships")
    user: Mapped["User"] = relationship(back_populates="memberships")


class OrganizationInvitation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Pending staff invitation to join an organization."""

    __tablename__ = "organization_invitations"
    __table_args__ = (Index("ix_org_invitations_org_email", "organization_id", "email"),)

    organization_id: Mapped[UUID] = mapped_column(
        UUIDType, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(40), default=Role.STAFF.value, nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    invited_by_user_id: Mapped[UUID | None] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    accepted_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
