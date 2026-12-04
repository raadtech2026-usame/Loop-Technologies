"""Phase 7 & 8 tests: WhatsApp Cloud API, encryption at rest, webhook verification/HMAC, status updates, dedup, and SMS."""

import hashlib
import hmac
import json
from pathlib import Path
from uuid import UUID

from httpx import AsyncClient
from sqlalchemy import create_engine, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.modules.notifications.models import Notification
from app.modules.patients.models import Patient
from app.modules.whatsapp.models import WhatsAppIntegration, WhatsAppWebhookEvent
from app.modules.whatsapp.service import process_webhook_event_sync
from app.tests.test_auth_and_tenancy import _register_org


def _sign_meta_payload(raw_body: bytes, secret: str) -> str:
    digest = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


async def test_whatsapp_webhook_verification_get(client: AsyncClient, monkeypatch: object) -> None:
    monkeypatch.setenv("META_WEBHOOK_VERIFY_TOKEN", "my-verify-secret-123")  # type: ignore[attr-defined]
    get_settings.cache_clear()

    ok = await client.get(
        "/api/v1/webhooks/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": "my-verify-secret-123",
            "hub.challenge": "987654321",
        },
    )
    assert ok.status_code == 200
    assert ok.text == "987654321"
    assert ok.headers["content-type"].startswith("text/plain")

    bad = await client.get(
        "/api/v1/webhooks/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": "wrong-token",
            "hub.challenge": "987654321",
        },
    )
    assert bad.status_code == 403
    get_settings.cache_clear()


async def test_whatsapp_onboarding_encryption_webhook_signature_statuses_dedup_and_isolation(
    client: AsyncClient,
    db_session: AsyncSession,
    tmp_path: Path,
    monkeypatch: object,
) -> None:
    monkeypatch.setenv("META_APP_SECRET", "meta-app-secret-xyz")  # type: ignore[attr-defined]
    get_settings.cache_clear()

    org_a = await _register_org(client, email="wa_a@clinic.so", org_name="WA Clinic A")
    org_b = await _register_org(client, email="wa_b@clinic.so", org_name="WA Clinic B")
    headers_a = {"Authorization": f"Bearer {org_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {org_b['access_token']}"}
    org_a_id = UUID(org_a["active_organization_id"])

    raw_secret_token = "EAAG-super-secret-meta-access-token-999"
    conn_resp = await client.post(
        "/api/v1/whatsapp/connect",
        json={
            "waba_id": "100200300400",
            "phone_number_id": "555666777888",
            "display_phone_number": "+252615000999",
            "business_name": "WA Clinic A",
            "access_token": raw_secret_token,
        },
        headers=headers_a,
    )
    assert conn_resp.status_code == 200
    assert "access_token" not in conn_resp.json()

    # Verify token is encrypted at rest in DB (plaintext must NOT appear)
    db_conn = (
        await db_session.execute(
            select(WhatsAppIntegration).where(WhatsAppIntegration.organization_id == org_a_id)
        )
    ).scalar_one()
    assert db_conn.encrypted_access_token != raw_secret_token
    assert raw_secret_token not in db_conn.encrypted_access_token

    # Tenant isolation: Org B cannot read Org A's connection or steal phone_number_id
    b_conn = await client.get("/api/v1/whatsapp/connection", headers=headers_b)
    assert b_conn.status_code == 200
    assert b_conn.json() is None

    b_conflict = await client.post(
        "/api/v1/whatsapp/connect",
        json={
            "waba_id": "999999",
            "phone_number_id": "555666777888",
            "display_phone_number": "+252615000999",
            "business_name": "Hijack Attempt",
            "access_token": "another-token-value",
        },
        headers=headers_b,
    )
    assert b_conflict.status_code == 409

    # Create patient & outbound notification with wamid provider_message_id
    p_resp = await client.post(
        "/api/v1/patients",
        json={"first_name": "Abdi", "last_name": "Kariye", "phone_number": "+252615777111"},
        headers=headers_a,
    )
    patient_id = UUID(p_resp.json()["id"])

    notif = Notification(
        organization_id=org_a_id,
        patient_id=patient_id,
        notification_type="appointment_reminder",
        channel="whatsapp",
        language="so",
        recipient_phone="+252615777111",
        rendered_body="Reminder",
        status="sent",
        idempotency_key="wa-test-msg-1",
        provider_name="meta_whatsapp_cloud",
        provider_message_id="wamid.HBgLMjUyNjE1Nzc3MTEx",
    )
    db_session.add(notif)
    await db_session.commit()

    # 1) Invalid signature rejected
    status_payload = {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "100200300400",
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "messaging_product": "whatsapp",
                            "metadata": {"phone_number_id": "555666777888"},
                            "statuses": [
                                {"id": "wamid.HBgLMjUyNjE1Nzc3MTEx", "status": "delivered"}
                            ],
                            "messages": [
                                {
                                    "from": "252615777111",
                                    "id": "wamid.incoming1",
                                    "type": "text",
                                    "text": {"body": "STOP"},
                                }
                            ],
                        },
                    }
                ],
            }
        ],
    }
    raw_bytes = json.dumps(status_payload).encode("utf-8")

    bad_sig = await client.post(
        "/api/v1/webhooks/whatsapp",
        content=raw_bytes,
        headers={"X-Hub-Signature-256": "sha256=deadbeef", "Content-Type": "application/json"},
    )
    assert bad_sig.status_code == 401

    # 2) Valid signature accepted
    valid_sig = _sign_meta_payload(raw_bytes, "meta-app-secret-xyz")
    ok_post = await client.post(
        "/api/v1/webhooks/whatsapp",
        content=raw_bytes,
        headers={"X-Hub-Signature-256": valid_sig, "Content-Type": "application/json"},
    )
    assert ok_post.status_code == 200
    assert ok_post.json()["duplicate"] is False

    # 3) Duplicate delivery deduplicated
    dup_post = await client.post(
        "/api/v1/webhooks/whatsapp",
        content=raw_bytes,
        headers={"X-Hub-Signature-256": valid_sig, "Content-Type": "application/json"},
    )
    assert dup_post.status_code == 200
    assert dup_post.json()["duplicate"] is True

    # 4) Unknown phone number safely ignored
    unknown_payload = {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "999",
                "changes": [
                    {
                        "field": "messages",
                        "value": {"metadata": {"phone_number_id": "unknown-phone-999"}},
                    }
                ],
            }
        ],
    }
    unknown_bytes = json.dumps(unknown_payload).encode("utf-8")
    unknown_post = await client.post(
        "/api/v1/webhooks/whatsapp",
        content=unknown_bytes,
        headers={
            "X-Hub-Signature-256": _sign_meta_payload(unknown_bytes, "meta-app-secret-xyz"),
            "Content-Type": "application/json",
        },
    )
    assert unknown_post.status_code == 200

    # Process persisted webhook event via sync worker logic
    db_file = tmp_path / "test_loop.db"
    sync_engine = create_engine(f"sqlite:///{db_file}", future=True)
    SyncSession = sessionmaker(bind=sync_engine, expire_on_commit=False)

    with SyncSession() as sync_db:
        evt = sync_db.execute(
            select(WhatsAppWebhookEvent).where(
                WhatsAppWebhookEvent.phone_number_id == "555666777888"
            )
        ).scalar_one()
        res = process_webhook_event_sync(sync_db, evt.id)
        assert res == "processed"

        updated_notif = sync_db.execute(
            select(Notification).where(Notification.id == notif.id)
        ).scalar_one()
        assert updated_notif.status == "delivered"
        assert updated_notif.delivered_at is not None

        # Incoming "STOP" opted patient out of WhatsApp
        updated_patient = sync_db.execute(
            select(Patient).where(Patient.id == patient_id)
        ).scalar_one()
        assert updated_patient.whatsapp_opt_in is False

    sync_engine.dispose()

    # Rotate token & disconnect
    rot_resp = await client.post(
        "/api/v1/whatsapp/rotate-token",
        json={"access_token": "EAAG-rotated-new-token-456"},
        headers=headers_a,
    )
    assert rot_resp.status_code == 200

    disc_resp = await client.post("/api/v1/whatsapp/disconnect", headers=headers_a)
    assert disc_resp.status_code == 200
    assert disc_resp.json()["connection_status"] == "disconnected"
    get_settings.cache_clear()


async def test_sms_settings_catalog_and_encryption(client: AsyncClient) -> None:
    org = await _register_org(client, email="sms_org@clinic.so", org_name="SMS Clinic")
    headers = {"Authorization": f"Bearer {org['access_token']}"}

    providers_resp = await client.get("/api/v1/sms/providers", headers=headers)
    assert providers_resp.status_code == 200
    names = {p["provider_name"] for p in providers_resp.json()}
    assert {"mock", "twilio", "africastalking", "custom_http"}.issubset(names)

    put_resp = await client.put(
        "/api/v1/sms/settings",
        json={
            "provider_name": "africastalking",
            "sender_id": "CLINIC",
            "is_enabled": True,
            "supported_countries": ["SO", "KE"],
            "credentials": {"username": "sandbox", "api_key": "secret-at-key"},
        },
        headers=headers,
    )
    assert put_resp.status_code == 200
    data = put_resp.json()
    assert data["provider_name"] == "africastalking"
    assert data["has_credentials"] is True
    assert "credentials" not in data
