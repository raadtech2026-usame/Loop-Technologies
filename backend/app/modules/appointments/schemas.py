"""Appointment management schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class AppointmentCreateRequest(BaseModel):
    patient_id: UUID
    assigned_staff_user_id: UUID | None = None
    appointment_type: str = Field(default="consultation", min_length=2, max_length=80)
    scheduled_at: datetime
    duration_minutes: int = Field(default=30, ge=5, le=480)
    timezone: str | None = Field(default=None, max_length=64)
    clinic_location: str | None = Field(default=None, max_length=150)
    notes: str | None = Field(default=None, max_length=2000)
    reminder_intervals_hours: list[int] = Field(default_factory=lambda: [24, 2])


class AppointmentUpdateRequest(BaseModel):
    assigned_staff_user_id: UUID | None = None
    appointment_type: str | None = Field(default=None, min_length=2, max_length=80)
    duration_minutes: int | None = Field(default=None, ge=5, le=480)
    clinic_location: str | None = Field(default=None, max_length=150)
    notes: str | None = Field(default=None, max_length=2000)
    status: str | None = Field(
        default=None,
        pattern="^(scheduled|confirmed|completed|no_show)$",
    )


class AppointmentCancelRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=255)


class AppointmentRescheduleRequest(BaseModel):
    new_scheduled_at: datetime
    timezone: str | None = Field(default=None, max_length=64)
    clinic_location: str | None = Field(default=None, max_length=150)
    notes: str | None = Field(default=None, max_length=2000)
    reminder_intervals_hours: list[int] | None = None


class AppointmentOut(BaseModel):
    id: UUID
    organization_id: UUID
    patient_id: UUID
    patient_name: str | None = None
    patient_phone: str | None = None
    assigned_staff_user_id: UUID | None
    assigned_staff_name: str | None = None
    created_by_user_id: UUID | None
    appointment_type: str
    status: str
    scheduled_at: datetime
    duration_minutes: int
    timezone: str
    clinic_location: str | None
    notes: str | None
    cancellation_reason: str | None
    reminder_intervals_hours: list[int]
    rescheduled_from_id: UUID | None
    created_at: datetime
    updated_at: datetime
