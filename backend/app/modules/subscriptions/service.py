"""SaaS subscription management, usage metering, and default plan seeding."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.core.tenant_context import TenantContext
from app.modules.audit.service import record_audit_event
from app.modules.notifications.models import Notification
from app.modules.organizations.models import OrganizationMembership
from app.modules.patients.models import Patient
from app.modules.subscriptions.models import OrganizationSubscription, SubscriptionPlan
from app.modules.subscriptions.schemas import (
    ChangePlanRequest,
    OrganizationSubscriptionOut,
    SubscriptionPlanOut,
    SubscriptionUsageOut,
)

DEFAULT_PLANS = [
    {
        "code": "starter",
        "name": "Starter Clinic",
        "description": "Essential patient follow-up and reminders for small clinics.",
        "monthly_price_cents": 2900,
        "annual_price_cents": 29000,
        "max_patients": 500,
        "max_staff": 5,
        "max_monthly_notifications": 2000,
        "features": {"whatsapp": True, "sms": True, "multi_language": True, "reports": True},
    },
    {
        "code": "growth",
        "name": "Growth Center",
        "description": "Designed for busy dental and medical centers with multiple clinicians.",
        "monthly_price_cents": 7900,
        "annual_price_cents": 79000,
        "max_patients": 3000,
        "max_staff": 25,
        "max_monthly_notifications": 15000,
        "features": {"whatsapp": True, "sms": True, "multi_language": True, "reports": True},
    },
    {
        "code": "hospital",
        "name": "Hospital Enterprise",
        "description": "High-volume hospital follow-up orchestration and priority support.",
        "monthly_price_cents": 19900,
        "annual_price_cents": 199000,
        "max_patients": 25000,
        "max_staff": 150,
        "max_monthly_notifications": 100000,
        "features": {"whatsapp": True, "sms": True, "multi_language": True, "reports": True},
    },
]


def _to_plan_out(plan: SubscriptionPlan) -> SubscriptionPlanOut:
    return SubscriptionPlanOut(
        id=plan.id,
        code=plan.code,
        name=plan.name,
        description=plan.description,
        monthly_price_cents=plan.monthly_price_cents,
        annual_price_cents=plan.annual_price_cents,
        currency=plan.currency,
        max_patients=plan.max_patients,
        max_staff=plan.max_staff,
        max_monthly_notifications=plan.max_monthly_notifications,
        features=plan.features,
    )


async def ensure_default_plans(db: AsyncSession) -> list[SubscriptionPlan]:
    """Ensure baseline SaaS plans exist if none have been seeded yet."""
    existing = (
        (
            await db.execute(
                select(SubscriptionPlan).order_by(SubscriptionPlan.monthly_price_cents.asc())
            )
        )
        .scalars()
        .all()
    )
    if existing:
        return list(existing)

    created: list[SubscriptionPlan] = []
    for p in DEFAULT_PLANS:
        plan = SubscriptionPlan(**p, currency="USD", is_active=True)
        db.add(plan)
        created.append(plan)
    await db.commit()
    for p_obj in created:
        await db.refresh(p_obj)
    return created


async def list_plans(db: AsyncSession) -> list[SubscriptionPlanOut]:
    plans = await ensure_default_plans(db)
    return [_to_plan_out(p) for p in plans if p.is_active]


async def _compute_usage(db: AsyncSession, ctx: TenantContext) -> SubscriptionUsageOut:
    now = datetime.now(UTC)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    patients_count = (
        await db.execute(
            select(func.count(Patient.id)).where(
                Patient.organization_id == ctx.organization_id,
                Patient.archived_at.is_(None),
            )
        )
    ).scalar_one()

    staff_count = (
        await db.execute(
            select(func.count(OrganizationMembership.id)).where(
                OrganizationMembership.organization_id == ctx.organization_id,
                OrganizationMembership.is_active.is_(True),
            )
        )
    ).scalar_one()

    notif_count = (
        await db.execute(
            select(func.count(Notification.id)).where(
                Notification.organization_id == ctx.organization_id,
                Notification.created_at >= month_start,
            )
        )
    ).scalar_one()

    return SubscriptionUsageOut(
        patients_count=patients_count,
        staff_count=staff_count,
        monthly_notifications_count=notif_count,
    )


async def get_current_subscription(
    db: AsyncSession, ctx: TenantContext
) -> OrganizationSubscriptionOut:
    await ensure_default_plans(db)
    sub = (
        await db.execute(
            select(OrganizationSubscription).where(
                OrganizationSubscription.organization_id == ctx.organization_id
            )
        )
    ).scalar_one_or_none()
    usage = await _compute_usage(db, ctx)

    if sub is None:
        return OrganizationSubscriptionOut(
            id=None,
            organization_id=ctx.organization_id,
            status="trialing",
            billing_period="monthly",
            payment_status="pending",
            payment_provider=None,
            trial_ends_at=None,
            current_period_start=None,
            current_period_end=None,
            plan=None,
            usage=usage,
        )

    plan = (
        await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.id == sub.plan_id))
    ).scalar_one_or_none()

    return OrganizationSubscriptionOut(
        id=sub.id,
        organization_id=sub.organization_id,
        status=sub.status,
        billing_period=sub.billing_period,
        payment_status=sub.payment_status,
        payment_provider=sub.payment_provider,
        trial_ends_at=sub.trial_ends_at,
        current_period_start=sub.current_period_start,
        current_period_end=sub.current_period_end,
        plan=_to_plan_out(plan) if plan else None,
        usage=usage,
    )


async def change_subscription_plan(
    db: AsyncSession, ctx: TenantContext, payload: ChangePlanRequest
) -> OrganizationSubscriptionOut:
    await ensure_default_plans(db)
    plan = (
        await db.execute(
            select(SubscriptionPlan).where(
                SubscriptionPlan.code == payload.plan_code,
                SubscriptionPlan.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if plan is None:
        raise NotFoundError("Subscription plan not found")

    now = datetime.now(UTC)
    sub = (
        await db.execute(
            select(OrganizationSubscription).where(
                OrganizationSubscription.organization_id == ctx.organization_id
            )
        )
    ).scalar_one_or_none()
    if sub is None:
        sub = OrganizationSubscription(
            organization_id=ctx.organization_id,
            plan_id=plan.id,
            status="trialing",
            billing_period=payload.billing_period,
            payment_status="pending",
            payment_provider="deferred_manual",
            trial_ends_at=now + timedelta(days=14),
            current_period_start=now,
            current_period_end=now + timedelta(days=14),
        )
        db.add(sub)
    else:
        sub.plan_id = plan.id
        sub.billing_period = payload.billing_period

    await record_audit_event(
        db,
        action="subscription.plan_changed",
        resource_type="organization_subscription",
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user_id,
        metadata={"plan_code": plan.code, "billing_period": payload.billing_period},
    )
    await db.commit()
    return await get_current_subscription(db, ctx)
