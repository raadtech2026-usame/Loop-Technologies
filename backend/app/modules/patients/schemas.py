"""Patient management and consent schemas."""

import re
from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


def normalize_phone(value: str) -> str:
    """Normalize phone number to E.164-like digits with leading '+'."""
    cleaned = re.sub(r"[\s\-()]", "", value.strip())
    if not re.fullmatch(r"\+?[1-9]\d{6,14}", cleaned):
        raise ValueError("Phone number must contain 7 to 15 digits (E.164 format recommended)")
    return cleaned if cleaned.startswith("+") else f"+{cleaned}"


class PatientCreateRequest(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    gender: str | None = Field(default=None, max_length=20)
    date_of_birth: date | None = None
    phone_number: str = Field(min_length=7, max_length=32)
    alternative_phone: str | None = Field(default=None, max_length=32)
    preferred_language: str = Field(default="en", pattern="^(en|so|ar)$")
    whatsapp_opt_in: bool = True
    sms_opt_in: bool = True
    consent_status: str = Field(default="opted_in", pattern="^(opted_in|opted_out|pending)$")
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("phone_number")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        return normalize_phone(v)

    @field_validator("alternative_phone")
    @classmethod
    def validate_alt_phone(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        return normalize_phone(v)


class PatientUpdateRequest(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    gender: str | None = Field(default=None, max_length=20)
    date_of_birth: date | None = None
    phone_number: str | None = Field(default=None, min_length=7, max_length=32)
    alternative_phone: str | None = Field(default=None, max_length=32)
    preferred_language: str | None = Field(default=None, pattern="^(en|so|ar)$")
    whatsapp_opt_in: bool | None = None
    sms_opt_in: bool | None = None
    consent_status: str | None = Field(default=None, pattern="^(opted_in|opted_out|pending)$")
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("phone_number")
    @classmethod
    def validate_phone(cls, v: str | None) -> str | None:
        if v is None:
            return None
        return normalize_phone(v)

    @field_validator("alternative_phone")
    @classmethod
    def validate_alt_phone(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        return normalize_phone(v)


class PatientOut(BaseModel):
    id: UUID
    organization_id: UUID
    first_name: str
    last_name: str
    gender: str | None
    date_of_birth: date | None
    phone_number: str
    alternative_phone: str | None
    preferred_language: str
    whatsapp_opt_in: bool
    sms_opt_in: bool
    consent_status: str
    notes: str | None
    created_by_user_id: UUID | None
    created_at: datetime
    updated_at: datetime
    archived_at: datetime | None


class PatientConsentCreateRequest(BaseModel):
    channel: str = Field(pattern="^(whatsapp|sms|all)$")
    status: str = Field(pattern="^(opted_in|opted_out|pending)$")
    source: str = Field(default="staff_update", max_length=50)
    notes: str | None = Field(default=None, max_length=255)


class PatientConsentOut(BaseModel):
    id: UUID
    patient_id: UUID
    channel: str
    status: str
    source: str
    recorded_by_user_id: UUID | None
    recorded_at: datetime
    notes: str | None


class PatientAppointmentHistoryItem(BaseModel):
    id: UUID
    appointment_type: str
    status: str
    scheduled_at: datetime
    clinic_location: str | None
    notes: str | None


class PatientFollowUpHistoryItem(BaseModel):
    id: UUID
    reason: str
    due_at: datetime
    status: str
    notes: str | None


class PatientMedicationHistoryItem(BaseModel):
    id: UUID
    medication_name: str
    frequency: str
    reminder_times: list[str]
    start_date: date
    end_date: date
    status: str


class PatientNotificationHistoryItem(BaseModel):
    id: UUID
    notification_type: str
    channel: str
    status: str
    language: str
    sent_at: datetime | None
    delivered_at: datetime | None
    created_at: datetime


class PatientHistoryOut(BaseModel):
    patient: PatientOut
    consents: list[PatientConsentOut]
    appointments: list[PatientAppointmentHistoryItem]
    follow_ups: list[PatientFollowUpHistoryItem]
    medication_schedules: list[PatientMedicationHistoryItem]
    notifications: list[PatientNotificationHistoryItem]
