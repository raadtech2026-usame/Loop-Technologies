"""Celery background jobs for reminders, outbox publishing, delivery retries, and cleanup."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import delete, select

from app.core.database import get_sync_db
from app.core.logging import get_logger
from app.modules.medications.models import MedicationSchedule
from app.modules.medications.service import compute_utc_reminder_slots
from app.modules.notifications.engine import (
    deliver_notification_sync,
    dispatch_due_reminders_sync,
)
from app.modules.notifications.models import Notification, OutboxEvent
from app.modules.reminders.models import Reminder
from app.modules.users.models import PasswordResetToken, UserSession
from app.workers.celery_app import celery_app

logger = get_logger(__name__)


@celery_app.task(name="app.workers.tasks.dispatch_due_reminders")
def dispatch_due_reminders() -> int:
    """Materialize due Reminder records into Notifications and OutboxEvents."""
    with get_sync_db() as db:
        count = dispatch_due_reminders_sync(db, limit=200)
        if count:
            process_outbox_events.delay()
        return count


@celery_app.task(name="app.workers.tasks.schedule_daily_medication_reminders")
def schedule_daily_medication_reminders() -> int:
    """Materialize next 48 hours of durable MedicationSchedule reminders idempotently."""
    now = datetime.now(UTC)
    horizon = now + timedelta(hours=48)
    created = 0
    with get_sync_db() as db:
        schedules = (
            (
                db.execute(
                    select(MedicationSchedule).where(
                        MedicationSchedule.status == "active",
                        MedicationSchedule.archived_at.is_(None),
                        MedicationSchedule.end_date >= now.date() - timedelta(days=1),
                    )
                )
            )
            .scalars()
            .all()
        )

        for sched in schedules:
            slots = compute_utc_reminder_slots(
                schedule_id=sched.id,
                start_date=sched.start_date,
                end_date=sched.end_date,
                reminder_times=sched.reminder_times,
                tz_name=sched.timezone,
                window_start_utc=now,
                window_end_utc=horizon,
            )
            for scheduled_for, idem_key in slots:
                exists = db.execute(
                    select(Reminder.id).where(Reminder.idempotency_key == idem_key)
                ).scalar_one_or_none()
                if exists is None:
                    db.add(
                        Reminder(
                            organization_id=sched.organization_id,
                            patient_id=sched.patient_id,
                            medication_schedule_id=sched.id,
                            reminder_type="medication_reminder",
                            scheduled_for=scheduled_for,
                            status="pending",
                            idempotency_key=idem_key,
                        )
                    )
                    created += 1
    return created


@celery_app.task(name="app.workers.tasks.process_outbox_events")
def process_outbox_events() -> int:
    """Claim pending OutboxEvents and enqueue delivery tasks."""
    now = datetime.now(UTC)
    published = 0
    with get_sync_db() as db:
        events = (
            (
                db.execute(
                    select(OutboxEvent)
                    .where(OutboxEvent.status == "pending", OutboxEvent.available_at <= now)
                    .order_by(OutboxEvent.available_at.asc())
                    .limit(200)
                )
            )
            .scalars()
            .all()
        )

        for evt in events:
            evt.attempts += 1
            if evt.event_type == "notification.deliver":
                deliver_notification.delay(
                    str(evt.payload["notification_id"]),
                    str(evt.organization_id),
                )
            evt.status = "published"
            evt.published_at = now
            published += 1
    return published


@celery_app.task(name="app.workers.tasks.deliver_notification")
def deliver_notification(notification_id: str, organization_id: str) -> str:
    """Deliver a single notification with tenant context validation."""
    with get_sync_db() as db:
        return deliver_notification_sync(
            db,
            notification_id=UUID(notification_id),
            organization_id=UUID(organization_id),
        )


@celery_app.task(name="app.workers.tasks.retry_failed_notifications")
def retry_failed_notifications() -> int:
    """Re-enqueue retryable notifications whose exponential backoff window elapsed."""
    now = datetime.now(UTC)
    requeued = 0
    with get_sync_db() as db:
        rows = (
            (
                db.execute(
                    select(Notification)
                    .where(
                        Notification.status == "queued",
                        Notification.retry_count > 0,
                        Notification.next_retry_at.is_not(None),
                        Notification.next_retry_at <= now,
                    )
                    .limit(200)
                )
            )
            .scalars()
            .all()
        )
        for notif in rows:
            notif.next_retry_at = None
            deliver_notification.delay(str(notif.id), str(notif.organization_id))
            requeued += 1
    return requeued


@celery_app.task(name="app.workers.tasks.process_whatsapp_webhook_event")
def process_whatsapp_webhook_event(webhook_event_id: str) -> str:
    """Process a persisted Meta WhatsApp webhook event asynchronously."""
    from app.modules.whatsapp.service import process_webhook_event_sync

    with get_sync_db() as db:
        return process_webhook_event_sync(db, UUID(webhook_event_id))


@celery_app.task(name="app.workers.tasks.cleanup_expired_records")
def cleanup_expired_records() -> dict[str, int]:
    """Purge expired sessions and password reset tokens past retention."""
    cutoff = datetime.now(UTC) - timedelta(days=30)
    with get_sync_db() as db:
        res_sessions = db.execute(delete(UserSession).where(UserSession.expires_at < cutoff))
        res_pw = db.execute(
            delete(PasswordResetToken).where(PasswordResetToken.expires_at < cutoff)
        )
        return {
            "sessions_deleted": int(getattr(res_sessions, "rowcount", 0) or 0),
            "reset_tokens_deleted": int(getattr(res_pw, "rowcount", 0) or 0),
        }
