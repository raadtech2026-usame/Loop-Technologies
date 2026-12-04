"""Follow-up schedule schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class FollowUpCreateRequest(BaseModel):
    patient_id: UUID
    appointment_id: UUID | None = None
    assigned_staff_user_id: UUID | None = None
    reason: str = Field(min_length=2, max_length=200)
    due_at: datetime
    timezone: str | None = Field(default=None, max_length=64)
    notes: str | None = Field(default=None, max_length=2000)


class FollowUpUpdateRequest(BaseModel):
    reason: str | None = Field(default=None, min_length=2, max_length=200)
    due_at: datetime | None = None
    status: str | None = Field(
        default=None,
        pattern="^(pending|scheduled|completed|cancelled|missed)$",
    )
    notes: str | None = Field(default=None, max_length=2000)


class FollowUpOut(BaseModel):
    id: UUID
    organization_id: UUID
    patient_id: UUID
    patient_name: str | None = None
    appointment_id: UUID | None
    assigned_staff_user_id: UUID | None
    created_by_user_id: UUID | None
    reason: str
    due_at: datetime
    timezone: str
    status: str
    notes: str | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime
