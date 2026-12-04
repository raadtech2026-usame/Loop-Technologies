"""Medication schedule service with DST/timezone-aware daily reminder materialization."""

from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.core.pagination import PaginatedResponse
from app.core.tenant_context import TenantContext
from app.modules.audit.service import record_audit_event
from app.modules.medications.models import Medication, MedicationSchedule
from app.modules.medications.schemas import (
    MedicationCatalogCreateRequest,
    MedicationCatalogOut,
    MedicationScheduleCreateRequest,
    MedicationScheduleOut,
    MedicationScheduleUpdateRequest,
)
from app.modules.organizations.models import Organization
from app.modules.patients.models import Patient
from app.modules.patients.service import get_patient_or_404
from app.modules.reminders.models import Reminder


def compute_utc_reminder_slots(
    *,
    schedule_id: UUID,
    start_date: date,
    end_date: date,
    reminder_times: list[str],
    tz_name: str,
    window_start_utc: datetime,
    window_end_utc: datetime,
) -> list[tuple[datetime, str]]:
    """Compute UTC trigger timestamps and idempotency keys for a medication schedule window.

    Explicitly converts local clinic/patient wall-clock times (e.g. 08:00, 14:00, 20:00)
    using the schedule's IANA ZoneInfo so DST transitions are handled accurately.
    """
    try:
        tz = ZoneInfo(tz_name)
    except ZoneInfoNotFoundError as exc:
        raise ValidationAppError(f"Invalid IANA timezone: {tz_name}") from exc

    local_start_date = max(start_date, window_start_utc.astimezone(tz).date())
    local_end_date = min(end_date, window_end_utc.astimezone(tz).date())
    if local_end_date < local_start_date:
        return []

    slots: list[tuple[datetime, str]] = []
    current_day = local_start_date
    while current_day <= local_end_date:
        for hhmm in reminder_times:
            hour_str, min_str = hhmm.split(":")
            local_dt = datetime.combine(
                current_day,
                time(hour=int(hour_str), minute=int(min_str)),
                tzinfo=tz,
            )
            utc_dt = local_dt.astimezone(UTC)
            if window_start_utc <= utc_dt <= window_end_utc:
                idem_key = f"med_rem:{schedule_id}:{current_day.isoformat()}:{hhmm}"
                slots.append((utc_dt, idem_key))
        current_day += timedelta(days=1)
    return slots


def _to_schedule_out(
    sched: MedicationSchedule, patient_name: str | None = None
) -> MedicationScheduleOut:
    return MedicationScheduleOut(
        id=sched.id,
        organization_id=sched.organization_id,
        patient_id=sched.patient_id,
        patient_name=patient_name,
        medication_id=sched.medication_id,
        medication_name=sched.medication_name,
        instructions=sched.instructions,
        start_date=sched.start_date,
        end_date=sched.end_date,
        reminder_times=sched.reminder_times,
        frequency=sched.frequency,
        timezone=sched.timezone,
        status=sched.status,
        created_by_user_id=sched.created_by_user_id,
        created_at=sched.created_at,
        updated_at=sched.updated_at,
    )


async def list_medication_catalog(
    db: AsyncSession, ctx: TenantContext
) -> list[MedicationCatalogOut]:
    rows = (
        (
            await db.execute(
                select(Medication)
                .where(Medication.organization_id == ctx.organization_id)
                .order_by(Medication.name.asc())
            )
        )
        .scalars()
        .all()
    )
    return [
        MedicationCatalogOut(
            id=m.id,
            organization_id=m.organization_id,
            name=m.name,
            default_instructions=m.default_instructions,
            created_at=m.created_at,
        )
        for m in rows
    ]


async def create_medication_catalog_item(
    db: AsyncSession, ctx: TenantContext, payload: MedicationCatalogCreateRequest
) -> MedicationCatalogOut:
    name_clean = payload.name.strip()
    existing = (
        await db.execute(
            select(Medication.id).where(
                Medication.organization_id == ctx.organization_id,
                Medication.name == name_clean,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError("Medication name already exists in catalog")

    item = Medication(
        organization_id=ctx.organization_id,
        name=name_clean,
        default_instructions=payload.default_instructions,
    )
    db.add(item)
    await db.commit()
    await db.refresh(item)
    return MedicationCatalogOut(
        id=item.id,
        organization_id=item.organization_id,
        name=item.name,
        default_instructions=item.default_instructions,
        created_at=item.created_at,
    )


async def create_medication_schedule(
    db: AsyncSession, ctx: TenantContext, payload: MedicationScheduleCreateRequest
) -> MedicationScheduleOut:
    patient = await get_patient_or_404(db, ctx.organization_id, payload.patient_id)
    if payload.medication_id is not None:
        med = (
            await db.execute(
                select(Medication.id).where(
                    Medication.id == payload.medication_id,
                    Medication.organization_id == ctx.organization_id,
                )
            )
        ).scalar_one_or_none()
        if med is None:
            raise NotFoundError("Medication catalog entry not found")

    org = (
        await db.execute(select(Organization).where(Organization.id == ctx.organization_id))
    ).scalar_one()
    tz_name = payload.timezone or org.timezone
    try:
        ZoneInfo(tz_name)
    except ZoneInfoNotFoundError as exc:
        raise ValidationAppError(f"Invalid IANA timezone: {tz_name}") from exc

    sched = MedicationSchedule(
        organization_id=ctx.organization_id,
        patient_id=patient.id,
        medication_id=payload.medication_id,
        medication_name=payload.medication_name.strip(),
        instructions=payload.instructions,
        start_date=payload.start_date,
        end_date=payload.end_date,
        reminder_times=payload.reminder_times,
        frequency=payload.frequency,
        timezone=tz_name,
        status="active",
        created_by_user_id=ctx.user_id,
    )
    db.add(sched)
    await db.flush()

    now = datetime.now(UTC)
    slots = compute_utc_reminder_slots(
        schedule_id=sched.id,
        start_date=sched.start_date,
        end_date=sched.end_date,
        reminder_times=sched.reminder_times,
        tz_name=sched.timezone,
        window_start_utc=now,
        window_end_utc=now + timedelta(hours=48),
    )
    for scheduled_for, idem_key in slots:
        db.add(
            Reminder(
                organization_id=ctx.organization_id,
                patient_id=patient.id,
                medication_schedule_id=sched.id,
                reminder_type="medication_reminder",
                scheduled_for=scheduled_for,
                status="pending",
                idempotency_key=idem_key,
            )
        )

    await record_audit_event(
        db,
        action="medication_schedule.created",
        resource_type="medication_schedule",
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user_id,
        resource_id=sched.id,
    )
    await db.commit()
    await db.refresh(sched)
    return _to_schedule_out(sched, patient_name=f"{patient.first_name} {patient.last_name}")


async def list_medication_schedules(
    db: AsyncSession,
    ctx: TenantContext,
    *,
    patient_id: UUID | None = None,
    status_filter: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[MedicationScheduleOut]:
    base_stmt = (
        select(MedicationSchedule, Patient.first_name, Patient.last_name)
        .join(Patient, Patient.id == MedicationSchedule.patient_id)
        .where(
            MedicationSchedule.organization_id == ctx.organization_id,
            MedicationSchedule.archived_at.is_(None),
        )
    )
    if patient_id:
        base_stmt = base_stmt.where(MedicationSchedule.patient_id == patient_id)
    if status_filter:
        base_stmt = base_stmt.where(MedicationSchedule.status == status_filter)

    total = (await db.execute(select(func.count()).select_from(base_stmt.subquery()))).scalar_one()

    rows = (
        await db.execute(
            base_stmt.order_by(MedicationSchedule.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()

    return PaginatedResponse(
        items=[_to_schedule_out(s, patient_name=f"{first} {last}") for s, first, last in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


async def update_medication_schedule(
    db: AsyncSession,
    ctx: TenantContext,
    schedule_id: UUID,
    payload: MedicationScheduleUpdateRequest,
) -> MedicationScheduleOut:
    row = (
        await db.execute(
            select(MedicationSchedule, Patient.first_name, Patient.last_name)
            .join(Patient, Patient.id == MedicationSchedule.patient_id)
            .where(
                MedicationSchedule.id == schedule_id,
                MedicationSchedule.organization_id == ctx.organization_id,
                MedicationSchedule.archived_at.is_(None),
            )
        )
    ).first()
    if row is None:
        raise NotFoundError("Medication schedule not found")

    sched, first, last = row
    data = payload.model_dump(exclude_unset=True)
    if "end_date" in data and data["end_date"] is not None and data["end_date"] < sched.start_date:
        raise ValidationAppError("end_date must be on or after start_date")

    for k, v in data.items():
        setattr(sched, k, v)

    if sched.status in ("paused", "completed", "cancelled"):
        await db.execute(
            update(Reminder)
            .where(
                Reminder.organization_id == ctx.organization_id,
                Reminder.medication_schedule_id == sched.id,
                Reminder.status == "pending",
            )
            .values(status="cancelled", cancelled_reason=f"medication_schedule_{sched.status}")
        )

    await record_audit_event(
        db,
        action="medication_schedule.updated",
        resource_type="medication_schedule",
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user_id,
        resource_id=sched.id,
        metadata={"status": sched.status},
    )
    await db.commit()
    await db.refresh(sched)
    return _to_schedule_out(sched, patient_name=f"{first} {last}")
