"""Celery application configuration."""

from celery import Celery
from celery.schedules import crontab

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "medirecall",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    broker_connection_retry_on_startup=True,
    task_routes={
        "app.workers.tasks.dispatch_due_reminders": {"queue": "reminders"},
        "app.workers.tasks.schedule_daily_medication_reminders": {"queue": "reminders"},
        "app.workers.tasks.process_outbox_events": {"queue": "notifications"},
        "app.workers.tasks.deliver_notification": {"queue": "notifications"},
        "app.workers.tasks.retry_failed_notifications": {"queue": "notifications"},
        "app.workers.tasks.process_whatsapp_webhook_event": {"queue": "webhooks"},
        "app.workers.tasks.cleanup_expired_records": {"queue": "maintenance"},
    },
    beat_schedule={
        "dispatch-due-reminders-every-minute": {
            "task": "app.workers.tasks.dispatch_due_reminders",
            "schedule": 60.0,
        },
        "schedule-daily-medications-every-15-min": {
            "task": "app.workers.tasks.schedule_daily_medication_reminders",
            "schedule": 900.0,
        },
        "process-outbox-every-15-sec": {
            "task": "app.workers.tasks.process_outbox_events",
            "schedule": 15.0,
        },
        "retry-failed-notifications-every-2-min": {
            "task": "app.workers.tasks.retry_failed_notifications",
            "schedule": 120.0,
        },
        "cleanup-expired-records-daily": {
            "task": "app.workers.tasks.cleanup_expired_records",
            "schedule": crontab(hour=2, minute=30),
        },
    },
)

celery_app.autodiscover_tasks(["app.workers"])
