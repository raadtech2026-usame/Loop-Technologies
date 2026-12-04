"""Appointment service with timezone normalization and durable reminder lifecycle."""

from datetime import UTC, datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.core.pagination import PaginatedResponse
from app.core.tenant_context import TenantContext
from app.modules.appointments.models import Appointment
from app.modules.appointments.schemas import (
    AppointmentCancelRequest,
    AppointmentCreateRequest,
    AppointmentOut,
    AppointmentRescheduleRequest,
    AppointmentUpdateRequest,
)
from app.modules.audit.service import record_audit_event
from app.modules.notifications.models import Notification
from app.modules.organizations.models import Organization, OrganizationMembership
from app.modules.patients.models import Patient
from app.modules.patients.service import get_patient_or_404
from app.modules.reminders.models import Reminder
from app.modules.users.models import User


def _normalize_to_utc(dt: datetime, tz_name: str) -> datetime:
    try:
        tz = ZoneInfo(tz_name)
    except ZoneInfoNotFoundError as exc:
        raise ValidationAppError(f"Invalid IANA timezone: {tz_name}") from exc
    if dt.tzinfo is None:
        return dt.replace(tzinfo=tz).astimezone(UTC)
    return dt.astimezone(UTC)


async def _validate_staff_member(
    db: AsyncSession, organization_id: UUID, staff_user_id: UUID | None
) -> None:
    if staff_user_id is None:
        return
    membership = (
        await db.execute(
            select(OrganizationMembership.id).where(
                OrganizationMembership.organization_id == organization_id,
                OrganizationMembership.user_id == staff_user_id,
                OrganizationMembership.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if membership is None:
        raise ValidationAppError("Assigned staff member does not belong to this organization")


async def _cancel_pending_reminders_for_appointment(
    db: AsyncSession, organization_id: UUID, appointment_id: UUID, reason: str
) -> None:
    await db.execute(
        update(Reminder)
        .where(
            Reminder.organization_id == organization_id,
            Reminder.appointment_id == appointment_id,
            Reminder.status == "pending",
        )
        .values(status="cancelled", cancelled_reason=reason)
    )
    await db.execute(
        update(Notification)
        .where(
            Notification.organization_id == organization_id,
            Notification.appointment_id == appointment_id,
            Notification.status == "queued",
        )
        .values(status="cancelled")
    )


def _schedule_appointment_reminders(
    db: AsyncSession,
    *,
    organization_id: UUID,
    appointment: Appointment,
    include_confirmation: bool = True,
) -> None:
    now = datetime.now(UTC)
    if include_confirmation:
        db.add(
            Reminder(
                organization_id=organization_id,
                patient_id=appointment.patient_id,
                appointment_id=appointment.id,
                reminder_type="appointment_confirmation",
                scheduled_for=now,
                status="pending",
                idempotency_key=f"appt_confirm:{appointment.id}",
            )
        )
    for hours in sorted(set(appointment.reminder_intervals_hours), reverse=True):
        if hours <= 0:
            continue
        remind_at = appointment.scheduled_at - timedelta(hours=hours)
        if remind_at > now:
            db.add(
                Reminder(
                    organization_id=organization_id,
                    patient_id=appointment.patient_id,
                    appointment_id=appointment.id,
                    reminder_type="appointment_reminder",
                    scheduled_for=remind_at,
                    status="pending",
                    idempotency_key=f"appt_rem:{appointment.id}:{hours}h",
                )
            )


def _to_appointment_out(
    appt: Appointment,
    patient_name: str | None = None,
    patient_phone: str | None = None,
    staff_name: str | None = None,
) -> AppointmentOut:
    return AppointmentOut(
        id=appt.id,
        organization_id=appt.organization_id,
        patient_id=appt.patient_id,
        patient_name=patient_name,
        patient_phone=patient_phone,
        assigned_staff_user_id=appt.assigned_staff_user_id,
        assigned_staff_name=staff_name,
        created_by_user_id=appt.created_by_user_id,
        appointment_type=appt.appointment_type,
        status=appt.status,
        scheduled_at=appt.scheduled_at,
        duration_minutes=appt.duration_minutes,
        timezone=appt.timezone,
        clinic_location=appt.clinic_location,
        notes=appt.notes,
        cancellation_reason=appt.cancellation_reason,
        reminder_intervals_hours=appt.reminder_intervals_hours,
        rescheduled_from_id=appt.rescheduled_from_id,
        created_at=appt.created_at,
        updated_at=appt.updated_at,
    )


async def _fetch_enriched_appointment(
    db: AsyncSession, organization_id: UUID, appointment_id: UUID
) -> AppointmentOut:
    stmt = (
        select(
            Appointment,
            Patient.first_name,
            Patient.last_name,
            Patient.phone_number,
            User.full_name,
        )
        .join(Patient, Patient.id == Appointment.patient_id)
        .outerjoin(User, User.id == Appointment.assigned_staff_user_id)
        .where(
            Appointment.id == appointment_id,
            Appointment.organization_id == organization_id,
            Appointment.archived_at.is_(None),
        )
    )
    row = (await db.execute(stmt)).first()
    if row is None:
        raise NotFoundError("Appointment not found")
    appt, first_name, last_name, phone, staff_name = row
    return _to_appointment_out(
        appt,
        patient_name=f"{first_name} {last_name}",
        patient_phone=phone,
        staff_name=staff_name,
    )


async def create_appointment(
    db: AsyncSession, ctx: TenantContext, payload: AppointmentCreateRequest
) -> AppointmentOut:
    patient = await get_patient_or_404(db, ctx.organization_id, payload.patient_id)
    await _validate_staff_member(db, ctx.organization_id, payload.assigned_staff_user_id)

    org = (
        await db.execute(select(Organization).where(Organization.id == ctx.organization_id))
    ).scalar_one()
    tz_name = payload.timezone or org.timezone
    scheduled_utc = _normalize_to_utc(payload.scheduled_at, tz_name)

    appt = Appointment(
        organization_id=ctx.organization_id,
        patient_id=patient.id,
        assigned_staff_user_id=payload.assigned_staff_user_id,
        created_by_user_id=ctx.user_id,
        appointment_type=payload.appointment_type.strip(),
        status="scheduled",
        scheduled_at=scheduled_utc,
        duration_minutes=payload.duration_minutes,
        timezone=tz_name,
        clinic_location=payload.clinic_location,
        notes=payload.notes,
        reminder_intervals_hours=payload.reminder_intervals_hours,
    )
    db.add(appt)
    await db.flush()

    _schedule_appointment_reminders(db, organization_id=ctx.organization_id, appointment=appt)
    await record_audit_event(
        db,
        action="appointment.created",
        resource_type="appointment",
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user_id,
        resource_id=appt.id,
    )
    await db.commit()
    return await _fetch_enriched_appointment(db, ctx.organization_id, appt.id)


async def list_appointments(
    db: AsyncSession,
    ctx: TenantContext,
    *,
    patient_id: UUID | None = None,
    status_filter: str | None = None,
    assigned_staff_user_id: UUID | None = None,
    start_at: datetime | None = None,
    end_at: datetime | None = None,
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[AppointmentOut]:
    base_stmt = (
        select(
            Appointment,
            Patient.first_name,
            Patient.last_name,
            Patient.phone_number,
            User.full_name,
        )
        .join(Patient, Patient.id == Appointment.patient_id)
        .outerjoin(User, User.id == Appointment.assigned_staff_user_id)
        .where(
            Appointment.organization_id == ctx.organization_id,
            Appointment.archived_at.is_(None),
        )
    )
    if patient_id:
        base_stmt = base_stmt.where(Appointment.patient_id == patient_id)
    if status_filter:
        base_stmt = base_stmt.where(Appointment.status == status_filter)
    if assigned_staff_user_id:
        base_stmt = base_stmt.where(Appointment.assigned_staff_user_id == assigned_staff_user_id)
    if start_at:
        base_stmt = base_stmt.where(Appointment.scheduled_at >= start_at.astimezone(UTC))
    if end_at:
        base_stmt = base_stmt.where(Appointment.scheduled_at <= end_at.astimezone(UTC))

    total = (await db.execute(select(func.count()).select_from(base_stmt.subquery()))).scalar_one()

    rows = (
        await db.execute(
            base_stmt.order_by(Appointment.scheduled_at.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()

    return PaginatedResponse(
        items=[
            _to_appointment_out(
                appt,
                patient_name=f"{first} {last}",
                patient_phone=phone,
                staff_name=staff_name,
            )
            for appt, first, last, phone, staff_name in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


async def get_appointment(
    db: AsyncSession, ctx: TenantContext, appointment_id: UUID
) -> AppointmentOut:
    return await _fetch_enriched_appointment(db, ctx.organization_id, appointment_id)


async def update_appointment(
    db: AsyncSession,
    ctx: TenantContext,
    appointment_id: UUID,
    payload: AppointmentUpdateRequest,
) -> AppointmentOut:
    appt = (
        await db.execute(
            select(Appointment).where(
                Appointment.id == appointment_id,
                Appointment.organization_id == ctx.organization_id,
                Appointment.archived_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if appt is None:
        raise NotFoundError("Appointment not found")
    if appt.status in ("cancelled", "rescheduled"):
        raise ConflictError(f"Cannot modify an appointment in status '{appt.status}'")

    data = payload.model_dump(exclude_unset=True)
    if "assigned_staff_user_id" in data:
        await _validate_staff_member(db, ctx.organization_id, data["assigned_staff_user_id"])

    for k, v in data.items():
        setattr(appt, k, v)

    if appt.status in ("completed", "no_show"):
        await _cancel_pending_reminders_for_appointment(
            db, ctx.organization_id, appt.id, f"appointment_{appt.status}"
        )

    await record_audit_event(
        db,
        action="appointment.updated",
        resource_type="appointment",
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user_id,
        resource_id=appt.id,
        metadata={"status": appt.status},
    )
    await db.commit()
    return await _fetch_enriched_appointment(db, ctx.organization_id, appt.id)


async def cancel_appointment(
    db: AsyncSession,
    ctx: TenantContext,
    appointment_id: UUID,
    payload: AppointmentCancelRequest,
) -> AppointmentOut:
    appt = (
        await db.execute(
            select(Appointment).where(
                Appointment.id == appointment_id,
                Appointment.organization_id == ctx.organization_id,
                Appointment.archived_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if appt is None:
        raise NotFoundError("Appointment not found")
    if appt.status == "cancelled":
        return await _fetch_enriched_appointment(db, ctx.organization_id, appt.id)

    appt.status = "cancelled"
    appt.cancellation_reason = payload.reason
    await _cancel_pending_reminders_for_appointment(
        db, ctx.organization_id, appt.id, "appointment_cancelled"
    )
    db.add(
        Reminder(
            organization_id=ctx.organization_id,
            patient_id=appt.patient_id,
            appointment_id=appt.id,
            reminder_type="appointment_cancellation",
            scheduled_for=datetime.now(UTC),
            status="pending",
            idempotency_key=f"appt_cancel:{appt.id}",
        )
    )
    await record_audit_event(
        db,
        action="appointment.cancelled",
        resource_type="appointment",
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user_id,
        resource_id=appt.id,
    )
    await db.commit()
    return await _fetch_enriched_appointment(db, ctx.organization_id, appt.id)


async def reschedule_appointment(
    db: AsyncSession,
    ctx: TenantContext,
    appointment_id: UUID,
    payload: AppointmentRescheduleRequest,
) -> AppointmentOut:
    old_appt = (
        await db.execute(
            select(Appointment).where(
                Appointment.id == appointment_id,
                Appointment.organization_id == ctx.organization_id,
                Appointment.archived_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if old_appt is None:
        raise NotFoundError("Appointment not found")
    if old_appt.status in ("cancelled", "completed"):
        raise ConflictError(f"Cannot reschedule an appointment in status '{old_appt.status}'")

    tz_name = payload.timezone or old_appt.timezone
    new_scheduled_utc = _normalize_to_utc(payload.new_scheduled_at, tz_name)

    old_appt.status = "rescheduled"
    await _cancel_pending_reminders_for_appointment(
        db, ctx.organization_id, old_appt.id, "appointment_rescheduled"
    )

    new_appt = Appointment(
        organization_id=ctx.organization_id,
        patient_id=old_appt.patient_id,
        assigned_staff_user_id=old_appt.assigned_staff_user_id,
        created_by_user_id=ctx.user_id,
        appointment_type=old_appt.appointment_type,
        status="scheduled",
        scheduled_at=new_scheduled_utc,
        duration_minutes=old_appt.duration_minutes,
        timezone=tz_name,
        clinic_location=payload.clinic_location or old_appt.clinic_location,
        notes=payload.notes if payload.notes is not None else old_appt.notes,
        reminder_intervals_hours=(
            payload.reminder_intervals_hours
            if payload.reminder_intervals_hours is not None
            else old_appt.reminder_intervals_hours
        ),
        rescheduled_from_id=old_appt.id,
    )
    db.add(new_appt)
    await db.flush()

    db.add(
        Reminder(
            organization_id=ctx.organization_id,
            patient_id=new_appt.patient_id,
            appointment_id=new_appt.id,
            reminder_type="appointment_rescheduling",
            scheduled_for=datetime.now(UTC),
            status="pending",
            idempotency_key=f"appt_reschedule:{new_appt.id}",
        )
    )
    _schedule_appointment_reminders(
        db,
        organization_id=ctx.organization_id,
        appointment=new_appt,
        include_confirmation=False,
    )
    await record_audit_event(
        db,
        action="appointment.rescheduled",
        resource_type="appointment",
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user_id,
        resource_id=new_appt.id,
        metadata={"previous_appointment_id": str(old_appt.id)},
    )
    await db.commit()
    return await _fetch_enriched_appointment(db, ctx.organization_id, new_appt.id)
