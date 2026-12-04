"""Organization dashboard metrics and operational reporting service."""

from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.tenant_context import TenantContext
from app.modules.appointments.models import Appointment
from app.modules.followups.models import FollowUp
from app.modules.medications.models import MedicationSchedule
from app.modules.notifications.models import Notification
from app.modules.organizations.models import Organization
from app.modules.patients.models import Patient
from app.modules.reports.schemas import (
    ChannelStatusCount,
    DashboardMetricsOut,
    ReportsOverviewOut,
)


async def get_dashboard_metrics(db: AsyncSession, ctx: TenantContext) -> DashboardMetricsOut:
    org = (
        await db.execute(select(Organization).where(Organization.id == ctx.organization_id))
    ).scalar_one()
    tz = ZoneInfo(org.timezone or "UTC")
    now_utc = datetime.now(UTC)
    local_today = now_utc.astimezone(tz).date()
    today_start_utc = datetime.combine(local_today, time.min, tzinfo=tz).astimezone(UTC)
    today_end_utc = datetime.combine(
        local_today + timedelta(days=1), time.min, tzinfo=tz
    ).astimezone(UTC)

    total_patients = (
        await db.execute(
            select(func.count(Patient.id)).where(
                Patient.organization_id == ctx.organization_id,
                Patient.archived_at.is_(None),
            )
        )
    ).scalar_one()

    todays_appointments = (
        await db.execute(
            select(func.count(Appointment.id)).where(
                Appointment.organization_id == ctx.organization_id,
                Appointment.archived_at.is_(None),
                Appointment.scheduled_at >= today_start_utc,
                Appointment.scheduled_at < today_end_utc,
                Appointment.status.in_(["scheduled", "confirmed"]),
            )
        )
    ).scalar_one()

    upcoming_appointments = (
        await db.execute(
            select(func.count(Appointment.id)).where(
                Appointment.organization_id == ctx.organization_id,
                Appointment.archived_at.is_(None),
                Appointment.scheduled_at >= now_utc,
                Appointment.status.in_(["scheduled", "confirmed"]),
            )
        )
    ).scalar_one()

    followups_due = (
        await db.execute(
            select(func.count(FollowUp.id)).where(
                FollowUp.organization_id == ctx.organization_id,
                FollowUp.status.in_(["pending", "scheduled"]),
            )
        )
    ).scalar_one()

    missed_appointments = (
        await db.execute(
            select(func.count(Appointment.id)).where(
                Appointment.organization_id == ctx.organization_id,
                Appointment.archived_at.is_(None),
                Appointment.status == "no_show",
            )
        )
    ).scalar_one()

    active_medication_schedules = (
        await db.execute(
            select(func.count(MedicationSchedule.id)).where(
                MedicationSchedule.organization_id == ctx.organization_id,
                MedicationSchedule.archived_at.is_(None),
                MedicationSchedule.status == "active",
            )
        )
    ).scalar_one()

    messages_sent = (
        await db.execute(
            select(func.count(Notification.id)).where(
                Notification.organization_id == ctx.organization_id,
                Notification.status.in_(["sent", "delivered", "read"]),
            )
        )
    ).scalar_one()

    failed_notifications = (
        await db.execute(
            select(func.count(Notification.id)).where(
                Notification.organization_id == ctx.organization_id,
                Notification.status == "failed",
            )
        )
    ).scalar_one()

    return DashboardMetricsOut(
        total_patients=total_patients,
        todays_appointments=todays_appointments,
        upcoming_appointments=upcoming_appointments,
        followups_due=followups_due,
        missed_appointments=missed_appointments,
        active_medication_schedules=active_medication_schedules,
        messages_sent=messages_sent,
        failed_notifications=failed_notifications,
    )


async def get_reports_overview(db: AsyncSession, ctx: TenantContext) -> ReportsOverviewOut:
    dashboard = await get_dashboard_metrics(db, ctx)

    notif_rows = (
        await db.execute(
            select(Notification.channel, Notification.status, func.count(Notification.id))
            .where(Notification.organization_id == ctx.organization_id)
            .group_by(Notification.channel, Notification.status)
        )
    ).all()

    appt_rows = (
        await db.execute(
            select(Appointment.status, func.count(Appointment.id))
            .where(
                Appointment.organization_id == ctx.organization_id,
                Appointment.archived_at.is_(None),
            )
            .group_by(Appointment.status)
        )
    ).all()

    return ReportsOverviewOut(
        dashboard=dashboard,
        notification_breakdown=[
            ChannelStatusCount(channel=ch, status=st, count=cnt) for ch, st, cnt in notif_rows
        ],
        appointment_status_counts={st: cnt for st, cnt in appt_rows},
    )
