"""Request and response contracts for industry-neutral workspace entities."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class RecordCreate(BaseModel):
    record_type: str = Field(default="contact", min_length=2, max_length=50, pattern="^[a-z][a-z0-9_-]+$")
    display_name: str = Field(min_length=1, max_length=200)
    email: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=32)
    attributes: dict[str, Any] = Field(default_factory=dict)


class RecordOut(RecordCreate):
    id: UUID
    organization_id: UUID
    created_at: datetime
    updated_at: datetime


class RecordUpdate(BaseModel):
    record_type: str | None = Field(default=None, min_length=2, max_length=50, pattern="^[a-z][a-z0-9_-]+$")
    display_name: str | None = Field(default=None, min_length=1, max_length=200)
    email: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=32)
    attributes: dict[str, Any] | None = None


class WorkItemCreate(BaseModel):
    record_id: UUID | None = None
    item_type: str = Field(default="task", min_length=2, max_length=80)
    title: str = Field(min_length=1, max_length=200)
    description: str | None = None
    status: Literal["open", "in_progress", "done", "cancelled"] = "open"
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    assigned_user_id: UUID | None = None
    attributes: dict[str, Any] = Field(default_factory=dict)

    @field_validator("starts_at", "ends_at")
    @classmethod
    def require_timezone(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            raise ValueError("Work item times must include a timezone")
        return value


class WorkItemUpdate(BaseModel):
    record_id: UUID | None = None
    item_type: str | None = Field(default=None, min_length=2, max_length=80)
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    status: Literal["open", "in_progress", "done", "cancelled"] | None = None
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    assigned_user_id: UUID | None = None
    attributes: dict[str, Any] | None = None

    @field_validator("starts_at", "ends_at")
    @classmethod
    def require_timezone(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            raise ValueError("Work item times must include a timezone")
        return value


class WorkItemOut(WorkItemCreate):
    id: UUID
    organization_id: UUID
    created_at: datetime
    updated_at: datetime
