"""Notification schemas for history, manual dispatch, templates, and previews."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class NotificationPreviewRequest(BaseModel):
    notification_type: str = Field(
        pattern="^(appointment_confirmation|appointment_reminder|followup_reminder|medication_reminder|appointment_cancellation|appointment_rescheduling)$"
    )
    channel: str = Field(default="whatsapp", pattern="^(whatsapp|sms)$")
    language: str = Field(default="en", pattern="^(en|so|ar)$")
    variables: dict[str, Any] = Field(default_factory=dict)


class NotificationPreviewOut(BaseModel):
    notification_type: str
    channel: str
    language: str
    whatsapp_template_name: str | None
    rendered_body: str


class NotificationSendRequest(BaseModel):
    patient_id: UUID
    notification_type: str = Field(
        pattern="^(appointment_confirmation|appointment_reminder|followup_reminder|medication_reminder|appointment_cancellation|appointment_rescheduling)$"
    )
    channel: str = Field(pattern="^(whatsapp|sms)$")
    appointment_id: UUID | None = None
    follow_up_id: UUID | None = None
    medication_schedule_id: UUID | None = None
    variables: dict[str, Any] = Field(default_factory=dict)
    custom_message: str | None = Field(default=None, max_length=1000)


class NotificationAttemptOut(BaseModel):
    id: UUID
    attempt_number: int
    provider_name: str
    status: str
    provider_message_id: str | None
    http_status_code: int | None
    error_code: str | None
    error_message: str | None
    attempted_at: datetime


class NotificationOut(BaseModel):
    id: UUID
    organization_id: UUID
    patient_id: UUID
    patient_name: str | None = None
    reminder_id: UUID | None
    appointment_id: UUID | None
    follow_up_id: UUID | None
    medication_schedule_id: UUID | None
    notification_type: str
    channel: str
    language: str
    status: str
    provider_name: str | None
    provider_message_id: str | None
    retry_count: int
    scheduled_for: datetime | None
    sent_at: datetime | None
    delivered_at: datetime | None
    read_at: datetime | None
    failed_at: datetime | None
    last_error_code: str | None
    last_error_message: str | None
    created_at: datetime


class NotificationTemplateUpsertRequest(BaseModel):
    template_type: str = Field(
        pattern="^(appointment_confirmation|appointment_reminder|followup_reminder|medication_reminder|appointment_cancellation|appointment_rescheduling)$"
    )
    channel: str = Field(pattern="^(whatsapp|sms)$")
    language: str = Field(pattern="^(en|so|ar)$")
    whatsapp_template_name: str | None = Field(default=None, max_length=120)
    body_template: str = Field(min_length=5, max_length=2000)
    is_active: bool = True


class NotificationTemplateOut(BaseModel):
    id: UUID | None
    template_type: str
    channel: str
    language: str
    whatsapp_template_name: str | None
    body_template: str
    is_active: bool
    is_default: bool = False


class ReminderOut(BaseModel):
    id: UUID
    patient_id: UUID
    appointment_id: UUID | None
    follow_up_id: UUID | None
    medication_schedule_id: UUID | None
    reminder_type: str
    scheduled_for: datetime
    status: str
    dispatched_at: datetime | None
    cancelled_reason: str | None
