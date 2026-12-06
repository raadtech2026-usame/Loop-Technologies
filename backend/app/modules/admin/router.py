"""Platform Super Admin service and routes."""

from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from redis.asyncio import Redis
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import require_superadmin
from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.core.pagination import PaginatedResponse
from app.modules.admin.schemas import (
    AdminOrganizationOut,
    AdminOrganizationToggleRequest,
    AdminOverviewOut,
    AdminSystemHealthOut,
    AdminUserOut,
)
from app.modules.notifications.models import Notification, OutboxEvent
from app.modules.organizations.models import Organization
from app.modules.patients.models import Patient
from app.modules.reminders.models import Reminder
from app.modules.subscriptions.models import OrganizationSubscription, SubscriptionPlan
from app.modules.users.models import User

router = APIRouter(prefix="/admin", tags=["Platform Super Admin"])


@router.get("/overview", response_model=AdminOverviewOut, summary="Platform-wide SaaS metrics")
async def get_admin_overview(
    _admin: User = Depends(require_superadmin),
    db: AsyncSession = Depends(get_db),
) -> AdminOverviewOut:
    total_orgs = (await db.execute(select(func.count(Organization.id)))).scalar_one()
    active_orgs = (
        await db.execute(
            select(func.count(Organization.id)).where(Organization.is_active.is_(True))
        )
    ).scalar_one()
    total_users = (await db.execute(select(func.count(User.id)))).scalar_one()
    total_patients = (
        await db.execute(select(func.count(Patient.id)).where(Patient.archived_at.is_(None)))
    ).scalar_one()
    total_sent = (
        await db.execute(
            select(func.count(Notification.id)).where(
                Notification.status.in_(["sent", "delivered", "read"])
            )
        )
    ).scalar_one()
    sub_rows = (
        await db.execute(
            select(
                OrganizationSubscription.status, func.count(OrganizationSubscription.id)
            ).group_by(OrganizationSubscription.status)
        )
    ).all()

    return AdminOverviewOut(
        total_organizations=total_orgs,
        active_organizations=active_orgs,
        total_users=total_users,
        total_patients=total_patients,
        total_notifications_sent=total_sent,
        subscription_status_counts={st: cnt for st, cnt in sub_rows},
    )


@router.get(
    "/organizations",
    response_model=PaginatedResponse[AdminOrganizationOut],
    summary="List all tenant organizations",
)
async def get_admin_organizations(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    _admin: User = Depends(require_superadmin),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[AdminOrganizationOut]:
    total = (await db.execute(select(func.count(Organization.id)))).scalar_one()
    stmt = (
        select(Organization, OrganizationSubscription.status, SubscriptionPlan.name)
        .outerjoin(
            OrganizationSubscription,
            OrganizationSubscription.organization_id == Organization.id,
        )
        .outerjoin(SubscriptionPlan, SubscriptionPlan.id == OrganizationSubscription.plan_id)
        .order_by(Organization.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = (await db.execute(stmt)).all()
    return PaginatedResponse(
        items=[
            AdminOrganizationOut(
                id=org.id,
                name=org.name,
                slug=org.slug,
                industry=org.industry,
                facility_type=org.facility_type,
                country=org.country,
                timezone=org.timezone,
                is_active=org.is_active,
                subscription_status=sub_status,
                plan_name=plan_name,
                created_at=org.created_at,
            )
            for org, sub_status, plan_name in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.patch(
    "/organizations/{organization_id}",
    response_model=AdminOrganizationOut,
    summary="Activate or suspend a tenant organization",
)
async def toggle_admin_organization(
    organization_id: UUID,
    payload: AdminOrganizationToggleRequest,
    _admin: User = Depends(require_superadmin),
    db: AsyncSession = Depends(get_db),
) -> AdminOrganizationOut:
    org = (
        await db.execute(select(Organization).where(Organization.id == organization_id))
    ).scalar_one_or_none()
    if org is None:
        raise NotFoundError("Organization not found")
    org.is_active = payload.is_active
    await db.commit()
    await db.refresh(org)
    return AdminOrganizationOut(
        id=org.id,
        name=org.name,
        slug=org.slug,
        industry=org.industry,
        facility_type=org.facility_type,
        country=org.country,
        timezone=org.timezone,
        is_active=org.is_active,
        created_at=org.created_at,
    )


@router.get(
    "/users",
    response_model=PaginatedResponse[AdminUserOut],
    summary="List all platform users",
)
async def get_admin_users(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    _admin: User = Depends(require_superadmin),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[AdminUserOut]:
    total = (await db.execute(select(func.count(User.id)))).scalar_one()
    rows = (
        (
            await db.execute(
                select(User)
                .order_by(User.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        .scalars()
        .all()
    )
    return PaginatedResponse(
        items=[
            AdminUserOut(
                id=u.id,
                email=u.email,
                full_name=u.full_name,
                is_active=u.is_active,
                is_email_verified=u.is_email_verified,
                is_superadmin=u.is_superadmin,
                last_login_at=u.last_login_at,
                created_at=u.created_at,
            )
            for u in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/system-health", response_model=AdminSystemHealthOut, summary="System queue & health")
async def get_admin_system_health(
    _admin: User = Depends(require_superadmin),
    db: AsyncSession = Depends(get_db),
) -> AdminSystemHealthOut:
    settings = get_settings()
    db_ok = True
    try:
        await db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    redis_ok = True
    if settings.environment != "test":
        try:
            r = Redis.from_url(settings.redis_url, socket_connect_timeout=1.5)
            await r.ping()
            await r.aclose()
        except Exception:
            redis_ok = False

    pending_outbox = (
        await db.execute(select(func.count(OutboxEvent.id)).where(OutboxEvent.status == "pending"))
    ).scalar_one()
    pending_reminders = (
        await db.execute(select(func.count(Reminder.id)).where(Reminder.status == "pending"))
    ).scalar_one()
    failed_notifs = (
        await db.execute(select(func.count(Notification.id)).where(Notification.status == "failed"))
    ).scalar_one()

    return AdminSystemHealthOut(
        database_ok=db_ok,
        redis_ok=redis_ok,
        pending_outbox_events=pending_outbox,
        pending_reminders=pending_reminders,
        failed_notifications=failed_notifs,
        checked_at=datetime.now(UTC),
    )
