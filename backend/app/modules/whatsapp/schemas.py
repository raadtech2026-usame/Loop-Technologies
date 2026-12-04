"""WhatsApp Business Platform integration and webhook schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class WhatsAppConnectRequest(BaseModel):
    waba_id: str = Field(min_length=3, max_length=64)
    phone_number_id: str = Field(min_length=3, max_length=64)
    display_phone_number: str = Field(min_length=5, max_length=32)
    business_name: str = Field(min_length=2, max_length=200)
    access_token: str = Field(min_length=10, max_length=2048)
    token_expires_at: datetime | None = None
    verify_with_meta: bool = False


class WhatsAppOAuthExchangeRequest(BaseModel):
    code: str = Field(min_length=6, max_length=2048)
    waba_id: str = Field(min_length=3, max_length=64)
    phone_number_id: str = Field(min_length=3, max_length=64)
    display_phone_number: str = Field(min_length=5, max_length=32)
    business_name: str = Field(min_length=2, max_length=200)


class WhatsAppRotateTokenRequest(BaseModel):
    access_token: str = Field(min_length=10, max_length=2048)
    token_expires_at: datetime | None = None


class WhatsAppIntegrationOut(BaseModel):
    id: UUID
    organization_id: UUID
    waba_id: str
    phone_number_id: str
    display_phone_number: str
    business_name: str
    connection_status: str
    token_expires_at: datetime | None
    webhook_configured: bool
    last_validated_at: datetime | None
    created_at: datetime
    updated_at: datetime
    # Note: encrypted_access_token is NEVER exposed via API responses.


class WhatsAppWebhookEventOut(BaseModel):
    id: UUID
    organization_id: UUID | None
    waba_id: str | None
    phone_number_id: str | None
    event_type: str
    processing_status: str
    processed_at: datetime | None
    created_at: datetime
