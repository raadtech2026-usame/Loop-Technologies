"""SaaS subscription plan and organization subscription models."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.core.types import JSONType, UTCDateTime, UUIDType


class SubscriptionPlan(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """SaaS pricing tier and usage quotas."""

    __tablename__ = "subscription_plans"

    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    monthly_price_cents: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    annual_price_cents: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    currency: Mapped[str] = mapped_column(String(10), default="USD", nullable=False)
    max_patients: Mapped[int] = mapped_column(Integer, default=500, nullable=False)
    max_staff: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    max_monthly_notifications: Mapped[int] = mapped_column(Integer, default=2000, nullable=False)
    features: Mapped[dict[str, bool]] = mapped_column(JSONType, default=dict, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class OrganizationSubscription(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Organization-level subscription state (gateway-agnostic until payment provider is selected)."""

    __tablename__ = "organization_subscriptions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('trialing','active','past_due','cancelled','expired')",
            name="subscription_status_valid",
        ),
        CheckConstraint(
            "billing_period IN ('monthly','annual')",
            name="billing_period_valid",
        ),
        CheckConstraint(
            "payment_status IN ('unpaid','pending','paid','failed','refunded')",
            name="payment_status_valid",
        ),
    )

    organization_id: Mapped[UUID] = mapped_column(
        UUIDType,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    plan_id: Mapped[UUID] = mapped_column(
        UUIDType,
        ForeignKey("subscription_plans.id", ondelete="RESTRICT"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(String(30), default="trialing", nullable=False)
    billing_period: Mapped[str] = mapped_column(String(20), default="monthly", nullable=False)
    payment_status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    payment_provider: Mapped[str | None] = mapped_column(String(50), nullable=True)
    external_customer_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    external_subscription_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    trial_ends_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    current_period_start: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    current_period_end: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    plan: Mapped["SubscriptionPlan"] = relationship()
