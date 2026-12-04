"""Patient management, consent tracking, and unified history service."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.core.pagination import PaginatedResponse
from app.core.tenant_context import TenantContext
from app.modules.appointments.models import Appointment
from app.modules.audit.service import record_audit_event
from app.modules.followups.models import FollowUp
from app.modules.medications.models import MedicationSchedule
from app.modules.notifications.models import Notification
from app.modules.patients.models import Patient, PatientConsent
from app.modules.patients.schemas import (
    PatientAppointmentHistoryItem,
    PatientConsentCreateRequest,
    PatientConsentOut,
    PatientCreateRequest,
    PatientFollowUpHistoryItem,
    PatientHistoryOut,
    PatientMedicationHistoryItem,
    PatientNotificationHistoryItem,
    PatientOut,
    PatientUpdateRequest,
)


def to_patient_out(patient: Patient) -> PatientOut:
    return PatientOut(
        id=patient.id,
        organization_id=patient.organization_id,
        first_name=patient.first_name,
        last_name=patient.last_name,
        gender=patient.gender,
        date_of_birth=patient.date_of_birth,
        phone_number=patient.phone_number,
        alternative_phone=patient.alternative_phone,
        preferred_language=patient.preferred_language,
        whatsapp_opt_in=patient.whatsapp_opt_in,
        sms_opt_in=patient.sms_opt_in,
        consent_status=patient.consent_status,
        notes=patient.notes,
        created_by_user_id=patient.created_by_user_id,
        created_at=patient.created_at,
        updated_at=patient.updated_at,
        archived_at=patient.archived_at,
    )


async def get_patient_or_404(
    db: AsyncSession, organization_id: UUID, patient_id: UUID, *, include_archived: bool = False
) -> Patient:
    stmt = select(Patient).where(
        Patient.id == patient_id,
        Patient.organization_id == organization_id,
    )
    if not include_archived:
        stmt = stmt.where(Patient.archived_at.is_(None))
    patient = (await db.execute(stmt)).scalar_one_or_none()
    if patient is None:
        raise NotFoundError("Patient not found")
    return patient


async def create_patient(
    db: AsyncSession, ctx: TenantContext, payload: PatientCreateRequest
) -> PatientOut:
    patient = Patient(
        organization_id=ctx.organization_id,
        first_name=payload.first_name.strip(),
        last_name=payload.last_name.strip(),
        gender=payload.gender.strip() if payload.gender else None,
        date_of_birth=payload.date_of_birth,
        phone_number=payload.phone_number,
        alternative_phone=payload.alternative_phone,
        preferred_language=payload.preferred_language,
        whatsapp_opt_in=payload.whatsapp_opt_in if payload.consent_status != "opted_out" else False,
        sms_opt_in=payload.sms_opt_in if payload.consent_status != "opted_out" else False,
        consent_status=payload.consent_status,
        notes=payload.notes,
        created_by_user_id=ctx.user_id,
    )
    db.add(patient)
    await db.flush()

    db.add(
        PatientConsent(
            organization_id=ctx.organization_id,
            patient_id=patient.id,
            channel="all",
            status=patient.consent_status,
            source="staff_registration",
            recorded_by_user_id=ctx.user_id,
            recorded_at=datetime.now(UTC),
        )
    )
    await record_audit_event(
        db,
        action="patient.created",
        resource_type="patient",
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user_id,
        resource_id=patient.id,
    )
    await db.commit()
    await db.refresh(patient)
    return to_patient_out(patient)


async def list_patients(
    db: AsyncSession,
    ctx: TenantContext,
    *,
    search: str | None = None,
    preferred_language: str | None = None,
    consent_status: str | None = None,
    include_archived: bool = False,
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[PatientOut]:
    base_stmt = select(Patient).where(Patient.organization_id == ctx.organization_id)
    if not include_archived:
        base_stmt = base_stmt.where(Patient.archived_at.is_(None))
    if preferred_language:
        base_stmt = base_stmt.where(Patient.preferred_language == preferred_language)
    if consent_status:
        base_stmt = base_stmt.where(Patient.consent_status == consent_status)
    if search and search.strip():
        q = f"%{search.strip()}%"
        base_stmt = base_stmt.where(
            or_(
                Patient.first_name.ilike(q),
                Patient.last_name.ilike(q),
                Patient.phone_number.ilike(q),
                Patient.alternative_phone.ilike(q),
            )
        )

    total = (await db.execute(select(func.count()).select_from(base_stmt.subquery()))).scalar_one()

    rows = (
        (
            await db.execute(
                base_stmt.order_by(Patient.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        .scalars()
        .all()
    )

    return PaginatedResponse(
        items=[to_patient_out(p) for p in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


async def get_patient(db: AsyncSession, ctx: TenantContext, patient_id: UUID) -> PatientOut:
    patient = await get_patient_or_404(db, ctx.organization_id, patient_id, include_archived=True)
    return to_patient_out(patient)


async def update_patient(
    db: AsyncSession, ctx: TenantContext, patient_id: UUID, payload: PatientUpdateRequest
) -> PatientOut:
    patient = await get_patient_or_404(db, ctx.organization_id, patient_id)
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        if isinstance(v, str) and k in ("first_name", "last_name", "gender"):
            v = v.strip()
        setattr(patient, k, v)

    await record_audit_event(
        db,
        action="patient.updated",
        resource_type="patient",
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user_id,
        resource_id=patient.id,
        metadata={"updated_fields": sorted(data.keys())},
    )
    await db.commit()
    await db.refresh(patient)
    return to_patient_out(patient)


async def archive_patient(db: AsyncSession, ctx: TenantContext, patient_id: UUID) -> PatientOut:
    patient = await get_patient_or_404(db, ctx.organization_id, patient_id, include_archived=True)
    if patient.archived_at is None:
        patient.archived_at = datetime.now(UTC)
        await record_audit_event(
            db,
            action="patient.archived",
            resource_type="patient",
            organization_id=ctx.organization_id,
            actor_user_id=ctx.user_id,
            resource_id=patient.id,
        )
        await db.commit()
        await db.refresh(patient)
    return to_patient_out(patient)


async def restore_patient(db: AsyncSession, ctx: TenantContext, patient_id: UUID) -> PatientOut:
    patient = await get_patient_or_404(db, ctx.organization_id, patient_id, include_archived=True)
    patient.archived_at = None
    await record_audit_event(
        db,
        action="patient.restored",
        resource_type="patient",
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user_id,
        resource_id=patient.id,
    )
    await db.commit()
    await db.refresh(patient)
    return to_patient_out(patient)


async def record_patient_consent(
    db: AsyncSession,
    ctx: TenantContext,
    patient_id: UUID,
    payload: PatientConsentCreateRequest,
) -> PatientConsentOut:
    patient = await get_patient_or_404(db, ctx.organization_id, patient_id)
    now = datetime.now(UTC)
    is_opt_in = payload.status == "opted_in"

    if payload.channel in ("whatsapp", "all"):
        patient.whatsapp_opt_in = is_opt_in
    if payload.channel in ("sms", "all"):
        patient.sms_opt_in = is_opt_in

    if payload.channel == "all":
        patient.consent_status = payload.status
    elif not patient.whatsapp_opt_in and not patient.sms_opt_in:
        patient.consent_status = "opted_out"
    elif patient.whatsapp_opt_in or patient.sms_opt_in:
        patient.consent_status = "opted_in"

    consent = PatientConsent(
        organization_id=ctx.organization_id,
        patient_id=patient.id,
        channel=payload.channel,
        status=payload.status,
        source=payload.source,
        recorded_by_user_id=ctx.user_id,
        recorded_at=now,
        notes=payload.notes,
    )
    db.add(consent)
    await record_audit_event(
        db,
        action="patient.consent_recorded",
        resource_type="patient_consent",
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user_id,
        resource_id=patient.id,
        metadata={"channel": payload.channel, "status": payload.status},
    )
    await db.commit()
    await db.refresh(consent)

    return PatientConsentOut(
        id=consent.id,
        patient_id=consent.patient_id,
        channel=consent.channel,
        status=consent.status,
        source=consent.source,
        recorded_by_user_id=consent.recorded_by_user_id,
        recorded_at=consent.recorded_at,
        notes=consent.notes,
    )


async def get_patient_history(
    db: AsyncSession, ctx: TenantContext, patient_id: UUID
) -> PatientHistoryOut:
    patient = await get_patient_or_404(db, ctx.organization_id, patient_id, include_archived=True)

    consents = (
        (
            await db.execute(
                select(PatientConsent)
                .where(
                    PatientConsent.organization_id == ctx.organization_id,
                    PatientConsent.patient_id == patient.id,
                )
                .order_by(PatientConsent.recorded_at.desc())
            )
        )
        .scalars()
        .all()
    )

    appointments = (
        (
            await db.execute(
                select(Appointment)
                .where(
                    Appointment.organization_id == ctx.organization_id,
                    Appointment.patient_id == patient.id,
                    Appointment.archived_at.is_(None),
                )
                .order_by(Appointment.scheduled_at.desc())
                .limit(50)
            )
        )
        .scalars()
        .all()
    )

    follow_ups = (
        (
            await db.execute(
                select(FollowUp)
                .where(
                    FollowUp.organization_id == ctx.organization_id,
                    FollowUp.patient_id == patient.id,
                )
                .order_by(FollowUp.due_at.desc())
                .limit(50)
            )
        )
        .scalars()
        .all()
    )

    medications = (
        (
            await db.execute(
                select(MedicationSchedule)
                .where(
                    MedicationSchedule.organization_id == ctx.organization_id,
                    MedicationSchedule.patient_id == patient.id,
                    MedicationSchedule.archived_at.is_(None),
                )
                .order_by(MedicationSchedule.created_at.desc())
                .limit(50)
            )
        )
        .scalars()
        .all()
    )

    notifications = (
        (
            await db.execute(
                select(Notification)
                .where(
                    Notification.organization_id == ctx.organization_id,
                    Notification.patient_id == patient.id,
                )
                .order_by(Notification.created_at.desc())
                .limit(50)
            )
        )
        .scalars()
        .all()
    )

    return PatientHistoryOut(
        patient=to_patient_out(patient),
        consents=[
            PatientConsentOut(
                id=c.id,
                patient_id=c.patient_id,
                channel=c.channel,
                status=c.status,
                source=c.source,
                recorded_by_user_id=c.recorded_by_user_id,
                recorded_at=c.recorded_at,
                notes=c.notes,
            )
            for c in consents
        ],
        appointments=[
            PatientAppointmentHistoryItem(
                id=a.id,
                appointment_type=a.appointment_type,
                status=a.status,
                scheduled_at=a.scheduled_at,
                clinic_location=a.clinic_location,
                notes=a.notes,
            )
            for a in appointments
        ],
        follow_ups=[
            PatientFollowUpHistoryItem(
                id=f.id,
                reason=f.reason,
                due_at=f.due_at,
                status=f.status,
                notes=f.notes,
            )
            for f in follow_ups
        ],
        medication_schedules=[
            PatientMedicationHistoryItem(
                id=m.id,
                medication_name=m.medication_name,
                frequency=m.frequency,
                reminder_times=m.reminder_times,
                start_date=m.start_date,
                end_date=m.end_date,
                status=m.status,
            )
            for m in medications
        ],
        notifications=[
            PatientNotificationHistoryItem(
                id=n.id,
                notification_type=n.notification_type,
                channel=n.channel,
                status=n.status,
                language=n.language,
                sent_at=n.sent_at,
                delivered_at=n.delivered_at,
                created_at=n.created_at,
            )
            for n in notifications
        ],
    )
