"""Organization SMS integration service."""

import json

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import ValidationAppError
from app.core.security import encrypt_secret
from app.core.tenant_context import TenantContext
from app.modules.audit.service import record_audit_event
from app.modules.sms.models import SMSIntegration
from app.modules.sms.schemas import (
    SMSIntegrationOut,
    SMSIntegrationUpdateRequest,
    SMSProviderCatalogItem,
)


def list_sms_provider_catalog() -> list[SMSProviderCatalogItem]:
    """Return available SMS adapters and country-coverage selection requirements."""
    return [
        SMSProviderCatalogItem(
            provider_name="mock",
            display_name="Mock SMS Adapter (Dev/Test Only)",
            required_credential_fields=[],
            somalia_notes="Simulated local delivery for development and automated test suites only.",
        ),
        SMSProviderCatalogItem(
            provider_name="twilio",
            display_name="Twilio Programmable SMS",
            required_credential_fields=["account_sid", "auth_token", "from_number"],
            somalia_notes="Verify carrier routing, sender ID registration, and per-country pricing for Somalia (+252) in Twilio Console before enabling in production.",
        ),
        SMSProviderCatalogItem(
            provider_name="africastalking",
            display_name="Africa's Talking",
            required_credential_fields=["username", "api_key"],
            somalia_notes="Supports East African markets; confirm active Somalia (+252) operator coverage and sender ID approval with Africa's Talking.",
        ),
        SMSProviderCatalogItem(
            provider_name="custom_http",
            display_name="Custom Regional HTTP Gateway (Hormuud / Somtel / Aggregator)",
            required_credential_fields=["api_key"],
            somalia_notes="Recommended when integrating directly with a licensed local telecom SMS aggregator in Somalia (+252). Provide endpoint_url in provider_settings.",
        ),
    ]


async def get_sms_settings(db: AsyncSession, ctx: TenantContext) -> SMSIntegrationOut:
    conn = (
        await db.execute(
            select(SMSIntegration).where(SMSIntegration.organization_id == ctx.organization_id)
        )
    ).scalar_one_or_none()
    if conn is None:
        return SMSIntegrationOut(
            id=None,
            organization_id=ctx.organization_id,
            provider_name=get_settings().sms_default_provider,
            sender_id="MediRecall",
            is_enabled=True,
            supported_countries=["SO", "KE", "ET", "DJ"],
            has_credentials=False,
            provider_settings={},
            updated_at=None,
        )
    return SMSIntegrationOut(
        id=conn.id,
        organization_id=conn.organization_id,
        provider_name=conn.provider_name,
        sender_id=conn.sender_id,
        is_enabled=conn.is_enabled,
        supported_countries=conn.supported_countries,
        has_credentials=bool(conn.encrypted_credentials),
        provider_settings=conn.provider_settings,
        updated_at=conn.updated_at,
    )


async def upsert_sms_settings(
    db: AsyncSession, ctx: TenantContext, payload: SMSIntegrationUpdateRequest
) -> SMSIntegrationOut:
    if payload.provider_name == "mock" and get_settings().environment == "production":
        raise ValidationAppError("Mock SMS provider cannot be enabled in production")

    conn = (
        await db.execute(
            select(SMSIntegration).where(SMSIntegration.organization_id == ctx.organization_id)
        )
    ).scalar_one_or_none()

    encrypted_creds = (
        encrypt_secret(json.dumps(payload.credentials))
        if payload.credentials is not None
        else (conn.encrypted_credentials if conn is not None else "")
    )

    countries = [c.strip().upper() for c in payload.supported_countries if c.strip()]

    if conn is None:
        conn = SMSIntegration(
            organization_id=ctx.organization_id,
            provider_name=payload.provider_name,
            sender_id=payload.sender_id,
            is_enabled=payload.is_enabled,
            supported_countries=countries,
            encrypted_credentials=encrypted_creds,
            provider_settings=payload.provider_settings,
        )
        db.add(conn)
    else:
        conn.provider_name = payload.provider_name
        conn.sender_id = payload.sender_id
        conn.is_enabled = payload.is_enabled
        conn.supported_countries = countries
        conn.encrypted_credentials = encrypted_creds
        conn.provider_settings = payload.provider_settings

    await record_audit_event(
        db,
        action="sms.settings_updated",
        resource_type="sms_integration",
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user_id,
        metadata={"provider_name": payload.provider_name, "is_enabled": payload.is_enabled},
    )
    await db.commit()
    await db.refresh(conn)
    return SMSIntegrationOut(
        id=conn.id,
        organization_id=conn.organization_id,
        provider_name=conn.provider_name,
        sender_id=conn.sender_id,
        is_enabled=conn.is_enabled,
        supported_countries=conn.supported_countries,
        has_credentials=bool(conn.encrypted_credentials),
        provider_settings=conn.provider_settings,
        updated_at=conn.updated_at,
    )
