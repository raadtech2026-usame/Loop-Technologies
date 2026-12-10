"""Validated inputs and outputs for public privacy requests."""

from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator


class PrivacyRequestType(StrEnum):
    CONTACT = "contact"
    DATA_DELETION = "data_deletion"


class PrivacyRequestStatus(StrEnum):
    PENDING = "pending"
    VERIFYING = "verifying"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    UNABLE_TO_COMPLETE = "unable_to_complete"


class PublicPrivacyRequestCreate(BaseModel):
    request_type: PrivacyRequestType
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    organization_name: str | None = Field(default=None, max_length=200)
    message: str | None = Field(default=None, max_length=1500)

    @field_validator("full_name", "organization_name", "message")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        return value.strip() if value else value


class PublicPrivacyRequestCreated(BaseModel):
    request_id: UUID
    confirmation_code: str
    tracking_key: str
    status: PrivacyRequestStatus
    message: str


class PublicPrivacyRequestStatusQuery(BaseModel):
    request_id: UUID
    confirmation_code: str = Field(min_length=20, max_length=48)
    tracking_key: str = Field(min_length=32, max_length=128)


class PublicPrivacyRequestStatusOut(BaseModel):
    request_id: UUID
    confirmation_code: str
    request_type: PrivacyRequestType
    status: PrivacyRequestStatus
    public_note: str | None
    created_at: datetime
    updated_at: datetime


class AdminPrivacyRequestOut(BaseModel):
    request_id: UUID
    request_type: PrivacyRequestType
    full_name: str | None
    email: str | None
    organization_name: str | None
    message: str | None
    status: PrivacyRequestStatus
    public_note: str | None
    internal_note: str | None
    created_at: datetime
    updated_at: datetime
    verified_at: datetime | None
    completed_at: datetime | None


class AdminPrivacyRequestUpdate(BaseModel):
    status: PrivacyRequestStatus
    public_note: str | None = Field(default=None, max_length=500)
    internal_note: str | None = Field(default=None, max_length=4000)

    @field_validator("public_note", "internal_note")
    @classmethod
    def strip_notes(cls, value: str | None) -> str | None:
        return value.strip() if value else value
