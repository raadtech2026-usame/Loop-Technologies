"""Platform Super Admin schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class AdminOrganizationOut(BaseModel):
    id: UUID
    name: str
    slug: str
    industry: str
    facility_type: str
    country: str
    timezone: str
    is_active: bool
    subscription_status: str | None = None
    plan_name: str | None = None
    created_at: datetime


class AdminOrganizationToggleRequest(BaseModel):
    is_active: bool


class AdminUserOut(BaseModel):
    id: UUID
    email: str
    full_name: str
    is_active: bool
    is_email_verified: bool
    is_superadmin: bool
    last_login_at: datetime | None
    created_at: datetime


class AdminOverviewOut(BaseModel):
    total_organizations: int
    active_organizations: int
    total_users: int
    total_patients: int
    total_notifications_sent: int
    subscription_status_counts: dict[str, int]


class AdminSystemHealthOut(BaseModel):
    database_ok: bool
    redis_ok: bool
    pending_outbox_events: int
    pending_reminders: int
    failed_notifications: int
    checked_at: datetime
