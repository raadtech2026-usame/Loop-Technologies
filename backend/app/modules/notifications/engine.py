"""Durable notification engine: reminder dispatch, outbox, idempotency, and retries."""

import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.security import decrypt_secret
from app.integrations.contracts import DeliveryResult, WhatsAppProvider
from app.integrations.sms.adapters import get_sms_provider
from app.integrations.whatsapp.cloud_client import MetaWhatsAppCloudProvider
from app.modules.appointments.models import Appointment
from app.modules.followups.models import FollowUp
from app.modules.medications.models import MedicationSchedule
from app.modules.notifications.models import (
    Notification,
    NotificationAttempt,
    NotificationTemplate,
    OutboxEvent,
)
from app.modules.notifications.templates import get_default_template, render_template_text
from app.modules.organizations.models import Organization
from app.modules.patients.models import Patient
from app.modules.reminders.models import Reminder
from app.modules.sms.models import SMSIntegration
from app.modules.whatsapp.models import WhatsAppIntegration

logger = get_logger(__name__)


def _resolve_template_sync(
    db: Session,
    *,
    organization_id: UUID,
    notification_type: str,
    channel: str,
    language: str,
) -> tuple[str | None, str]:
    custom = (
        db.execute(
            select(NotificationTemplate).where(
                NotificationTemplate.organization_id == organization_id,
                NotificationTemplate.template_type == notification_type,
                NotificationTemplate.channel == channel,
                NotificationTemplate.language == language,
                NotificationTemplate.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if custom is not None:
        return custom.whatsapp_template_name, custom.body_template

    default = get_default_template(notification_type, language)
    return default["whatsapp_template_name"], default["body"]


def _build_reminder_variables(
    db: Session,
    reminder: Reminder,
    org: Organization,
    patient: Patient,
) -> tuple[dict[str, Any], bool]:
    """Assemble template variables and check whether source entity is still eligible."""
    vars_dict: dict[str, Any] = {
        "patient_name": f"{patient.first_name} {patient.last_name}",
        "organization_name": org.name,
        "clinic_location": org.name,
    }
    if reminder.appointment_id is not None:
        appt = db.execute(
            select(Appointment).where(
                Appointment.id == reminder.appointment_id,
                Appointment.organization_id == reminder.organization_id,
            )
        ).scalar_one_or_none()
        if appt is None or appt.archived_at is not None:
            return vars_dict, False
        if reminder.reminder_type in ("appointment_confirmation", "appointment_reminder") and (
            appt.status in ("cancelled", "rescheduled", "completed", "no_show")
        ):
            return vars_dict, False
        tz = ZoneInfo(appt.timezone or org.timezone)
        local_dt = appt.scheduled_at.astimezone(tz)
        vars_dict["scheduled_at"] = local_dt.strftime("%Y-%m-%d %H:%M %Z")
        vars_dict["clinic_location"] = appt.clinic_location or org.name
        return vars_dict, True

    if reminder.follow_up_id is not None:
        fu = db.execute(
            select(FollowUp).where(
                FollowUp.id == reminder.follow_up_id,
                FollowUp.organization_id == reminder.organization_id,
            )
        ).scalar_one_or_none()
        if fu is None or fu.status in ("completed", "cancelled", "missed"):
            return vars_dict, False
        tz = ZoneInfo(fu.timezone or org.timezone)
        vars_dict["scheduled_at"] = fu.due_at.astimezone(tz).strftime("%Y-%m-%d %H:%M %Z")
        vars_dict["reason"] = fu.reason
        return vars_dict, True

    if reminder.medication_schedule_id is not None:
        sched = db.execute(
            select(MedicationSchedule).where(
                MedicationSchedule.id == reminder.medication_schedule_id,
                MedicationSchedule.organization_id == reminder.organization_id,
            )
        ).scalar_one_or_none()
        if sched is None or sched.archived_at is not None or sched.status != "active":
            return vars_dict, False
        vars_dict["medication_name"] = sched.medication_name
        vars_dict["instructions"] = sched.instructions or ""
        return vars_dict, True

    return vars_dict, True


def dispatch_due_reminders_sync(db: Session, *, limit: int = 100) -> int:
    """Materialize Notifications + OutboxEvents for all due pending Reminders."""
    now = datetime.now(UTC)
    due_reminders = (
        (
            db.execute(
                select(Reminder)
                .where(Reminder.status == "pending", Reminder.scheduled_for <= now)
                .order_by(Reminder.scheduled_for.asc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )

    dispatched_count = 0
    for rem in due_reminders:
        patient = db.execute(
            select(Patient).where(
                Patient.id == rem.patient_id,
                Patient.organization_id == rem.organization_id,
                Patient.archived_at.is_(None),
            )
        ).scalar_one_or_none()
        org = db.execute(
            select(Organization).where(Organization.id == rem.organization_id)
        ).scalar_one_or_none()

        if patient is None or org is None or patient.consent_status == "opted_out":
            rem.status = "skipped"
            rem.cancelled_reason = "patient_opted_out_or_unavailable"
            continue

        variables, eligible = _build_reminder_variables(db, rem, org, patient)
        if not eligible:
            rem.status = "cancelled"
            rem.cancelled_reason = "source_entity_not_eligible"
            continue

        wa_conn = db.execute(
            select(WhatsAppIntegration).where(
                WhatsAppIntegration.organization_id == rem.organization_id,
                WhatsAppIntegration.connection_status == "connected",
            )
        ).scalar_one_or_none()
        sms_conn = db.execute(
            select(SMSIntegration).where(
                SMSIntegration.organization_id == rem.organization_id,
                SMSIntegration.is_enabled.is_(True),
            )
        ).scalar_one_or_none()

        channels: list[str] = []
        if patient.whatsapp_opt_in and wa_conn is not None:
            channels.append("whatsapp")
        if patient.sms_opt_in and (
            sms_conn is not None or get_settings().sms_default_provider == "mock"
        ):
            channels.append("sms")

        if not channels:
            rem.status = "skipped"
            rem.cancelled_reason = "no_consented_or_configured_channel"
            continue

        for channel in channels:
            notif_idem_key = f"{rem.idempotency_key}:{channel}"
            existing = db.execute(
                select(Notification.id).where(Notification.idempotency_key == notif_idem_key)
            ).scalar_one_or_none()
            if existing is not None:
                continue

            tpl_name, tpl_body = _resolve_template_sync(
                db,
                organization_id=rem.organization_id,
                notification_type=rem.reminder_type,
                channel=channel,
                language=patient.preferred_language,
            )
            rendered = render_template_text(tpl_body, variables)
            notif = Notification(
                organization_id=rem.organization_id,
                patient_id=patient.id,
                reminder_id=rem.id,
                appointment_id=rem.appointment_id,
                follow_up_id=rem.follow_up_id,
                medication_schedule_id=rem.medication_schedule_id,
                notification_type=rem.reminder_type,
                channel=channel,
                language=patient.preferred_language,
                recipient_phone=patient.phone_number,
                rendered_body=rendered,
                template_name=tpl_name if channel == "whatsapp" else None,
                template_variables=variables,
                status="queued",
                idempotency_key=notif_idem_key,
                scheduled_for=rem.scheduled_for,
                max_retries=get_settings().notification_max_retries,
            )
            db.add(notif)
            db.flush()

            db.add(
                OutboxEvent(
                    organization_id=rem.organization_id,
                    event_type="notification.deliver",
                    aggregate_type="notification",
                    aggregate_id=notif.id,
                    payload={
                        "notification_id": str(notif.id),
                        "organization_id": str(rem.organization_id),
                    },
                    idempotency_key=f"outbox:{notif_idem_key}",
                    status="pending",
                    available_at=now,
                )
            )

        rem.status = "dispatched"
        rem.dispatched_at = now
        dispatched_count += 1

    db.commit()
    return dispatched_count


def _run_coro(coro: Any) -> Any:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with ThreadPoolExecutor(max_workers=1) as executor:
        return executor.submit(asyncio.run, coro).result()


def deliver_notification_sync(
    db: Session,
    *,
    notification_id: UUID,
    organization_id: UUID,
    whatsapp_provider: WhatsAppProvider | None = None,
) -> str:
    """Idempotently deliver a queued Notification via WhatsApp Cloud API or SMSProvider."""
    notif = db.execute(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.organization_id == organization_id,
        )
    ).scalar_one_or_none()
    if notif is None:
        return "not_found"

    if notif.status in ("sent", "delivered", "read", "cancelled"):
        return f"already_{notif.status}"

    # Re-verify patient consent & linked appointment eligibility at send time
    patient = db.execute(
        select(Patient).where(
            Patient.id == notif.patient_id,
            Patient.organization_id == organization_id,
            Patient.archived_at.is_(None),
        )
    ).scalar_one_or_none()
    if patient is None or patient.consent_status == "opted_out":
        notif.status = "cancelled"
        db.commit()
        return "cancelled_opted_out"

    if notif.channel == "whatsapp" and not patient.whatsapp_opt_in:
        notif.status = "cancelled"
        db.commit()
        return "cancelled_channel_opt_out"
    if notif.channel == "sms" and not patient.sms_opt_in:
        notif.status = "cancelled"
        db.commit()
        return "cancelled_channel_opt_out"

    if notif.appointment_id is not None and notif.notification_type in (
        "appointment_confirmation",
        "appointment_reminder",
    ):
        appt = db.execute(
            select(Appointment).where(
                Appointment.id == notif.appointment_id,
                Appointment.organization_id == organization_id,
            )
        ).scalar_one_or_none()
        if appt is None or appt.status in ("cancelled", "rescheduled", "completed", "no_show"):
            notif.status = "cancelled"
            db.commit()
            return "cancelled_appointment_changed"

    notif.status = "processing"
    db.flush()

    now = datetime.now(UTC)
    result: DeliveryResult

    if notif.channel == "whatsapp":
        wa_conn = db.execute(
            select(WhatsAppIntegration).where(
                WhatsAppIntegration.organization_id == organization_id,
                WhatsAppIntegration.connection_status == "connected",
            )
        ).scalar_one_or_none()
        if wa_conn is None:
            result = DeliveryResult(
                success=False,
                provider_name="meta_whatsapp_cloud",
                retryable=False,
                error_code="whatsapp_not_connected",
                error_message="Organization does not have an active WhatsApp Business connection",
            )
        else:
            token = decrypt_secret(wa_conn.encrypted_access_token)
            wa_client = whatsapp_provider or MetaWhatsAppCloudProvider()
            body_params = [
                {"type": "text", "text": str(v)}
                for v in notif.template_variables.values()
                if v is not None
            ]
            components = [{"type": "body", "parameters": body_params}] if body_params else None
            result = _run_coro(
                wa_client.send_template(
                    phone_number_id=wa_conn.phone_number_id,
                    access_token=token,
                    to_phone=notif.recipient_phone,
                    template_name=notif.template_name or "medirecall_reminder",
                    language_code=notif.language,
                    components=components,
                )
            )
    else:
        sms_conn = db.execute(
            select(SMSIntegration).where(
                SMSIntegration.organization_id == organization_id,
                SMSIntegration.is_enabled.is_(True),
            )
        ).scalar_one_or_none()
        provider_name = (
            sms_conn.provider_name if sms_conn is not None else get_settings().sms_default_provider
        )
        creds: dict[str, Any] = {}
        if sms_conn is not None and sms_conn.encrypted_credentials:
            creds = json.loads(decrypt_secret(sms_conn.encrypted_credentials))
        sms_adapter = get_sms_provider(provider_name)
        result = _run_coro(
            sms_adapter.send_sms(
                to_phone=notif.recipient_phone,
                body=notif.rendered_body,
                sender_id=sms_conn.sender_id if sms_conn else "MediRecall",
                credentials=creds,
                provider_settings=sms_conn.provider_settings if sms_conn else {},
            )
        )

    attempt_num = notif.retry_count + 1
    db.add(
        NotificationAttempt(
            organization_id=organization_id,
            notification_id=notif.id,
            attempt_number=attempt_num,
            provider_name=result.provider_name,
            status="sent" if result.success else "failed",
            provider_message_id=result.provider_message_id,
            http_status_code=result.http_status_code,
            error_code=result.error_code,
            error_message=result.error_message,
            attempted_at=now,
        )
    )

    if result.success:
        notif.status = "sent"
        notif.provider_name = result.provider_name
        notif.provider_message_id = result.provider_message_id
        notif.sent_at = now
        notif.last_error_code = None
        notif.last_error_message = None
    else:
        notif.provider_name = result.provider_name
        notif.last_error_code = result.error_code
        notif.last_error_message = result.error_message
        if result.retryable and notif.retry_count < notif.max_retries:
            notif.retry_count += 1
            delay_seconds = get_settings().notification_base_backoff_seconds * (
                2 ** (notif.retry_count - 1)
            )
            notif.status = "queued"
            notif.next_retry_at = now + timedelta(seconds=delay_seconds)
        else:
            notif.status = "failed"
            notif.failed_at = now

    db.commit()
    logger.info(
        "notification_delivery_processed",
        notification_id=str(notif.id),
        channel=notif.channel,
        final_status=notif.status,
    )
    return notif.status
