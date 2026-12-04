"""Follow-up scheduling and reminder lifecycle service."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.core.pagination import PaginatedResponse
from app.core.tenant_context import TenantContext
from app.modules.appointments.models import Appointment
from app.modules.appointments.service import _normalize_to_utc, _validate_staff_member
from app.modules.audit.service import record_audit_event
from app.modules.followups.models import FollowUp
from app.modules.followups.schemas import (
    FollowUpCreateRequest,
    FollowUpOut,
    FollowUpUpdateRequest,
)
from app.modules.organizations.models import Organization
from app.modules.patients.models import Patient
from app.modules.patients.service import get_patient_or_404
from app.modules.reminders.models import Reminder


def _to_followup_out(fu: FollowUp, patient_name: str | None = None) -> FollowUpOut:
    return FollowUpOut(
        id=fu.id,
        organization_id=fu.organization_id,
        patient_id=fu.patient_id,
        patient_name=patient_name,
        appointment_id=fu.appointment_id,
        assigned_staff_user_id=fu.assigned_staff_user_id,
        created_by_user_id=fu.created_by_user_id,
        reason=fu.reason,
        due_at=fu.due_at,
        timezone=fu.timezone,
        status=fu.status,
        notes=fu.notes,
        completed_at=fu.completed_at,
        created_at=fu.created_at,
        updated_at=fu.updated_at,
    )


async def create_followup(
    db: AsyncSession, ctx: TenantContext, payload: FollowUpCreateRequest
) -> FollowUpOut:
    patient = await get_patient_or_404(db, ctx.organization_id, payload.patient_id)
    await _validate_staff_member(db, ctx.organization_id, payload.assigned_staff_user_id)

    if payload.appointment_id is not None:
        appt = (
            await db.execute(
                select(Appointment.id).where(
                    Appointment.id == payload.appointment_id,
                    Appointment.organization_id == ctx.organization_id,
                )
            )
        ).scalar_one_or_none()
        if appt is None:
            raise NotFoundError("Linked appointment not found in this organization")

    org = (
        await db.execute(select(Organization).where(Organization.id == ctx.organization_id))
    ).scalar_one()
    tz_name = payload.timezone or org.timezone
    due_utc = _normalize_to_utc(payload.due_at, tz_name)

    fu = FollowUp(
        organization_id=ctx.organization_id,
        patient_id=patient.id,
        appointment_id=payload.appointment_id,
        assigned_staff_user_id=payload.assigned_staff_user_id,
        created_by_user_id=ctx.user_id,
        reason=payload.reason.strip(),
        due_at=due_utc,
        timezone=tz_name,
        status="pending",
        notes=payload.notes,
    )
    db.add(fu)
    await db.flush()

    now = datetime.now(UTC)
    remind_at = due_utc - timedelta(hours=24)
    if remind_at <= now:
        remind_at = due_utc
    db.add(
        Reminder(
            organization_id=ctx.organization_id,
            patient_id=patient.id,
            follow_up_id=fu.id,
            reminder_type="followup_reminder",
            scheduled_for=remind_at,
            status="pending",
            idempotency_key=f"followup_rem:{fu.id}",
        )
    )
    await record_audit_event(
        db,
        action="followup.created",
        resource_type="follow_up",
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user_id,
        resource_id=fu.id,
    )
    await db.commit()
    await db.refresh(fu)
    return _to_followup_out(fu, patient_name=f"{patient.first_name} {patient.last_name}")


async def list_followups(
    db: AsyncSession,
    ctx: TenantContext,
    *,
    patient_id: UUID | None = None,
    status_filter: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[FollowUpOut]:
    base_stmt = (
        select(FollowUp, Patient.first_name, Patient.last_name)
        .join(Patient, Patient.id == FollowUp.patient_id)
        .where(FollowUp.organization_id == ctx.organization_id)
    )
    if patient_id:
        base_stmt = base_stmt.where(FollowUp.patient_id == patient_id)
    if status_filter:
        base_stmt = base_stmt.where(FollowUp.status == status_filter)

    total = (await db.execute(select(func.count()).select_from(base_stmt.subquery()))).scalar_one()

    rows = (
        await db.execute(
            base_stmt.order_by(FollowUp.due_at.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()

    return PaginatedResponse(
        items=[_to_followup_out(fu, patient_name=f"{first} {last}") for fu, first, last in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


async def update_followup(
    db: AsyncSession,
    ctx: TenantContext,
    followup_id: UUID,
    payload: FollowUpUpdateRequest,
) -> FollowUpOut:
    row = (
        await db.execute(
            select(FollowUp, Patient.first_name, Patient.last_name)
            .join(Patient, Patient.id == FollowUp.patient_id)
            .where(FollowUp.id == followup_id, FollowUp.organization_id == ctx.organization_id)
        )
    ).first()
    if row is None:
        raise NotFoundError("Follow-up not found")

    fu, first, last = row
    data = payload.model_dump(exclude_unset=True)
    if "due_at" in data and data["due_at"] is not None:
        data["due_at"] = _normalize_to_utc(data["due_at"], fu.timezone)

    for k, v in data.items():
        setattr(fu, k, v)

    if fu.status == "completed" and fu.completed_at is None:
        fu.completed_at = datetime.now(UTC)

    if fu.status in ("completed", "cancelled", "missed"):
        await db.execute(
            update(Reminder)
            .where(
                Reminder.organization_id == ctx.organization_id,
                Reminder.follow_up_id == fu.id,
                Reminder.status == "pending",
            )
            .values(status="cancelled", cancelled_reason=f"followup_{fu.status}")
        )

    await db.commit()
    await db.refresh(fu)
    return _to_followup_out(fu, patient_name=f"{first} {last}")
