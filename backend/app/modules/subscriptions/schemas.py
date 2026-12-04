"""Subscription plan and organization subscription schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class SubscriptionPlanOut(BaseModel):
    id: UUID
    code: str
    name: str
    description: str | None
    monthly_price_cents: int
    annual_price_cents: int
    currency: str
    max_patients: int
    max_staff: int
    max_monthly_notifications: int
    features: dict[str, bool]


class SubscriptionUsageOut(BaseModel):
    patients_count: int
    staff_count: int
    monthly_notifications_count: int


class OrganizationSubscriptionOut(BaseModel):
    id: UUID | None
    organization_id: UUID
    status: str
    billing_period: str
    payment_status: str
    payment_provider: str | None
    trial_ends_at: datetime | None
    current_period_start: datetime | None
    current_period_end: datetime | None
    plan: SubscriptionPlanOut | None
    usage: SubscriptionUsageOut


class ChangePlanRequest(BaseModel):
    plan_code: str = Field(min_length=2, max_length=50)
    billing_period: str = Field(default="monthly", pattern="^(monthly|annual)$")
