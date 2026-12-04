"""Medication catalog and reminder schedule schemas."""

import re
from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

_TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")


class MedicationCatalogCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    default_instructions: str | None = Field(default=None, max_length=1000)


class MedicationCatalogOut(BaseModel):
    id: UUID
    organization_id: UUID
    name: str
    default_instructions: str | None
    created_at: datetime


class MedicationScheduleCreateRequest(BaseModel):
    patient_id: UUID
    medication_id: UUID | None = None
    medication_name: str = Field(min_length=1, max_length=150)
    instructions: str | None = Field(default=None, max_length=1000)
    start_date: date
    end_date: date
    reminder_times: list[str] = Field(min_length=1, max_length=12)
    frequency: str = Field(
        default="custom",
        pattern="^(once_daily|twice_daily|three_times_daily|custom)$",
    )
    timezone: str | None = Field(default=None, max_length=64)

    @field_validator("reminder_times")
    @classmethod
    def validate_times(cls, times: list[str]) -> list[str]:
        normalized: list[str] = []
        for t in times:
            cleaned = t.strip()
            if not _TIME_RE.fullmatch(cleaned):
                raise ValueError(f"Invalid HH:MM reminder time: {t}")
            if cleaned not in normalized:
                normalized.append(cleaned)
        return sorted(normalized)

    @model_validator(mode="after")
    def validate_dates(self) -> "MedicationScheduleCreateRequest":
        if self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date")
        return self


class MedicationScheduleUpdateRequest(BaseModel):
    instructions: str | None = Field(default=None, max_length=1000)
    end_date: date | None = None
    reminder_times: list[str] | None = Field(default=None, min_length=1, max_length=12)
    frequency: str | None = Field(
        default=None,
        pattern="^(once_daily|twice_daily|three_times_daily|custom)$",
    )
    status: str | None = Field(
        default=None,
        pattern="^(active|paused|completed|cancelled)$",
    )

    @field_validator("reminder_times")
    @classmethod
    def validate_times(cls, times: list[str] | None) -> list[str] | None:
        if times is None:
            return None
        normalized: list[str] = []
        for t in times:
            cleaned = t.strip()
            if not _TIME_RE.fullmatch(cleaned):
                raise ValueError(f"Invalid HH:MM reminder time: {t}")
            if cleaned not in normalized:
                normalized.append(cleaned)
        return sorted(normalized)


class MedicationScheduleOut(BaseModel):
    id: UUID
    organization_id: UUID
    patient_id: UUID
    patient_name: str | None = None
    medication_id: UUID | None
    medication_name: str
    instructions: str | None
    start_date: date
    end_date: date
    reminder_times: list[str]
    frequency: str
    timezone: str
    status: str
    created_by_user_id: UUID | None
    created_at: datetime
    updated_at: datetime
