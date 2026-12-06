"""Organization profile, staff, and invitation schemas."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class OrganizationOut(BaseModel):
    id: UUID
    name: str
    slug: str
    industry: str
    workspace_profile: dict[str, Any]
    facility_type: str
    timezone: str
    default_language: str
    phone: str | None
    email: str | None
    address: str | None
    country: str
    working_hours: dict[str, Any]
    reminder_settings: dict[str, Any]
    is_active: bool
    created_at: datetime


class OrganizationUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    industry: str | None = Field(default=None, min_length=2, max_length=80)
    workspace_profile: dict[str, Any] | None = None
    facility_type: str | None = Field(default=None, max_length=50)
    timezone: str | None = Field(default=None, max_length=64)
    default_language: str | None = Field(default=None, pattern="^(en|so|ar)$")
    phone: str | None = Field(default=None, max_length=32)
    email: EmailStr | None = None
    address: str | None = Field(default=None, max_length=500)
    country: str | None = Field(default=None, min_length=2, max_length=64)
    working_hours: dict[str, Any] | None = None
    reminder_settings: dict[str, Any] | None = None


class StaffMemberOut(BaseModel):
    membership_id: UUID
    user_id: UUID
    email: str
    full_name: str
    phone: str | None
    role: str
    title: str | None
    is_active: bool
    created_at: datetime


class StaffMembershipUpdateRequest(BaseModel):
    role: str | None = Field(
        default=None,
        pattern="^(org_owner|org_admin|doctor|dentist|receptionist|nurse|staff|manager|operator|member)$",
    )
    title: str | None = Field(default=None, max_length=100)
    is_active: bool | None = None


class InvitationCreateRequest(BaseModel):
    email: EmailStr
    role: str = Field(
        default="staff",
        pattern="^(org_admin|doctor|dentist|receptionist|nurse|staff|manager|operator|member)$",
    )


class InvitationOut(BaseModel):
    id: UUID
    organization_id: UUID
    email: str
    role: str
    expires_at: datetime
    accepted_at: datetime | None
    revoked_at: datetime | None
    created_at: datetime
    debug_token: str | None = None


class AcceptInvitationRequest(BaseModel):
    token: str = Field(min_length=16)
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    password: str | None = Field(default=None, min_length=8, max_length=128)
    phone: str | None = Field(default=None, max_length=32)
