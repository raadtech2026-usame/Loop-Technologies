"""SMS integration configuration and provider metadata schemas."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class SMSIntegrationUpdateRequest(BaseModel):
    provider_name: str = Field(pattern="^(mock|twilio|africastalking|custom_http)$")
    sender_id: str | None = Field(default=None, max_length=32)
    is_enabled: bool = True
    supported_countries: list[str] = Field(default_factory=lambda: ["SO", "KE", "ET", "DJ"])
    credentials: dict[str, Any] | None = None
    provider_settings: dict[str, Any] = Field(default_factory=dict)


class SMSIntegrationOut(BaseModel):
    id: UUID | None
    organization_id: UUID
    provider_name: str
    sender_id: str | None
    is_enabled: bool
    supported_countries: list[str]
    has_credentials: bool
    provider_settings: dict[str, Any]
    updated_at: datetime | None


class SMSProviderCatalogItem(BaseModel):
    provider_name: str
    display_name: str
    required_credential_fields: list[str]
    somalia_notes: str
