"""Async API service for notification history, previews, manual queueing, and templates."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import NotFoundError, ValidationAppError
from app.core.pagination import PaginatedResponse
from app.core.tenant_context import TenantContext
from app.modules.audit.service import record_audit_event
from app.modules.notifications.models import (
    Notification,
    NotificationAttempt,
    NotificationTemplate,
    OutboxEvent,
)
from app.modules.notifications.schemas import (
    NotificationAttemptOut,
    NotificationOut,
    NotificationPreviewOut,
    NotificationPreviewRequest,
    NotificationSendRequest,
    NotificationTemplateOut,
    NotificationTemplateUpsertRequest,
    ReminderOut,
)
from app.modules.notifications.templates import get_default_template, render_template_text
from app.modules.organizations.models import Organization
from app.modules.patients.models import Patient
from app.modules.patients.service import get_patient_or_404
from app.modules.reminders.models import Reminder


def _to_notification_out(n: Notification, patient_name: str | None = None) -> NotificationOut:
    return NotificationOut(
        id=n.id,
        organization_id=n.organization_id,
        patient_id=n.patient_id,
        patient_name=patient_name,
        reminder_id=n.reminder_id,
        appointment_id=n.appointment_id,
        follow_up_id=n.follow_up_id,
        medication_schedule_id=n.medication_schedule_id,
        notification_type=n.notification_type,
        channel=n.channel,
        language=n.language,
        status=n.status,
        provider_name=n.provider_name,
        provider_message_id=n.provider_message_id,
        retry_count=n.retry_count,
        scheduled_for=n.scheduled_for,
        sent_at=n.sent_at,
        delivered_at=n.delivered_at,
        read_at=n.read_at,
        failed_at=n.failed_at,
        last_error_code=n.last_error_code,
        last_error_message=n.last_error_message,
        created_at=n.created_at,
    )


async def preview_notification(
    db: AsyncSession, ctx: TenantContext, payload: NotificationPreviewRequest
) -> NotificationPreviewOut:
    org = (
        await db.execute(select(Organization).where(Organization.id == ctx.organization_id))
    ).scalar_one()

    custom = (
        await db.execute(
            select(NotificationTemplate).where(
                NotificationTemplate.organization_id == ctx.organization_id,
                NotificationTemplate.template_type == payload.notification_type,
                NotificationTemplate.channel == payload.channel,
                NotificationTemplate.language == payload.language,
                NotificationTemplate.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()

    if custom is not None:
        tpl_name = custom.whatsapp_template_name
        body_tpl = custom.body_template
    else:
        default = get_default_template(payload.notification_type, payload.language)
        tpl_name = default["whatsapp_template_name"]
        body_tpl = default["body"]

    merged_vars = {
        "organization_name": org.name,
        "patient_name": "Patient Name",
        "clinic_location": org.name,
        "scheduled_at": "2026-12-05 09:00",
        "reason": "Follow-up visit",
        "medication_name": "Medication",
        "instructions": "",
        **payload.variables,
    }
    return NotificationPreviewOut(
        notification_type=payload.notification_type,
        channel=payload.channel,
        language=payload.language,
        whatsapp_template_name=tpl_name if payload.channel == "whatsapp" else None,
        rendered_body=render_template_text(body_tpl, merged_vars),
    )


async def queue_manual_notification(
    db: AsyncSession, ctx: TenantContext, payload: NotificationSendRequest
) -> NotificationOut:
    """Queue a notification via transactional outbox (never sending directly in request)."""
    patient = await get_patient_or_404(db, ctx.organization_id, payload.patient_id)
    if patient.consent_status == "opted_out":
        raise ValidationAppError("Patient has opted out of notifications")
    if payload.channel == "whatsapp" and not patient.whatsapp_opt_in:
        raise ValidationAppError("Patient has not opted in to WhatsApp notifications")
    if payload.channel == "sms" and not patient.sms_opt_in:
        raise ValidationAppError("Patient has not opted in to SMS notifications")

    org = (
        await db.execute(select(Organization).where(Organization.id == ctx.organization_id))
    ).scalar_one()

    custom = (
        await db.execute(
            select(NotificationTemplate).where(
                NotificationTemplate.organization_id == ctx.organization_id,
                NotificationTemplate.template_type == payload.notification_type,
                NotificationTemplate.channel == payload.channel,
                NotificationTemplate.language == patient.preferred_language,
                NotificationTemplate.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()

    if custom is not None:
        tpl_name = custom.whatsapp_template_name
        body_tpl = custom.body_template
    else:
        default = get_default_template(payload.notification_type, patient.preferred_language)
        tpl_name = default["whatsapp_template_name"]
        body_tpl = default["body"]

    variables = {
        "patient_name": f"{patient.first_name} {patient.last_name}",
        "organization_name": org.name,
        "clinic_location": org.name,
        **payload.variables,
    }
    rendered = (
        payload.custom_message.strip()
        if payload.custom_message
        else render_template_text(body_tpl, variables)
    )

    now = datetime.now(UTC)
    idem_key = f"manual:{ctx.organization_id}:{patient.id}:{uuid4().hex}"
    notif = Notification(
        organization_id=ctx.organization_id,
        patient_id=patient.id,
        appointment_id=payload.appointment_id,
        follow_up_id=payload.follow_up_id,
        medication_schedule_id=payload.medication_schedule_id,
        notification_type=payload.notification_type,
        channel=payload.channel,
        language=patient.preferred_language,
        recipient_phone=patient.phone_number,
        rendered_body=rendered,
        template_name=tpl_name if payload.channel == "whatsapp" else None,
        template_variables=variables,
        status="queued",
        idempotency_key=idem_key,
        scheduled_for=now,
        max_retries=get_settings().notification_max_retries,
    )
    db.add(notif)
    await db.flush()

    db.add(
        OutboxEvent(
            organization_id=ctx.organization_id,
            event_type="notification.deliver",
            aggregate_type="notification",
            aggregate_id=notif.id,
            payload={"notification_id": str(notif.id), "organization_id": str(ctx.organization_id)},
            idempotency_key=f"outbox:{idem_key}",
            status="pending",
            available_at=now,
        )
    )
    await record_audit_event(
        db,
        action="notification.queued",
        resource_type="notification",
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user_id,
        resource_id=notif.id,
        metadata={"channel": payload.channel, "type": payload.notification_type},
    )
    await db.commit()
    await db.refresh(notif)
    return _to_notification_out(notif, patient_name=f"{patient.first_name} {patient.last_name}")


async def list_notifications(
    db: AsyncSession,
    ctx: TenantContext,
    *,
    patient_id: UUID | None = None,
    channel: str | None = None,
    status_filter: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[NotificationOut]:
    base_stmt = (
        select(Notification, Patient.first_name, Patient.last_name)
        .join(Patient, Patient.id == Notification.patient_id)
        .where(Notification.organization_id == ctx.organization_id)
    )
    if patient_id:
        base_stmt = base_stmt.where(Notification.patient_id == patient_id)
    if channel:
        base_stmt = base_stmt.where(Notification.channel == channel)
    if status_filter:
        base_stmt = base_stmt.where(Notification.status == status_filter)

    total = (await db.execute(select(func.count()).select_from(base_stmt.subquery()))).scalar_one()

    rows = (
        await db.execute(
            base_stmt.order_by(Notification.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()

    return PaginatedResponse(
        items=[_to_notification_out(n, patient_name=f"{first} {last}") for n, first, last in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


async def list_notification_attempts(
    db: AsyncSession, ctx: TenantContext, notification_id: UUID
) -> list[NotificationAttemptOut]:
    notif = (
        await db.execute(
            select(Notification.id).where(
                Notification.id == notification_id,
                Notification.organization_id == ctx.organization_id,
            )
        )
    ).scalar_one_or_none()
    if notif is None:
        raise NotFoundError("Notification not found")

    rows = (
        (
            await db.execute(
                select(NotificationAttempt)
                .where(
                    NotificationAttempt.organization_id == ctx.organization_id,
                    NotificationAttempt.notification_id == notification_id,
                )
                .order_by(NotificationAttempt.attempt_number.asc())
            )
        )
        .scalars()
        .all()
    )
    return [
        NotificationAttemptOut(
            id=a.id,
            attempt_number=a.attempt_number,
            provider_name=a.provider_name,
            status=a.status,
            provider_message_id=a.provider_message_id,
            http_status_code=a.http_status_code,
            error_code=a.error_code,
            error_message=a.error_message,
            attempted_at=a.attempted_at,
        )
        for a in rows
    ]


async def list_templates(db: AsyncSession, ctx: TenantContext) -> list[NotificationTemplateOut]:
    custom_rows = (
        (
            await db.execute(
                select(NotificationTemplate)
                .where(NotificationTemplate.organization_id == ctx.organization_id)
                .order_by(
                    NotificationTemplate.template_type.asc(), NotificationTemplate.language.asc()
                )
            )
        )
        .scalars()
        .all()
    )

    custom_map = {(t.template_type, t.channel, t.language): t for t in custom_rows}

    items: list[NotificationTemplateOut] = []
    for ntype in (
        "appointment_confirmation",
        "appointment_reminder",
        "followup_reminder",
        "medication_reminder",
        "appointment_cancellation",
        "appointment_rescheduling",
    ):
        for lang in ("en", "so", "ar"):
            for channel in ("whatsapp", "sms"):
                existing = custom_map.get((ntype, channel, lang))
                if existing is not None:
                    items.append(
                        NotificationTemplateOut(
                            id=existing.id,
                            template_type=existing.template_type,
                            channel=existing.channel,
                            language=existing.language,
                            whatsapp_template_name=existing.whatsapp_template_name,
                            body_template=existing.body_template,
                            is_active=existing.is_active,
                            is_default=False,
                        )
                    )
                else:
                    default = get_default_template(ntype, lang)
                    items.append(
                        NotificationTemplateOut(
                            id=None,
                            template_type=ntype,
                            channel=channel,
                            language=lang,
                            whatsapp_template_name=(
                                default["whatsapp_template_name"] if channel == "whatsapp" else None
                            ),
                            body_template=default["body"],
                            is_active=True,
                            is_default=True,
                        )
                    )
    return items


async def upsert_template(
    db: AsyncSession, ctx: TenantContext, payload: NotificationTemplateUpsertRequest
) -> NotificationTemplateOut:
    existing = (
        await db.execute(
            select(NotificationTemplate).where(
                NotificationTemplate.organization_id == ctx.organization_id,
                NotificationTemplate.template_type == payload.template_type,
                NotificationTemplate.channel == payload.channel,
                NotificationTemplate.language == payload.language,
            )
        )
    ).scalar_one_or_none()

    if existing is None:
        existing = NotificationTemplate(
            organization_id=ctx.organization_id,
            template_type=payload.template_type,
            channel=payload.channel,
            language=payload.language,
            whatsapp_template_name=payload.whatsapp_template_name,
            body_template=payload.body_template,
            is_active=payload.is_active,
        )
        db.add(existing)
    else:
        existing.whatsapp_template_name = payload.whatsapp_template_name
        existing.body_template = payload.body_template
        existing.is_active = payload.is_active

    await db.commit()
    await db.refresh(existing)
    return NotificationTemplateOut(
        id=existing.id,
        template_type=existing.template_type,
        channel=existing.channel,
        language=existing.language,
        whatsapp_template_name=existing.whatsapp_template_name,
        body_template=existing.body_template,
        is_active=existing.is_active,
        is_default=False,
    )


async def list_reminders(
    db: AsyncSession,
    ctx: TenantContext,
    *,
    status_filter: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[ReminderOut]:
    base_stmt = select(Reminder).where(Reminder.organization_id == ctx.organization_id)
    if status_filter:
        base_stmt = base_stmt.where(Reminder.status == status_filter)

    total = (await db.execute(select(func.count()).select_from(base_stmt.subquery()))).scalar_one()

    rows = (
        (
            await db.execute(
                base_stmt.order_by(Reminder.scheduled_for.asc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        .scalars()
        .all()
    )

    return PaginatedResponse(
        items=[
            ReminderOut(
                id=r.id,
                patient_id=r.patient_id,
                appointment_id=r.appointment_id,
                follow_up_id=r.follow_up_id,
                medication_schedule_id=r.medication_schedule_id,
                reminder_type=r.reminder_type,
                scheduled_for=r.scheduled_for,
                status=r.status,
                dispatched_at=r.dispatched_at,
                cancelled_reason=r.cancelled_reason,
            )
            for r in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
    )
