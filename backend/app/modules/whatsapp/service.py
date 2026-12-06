"""WhatsApp integration onboarding, credential encryption, and webhook processing service."""

import hashlib
import json
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.core.logging import get_logger
from app.core.security import decrypt_secret, encrypt_secret
from app.core.tenant_context import TenantContext
from app.integrations.whatsapp.cloud_client import MetaWhatsAppCloudProvider
from app.modules.audit.service import record_audit_event
from app.modules.notifications.models import Notification
from app.modules.patients.models import Patient, PatientConsent
from app.modules.whatsapp.models import WhatsAppIntegration, WhatsAppWebhookEvent
from app.modules.whatsapp.schemas import (
    WhatsAppConnectRequest,
    WhatsAppIntegrationOut,
    WhatsAppOAuthExchangeRequest,
    WhatsAppRotateTokenRequest,
    WhatsAppWebhookEventOut,
)

logger = get_logger(__name__)


def _to_integration_out(conn: WhatsAppIntegration) -> WhatsAppIntegrationOut:
    return WhatsAppIntegrationOut(
        id=conn.id,
        organization_id=conn.organization_id,
        waba_id=conn.waba_id,
        phone_number_id=conn.phone_number_id,
        display_phone_number=conn.display_phone_number,
        business_name=conn.business_name,
        connection_status=conn.connection_status,
        token_expires_at=conn.token_expires_at,
        webhook_configured=conn.webhook_configured,
        last_validated_at=conn.last_validated_at,
        created_at=conn.created_at,
        updated_at=conn.updated_at,
    )


async def get_whatsapp_connection(
    db: AsyncSession, ctx: TenantContext
) -> WhatsAppIntegrationOut | None:
    conn = (
        await db.execute(
            select(WhatsAppIntegration).where(
                WhatsAppIntegration.organization_id == ctx.organization_id
            )
        )
    ).scalar_one_or_none()
    if conn is None:
        return None
    return _to_integration_out(conn)


async def connect_whatsapp_account(
    db: AsyncSession, ctx: TenantContext, payload: WhatsAppConnectRequest
) -> WhatsAppIntegrationOut:
    # Ensure phone_number_id is not already owned by a different organization
    other = (
        await db.execute(
            select(WhatsAppIntegration).where(
                WhatsAppIntegration.phone_number_id == payload.phone_number_id,
                WhatsAppIntegration.organization_id != ctx.organization_id,
            )
        )
    ).scalar_one_or_none()
    if other is not None:
        raise ConflictError(
            "This WhatsApp phone_number_id is already connected to another organization"
        )

    now = datetime.now(UTC)
    if payload.verify_with_meta:
        provider = MetaWhatsAppCloudProvider()
        try:
            await provider.validate_connection(
                waba_id=payload.waba_id,
                phone_number_id=payload.phone_number_id,
                access_token=payload.access_token,
            )
        except Exception as exc:
            raise ValidationAppError(f"Meta Graph API validation failed: {exc}") from exc

    encrypted_token = encrypt_secret(payload.access_token)
    conn = (
        await db.execute(
            select(WhatsAppIntegration).where(
                WhatsAppIntegration.organization_id == ctx.organization_id
            )
        )
    ).scalar_one_or_none()

    if conn is None:
        conn = WhatsAppIntegration(
            organization_id=ctx.organization_id,
            waba_id=payload.waba_id.strip(),
            phone_number_id=payload.phone_number_id.strip(),
            display_phone_number=payload.display_phone_number.strip(),
            business_name=payload.business_name.strip(),
            connection_status="connected",
            encrypted_access_token=encrypted_token,
            token_expires_at=payload.token_expires_at,
            webhook_configured=bool(get_settings().meta_app_secret),
            last_validated_at=now if payload.verify_with_meta else None,
            connected_by_user_id=ctx.user_id,
        )
        db.add(conn)
    else:
        conn.waba_id = payload.waba_id.strip()
        conn.phone_number_id = payload.phone_number_id.strip()
        conn.display_phone_number = payload.display_phone_number.strip()
        conn.business_name = payload.business_name.strip()
        conn.connection_status = "connected"
        conn.encrypted_access_token = encrypted_token
        conn.token_expires_at = payload.token_expires_at
        conn.connected_by_user_id = ctx.user_id
        if payload.verify_with_meta:
            conn.last_validated_at = now

    await record_audit_event(
        db,
        action="whatsapp.connected",
        resource_type="whatsapp_integration",
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user_id,
        metadata={"waba_id": payload.waba_id, "phone_number_id": payload.phone_number_id},
    )
    await db.commit()
    await db.refresh(conn)
    return _to_integration_out(conn)


async def exchange_whatsapp_oauth_code(
    db: AsyncSession, ctx: TenantContext, payload: WhatsAppOAuthExchangeRequest
) -> WhatsAppIntegrationOut:
    """Exchange Meta Embedded Signup OAuth code for a tenant access token."""
    settings = get_settings()
    if not settings.meta_app_id or not settings.meta_app_secret:
        raise ValidationAppError(
            "META_APP_ID and META_APP_SECRET must be configured for WhatsApp OAuth onboarding"
        )

    graph_url = f"https://graph.facebook.com/{settings.meta_graph_api_version}"
    timeout = httpx.Timeout(20.0, connect=5.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        try:
            token_resp = await client.get(
                f"{graph_url}/oauth/access_token",
                params={
                    "client_id": settings.meta_app_id,
                    "client_secret": settings.meta_app_secret,
                    "code": payload.code,
                },
            )
            token_resp.raise_for_status()
            token_data = token_resp.json()
            if not isinstance(token_data, dict):
                raise ValidationAppError("Meta returned an invalid onboarding response")
            access_token = str(token_data.get("access_token", ""))
            if not access_token:
                raise ValidationAppError("Meta did not return an onboarding access token")

            auth_headers = {"Authorization": f"Bearer {access_token}"}
            phone_resp = await client.get(
                f"{graph_url}/{payload.phone_number_id}",
                params={"fields": "display_phone_number,verified_name"},
                headers=auth_headers,
            )
            phone_resp.raise_for_status()
            phone_info = phone_resp.json()
            if not isinstance(phone_info, dict):
                raise ValidationAppError("Meta returned an invalid WhatsApp phone profile")
            account_resp = await client.get(
                f"{graph_url}/{payload.waba_id}",
                params={"fields": "name"},
                headers=auth_headers,
            )
            account_resp.raise_for_status()
            account_info = account_resp.json()
            if not isinstance(account_info, dict):
                raise ValidationAppError("Meta returned an invalid WhatsApp business profile")
            business_name = str(account_info.get("name") or phone_info.get("verified_name") or "").strip()
            display_phone_number = str(phone_info.get("display_phone_number") or "").strip()
            if len(display_phone_number) < 5 or len(business_name) < 2:
                raise ValidationAppError("Meta did not return the WhatsApp business profile details")

            # Tech Provider onboarding requires explicitly subscribing this customer's WABA
            # and registering its business phone number with the customer's 2-step PIN.
            subscribe_resp = await client.post(
                f"{graph_url}/{payload.waba_id}/subscribed_apps",
                headers=auth_headers,
            )
            subscribe_resp.raise_for_status()
            subscribe_data = subscribe_resp.json()
            if not isinstance(subscribe_data, dict) or subscribe_data.get("success") is not True:
                raise ValidationAppError("Meta did not confirm the WhatsApp webhook subscription")
            register_resp = await client.post(
                f"{graph_url}/{payload.phone_number_id}/register",
                headers=auth_headers,
                json={"messaging_product": "whatsapp", "pin": payload.registration_pin},
            )
            register_resp.raise_for_status()
            register_data = register_resp.json()
            if not isinstance(register_data, dict) or register_data.get("success") is not True:
                raise ValidationAppError("Meta did not confirm the WhatsApp phone registration")
        except ValidationAppError:
            raise
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            # Do not propagate provider request URLs or response bodies: they may contain
            # one-time codes or access tokens.
            raise ValidationAppError(
                "Meta onboarding could not be completed. Review the WhatsApp setup and try again."
            ) from exc

    return await connect_whatsapp_account(
        db,
        ctx,
        WhatsAppConnectRequest(
            waba_id=payload.waba_id,
            phone_number_id=payload.phone_number_id,
            display_phone_number=display_phone_number,
            business_name=business_name,
            access_token=access_token,
            verify_with_meta=False,
        ),
    )


async def rotate_whatsapp_token(
    db: AsyncSession, ctx: TenantContext, payload: WhatsAppRotateTokenRequest
) -> WhatsAppIntegrationOut:
    conn = (
        await db.execute(
            select(WhatsAppIntegration).where(
                WhatsAppIntegration.organization_id == ctx.organization_id
            )
        )
    ).scalar_one_or_none()
    if conn is None:
        raise NotFoundError("WhatsApp integration not configured")

    conn.encrypted_access_token = encrypt_secret(payload.access_token)
    conn.token_expires_at = payload.token_expires_at
    conn.connection_status = "connected"
    await record_audit_event(
        db,
        action="whatsapp.token_rotated",
        resource_type="whatsapp_integration",
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user_id,
        resource_id=conn.id,
    )
    await db.commit()
    await db.refresh(conn)
    return _to_integration_out(conn)


async def disconnect_whatsapp_account(
    db: AsyncSession, ctx: TenantContext
) -> WhatsAppIntegrationOut:
    conn = (
        await db.execute(
            select(WhatsAppIntegration).where(
                WhatsAppIntegration.organization_id == ctx.organization_id
            )
        )
    ).scalar_one_or_none()
    if conn is None:
        raise NotFoundError("WhatsApp integration not configured")

    conn.connection_status = "disconnected"
    conn.encrypted_access_token = ""
    await record_audit_event(
        db,
        action="whatsapp.disconnected",
        resource_type="whatsapp_integration",
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user_id,
        resource_id=conn.id,
    )
    await db.commit()
    await db.refresh(conn)
    return _to_integration_out(conn)


async def validate_whatsapp_connection(
    db: AsyncSession, ctx: TenantContext
) -> WhatsAppIntegrationOut:
    conn = (
        await db.execute(
            select(WhatsAppIntegration).where(
                WhatsAppIntegration.organization_id == ctx.organization_id
            )
        )
    ).scalar_one_or_none()
    if conn is None or not conn.encrypted_access_token:
        raise NotFoundError("Active WhatsApp integration not found")

    provider = MetaWhatsAppCloudProvider()
    token = decrypt_secret(conn.encrypted_access_token)
    try:
        await provider.validate_connection(
            waba_id=conn.waba_id,
            phone_number_id=conn.phone_number_id,
            access_token=token,
        )
        conn.connection_status = "connected"
        conn.last_validated_at = datetime.now(UTC)
    except Exception as exc:
        conn.connection_status = "error"
        await db.commit()
        raise ValidationAppError(f"WhatsApp connection validation failed: {exc}") from exc

    await db.commit()
    await db.refresh(conn)
    return _to_integration_out(conn)


async def list_whatsapp_webhook_events(
    db: AsyncSession, ctx: TenantContext, limit: int = 50
) -> list[WhatsAppWebhookEventOut]:
    rows = (
        (
            await db.execute(
                select(WhatsAppWebhookEvent)
                .where(WhatsAppWebhookEvent.organization_id == ctx.organization_id)
                .order_by(WhatsAppWebhookEvent.created_at.desc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    return [
        WhatsAppWebhookEventOut(
            id=e.id,
            organization_id=e.organization_id,
            waba_id=e.waba_id,
            phone_number_id=e.phone_number_id,
            event_type=e.event_type,
            processing_status=e.processing_status,
            processed_at=e.processed_at,
            created_at=e.created_at,
        )
        for e in rows
    ]


def _extract_webhook_metadata(payload: dict[str, Any]) -> tuple[str | None, str | None, str]:
    """Extract WABA ID, phone_number_id, and event_type from Meta webhook JSON."""
    entries = payload.get("entry") or []
    waba_id: str | None = str(entries[0]["id"]) if entries and "id" in entries[0] else None
    phone_number_id: str | None = None
    event_type = "unknown"
    for entry in entries:
        for change in entry.get("changes") or []:
            value = change.get("value") or {}
            metadata = value.get("metadata") or {}
            if "phone_number_id" in metadata:
                phone_number_id = str(metadata["phone_number_id"])
            if value.get("statuses"):
                event_type = "status_update"
            elif value.get("messages"):
                event_type = "incoming_message"
    return waba_id, phone_number_id, event_type


async def ingest_whatsapp_webhook(
    db: AsyncSession, raw_body: bytes
) -> tuple[WhatsAppWebhookEvent, bool]:
    """Persist and deduplicate an incoming Meta WhatsApp webhook payload quickly."""
    try:
        payload: dict[str, Any] = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValidationAppError("Invalid JSON webhook payload") from exc

    dedup_key = hashlib.sha256(raw_body).hexdigest()
    existing = (
        await db.execute(
            select(WhatsAppWebhookEvent).where(WhatsAppWebhookEvent.dedup_key == dedup_key)
        )
    ).scalar_one_or_none()
    if existing is not None:
        return existing, True

    waba_id, phone_number_id, event_type = _extract_webhook_metadata(payload)

    # Resolve organization ONLY from verified connected phone_number_id mapping
    org_id: UUID | None = None
    if phone_number_id:
        conn = (
            await db.execute(
                select(WhatsAppIntegration).where(
                    WhatsAppIntegration.phone_number_id == phone_number_id
                )
            )
        ).scalar_one_or_none()
        if conn is not None:
            org_id = conn.organization_id

    evt = WhatsAppWebhookEvent(
        organization_id=org_id,
        waba_id=waba_id,
        phone_number_id=phone_number_id,
        event_type=event_type,
        dedup_key=dedup_key,
        payload=payload,
        processing_status="received" if org_id is not None else "ignored",
    )
    db.add(evt)
    await db.commit()
    await db.refresh(evt)
    return evt, False


def process_webhook_event_sync(db: Session, webhook_event_id: UUID) -> str:
    """Process persisted Meta webhook statuses and incoming messages safely in worker context."""
    evt = db.execute(
        select(WhatsAppWebhookEvent).where(WhatsAppWebhookEvent.id == webhook_event_id)
    ).scalar_one_or_none()
    if evt is None:
        return "not_found"
    if evt.organization_id is None:
        evt.processing_status = "ignored"
        evt.processed_at = datetime.now(UTC)
        db.commit()
        return "ignored_unknown_phone"

    now = datetime.now(UTC)
    for entry in evt.payload.get("entry") or []:
        for change in entry.get("changes") or []:
            value = change.get("value") or {}

            # 1. Handle outgoing message delivery statuses (sent, delivered, read, failed)
            for st in value.get("statuses") or []:
                msg_id = str(st.get("id", ""))
                status_val = str(st.get("status", "")).lower()
                if not msg_id:
                    continue
                notif = db.execute(
                    select(Notification).where(
                        Notification.organization_id == evt.organization_id,
                        Notification.provider_message_id == msg_id,
                    )
                ).scalar_one_or_none()
                if notif is None:
                    continue

                if status_val == "sent":
                    notif.status = "sent"
                    notif.sent_at = notif.sent_at or now
                elif status_val == "delivered":
                    notif.status = "delivered"
                    notif.delivered_at = now
                elif status_val == "read":
                    notif.status = "read"
                    notif.delivered_at = notif.delivered_at or now
                    notif.read_at = now
                elif status_val == "failed":
                    notif.status = "failed"
                    notif.failed_at = now
                    errors = st.get("errors") or []
                    if errors:
                        notif.last_error_code = str(errors[0].get("code", "wa_failed"))
                        notif.last_error_message = str(errors[0].get("title", "Delivery failed"))[
                            :480
                        ]

            # 2. Handle incoming messages (e.g. STOP / opt-out keywords) without logging message content
            for msg in value.get("messages") or []:
                from_digits = str(msg.get("from", "")).lstrip("+").strip()
                msg_type = msg.get("type")
                text_body = ""
                if msg_type == "text":
                    text_body = str((msg.get("text") or {}).get("body", "")).strip().upper()
                if from_digits and text_body in {"STOP", "UNSUBSCRIBE", "OPT OUT", "JOOJI"}:
                    patient = db.execute(
                        select(Patient).where(
                            Patient.organization_id == evt.organization_id,
                            Patient.phone_number.in_([f"+{from_digits}", from_digits]),
                            Patient.archived_at.is_(None),
                        )
                    ).scalar_one_or_none()
                    if patient is not None:
                        patient.whatsapp_opt_in = False
                        if not patient.sms_opt_in:
                            patient.consent_status = "opted_out"
                        db.add(
                            PatientConsent(
                                organization_id=evt.organization_id,
                                patient_id=patient.id,
                                channel="whatsapp",
                                status="opted_out",
                                source="whatsapp_webhook_opt_out",
                                recorded_at=now,
                            )
                        )

    evt.processing_status = "processed"
    evt.processed_at = now
    db.commit()
    logger.info(
        "whatsapp_webhook_processed", webhook_event_id=str(evt.id), event_type=evt.event_type
    )
    return "processed"
