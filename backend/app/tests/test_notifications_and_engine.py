"""Phase 6 tests: notification engine, templates, outbox, idempotency, retries, and consent guards."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

from httpx import AsyncClient
from sqlalchemy import create_engine, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import sessionmaker

from app.integrations.contracts import DeliveryResult, WhatsAppProvider
from app.modules.notifications.engine import (
    deliver_notification_sync,
    dispatch_due_reminders_sync,
)
from app.modules.notifications.models import Notification, NotificationAttempt, OutboxEvent
from app.tests.test_auth_and_tenancy import _register_org


class _FakeFailingWhatsAppProvider(WhatsAppProvider):
    async def send_text(
        self, *, phone_number_id: str, access_token: str, to_phone: str, body: str
    ) -> DeliveryResult:
        return DeliveryResult(success=False, provider_name="meta_whatsapp_cloud", retryable=True)

    async def send_template(
        self,
        *,
        phone_number_id: str,
        access_token: str,
        to_phone: str,
        template_name: str,
        language_code: str,
        components: list[dict] | None = None,
    ) -> DeliveryResult:
        return DeliveryResult(
            success=False,
            provider_name="meta_whatsapp_cloud",
            http_status_code=429,
            retryable=True,
            error_code="130429",
            error_message="Rate limit hit",
        )

    async def get_message_status(self, *, access_token: str, message_id: str) -> dict:
        return {}

    async def validate_connection(
        self, *, waba_id: str, phone_number_id: str, access_token: str
    ) -> dict:
        return {}


async def test_multilingual_preview_and_template_override(client: AsyncClient) -> None:
    org = await _register_org(client, email="notif_tpl@clinic.so", org_name="Banadir Hospital")
    headers = {"Authorization": f"Bearer {org['access_token']}"}

    for lang, expected_word in [("en", "Reminder"), ("so", "Xasuusin"), ("ar", "تذكير")]:
        resp = await client.post(
            "/api/v1/notifications/preview",
            json={
                "notification_type": "appointment_reminder",
                "channel": "sms",
                "language": lang,
                "variables": {"patient_name": "Amina", "scheduled_at": "2026-12-10 09:00"},
            },
            headers=headers,
        )
        assert resp.status_code == 200
        assert expected_word in resp.json()["rendered_body"]

    # Override Somali SMS template
    put_resp = await client.put(
        "/api/v1/notifications/templates",
        json={
            "template_type": "appointment_reminder",
            "channel": "sms",
            "language": "so",
            "body_template": "DIGNIIN {organization_name}: {patient_name} ballan {scheduled_at}",
        },
        headers=headers,
    )
    assert put_resp.status_code == 200
    assert put_resp.json()["is_default"] is False

    preview_custom = await client.post(
        "/api/v1/notifications/preview",
        json={
            "notification_type": "appointment_reminder",
            "channel": "sms",
            "language": "so",
            "variables": {"patient_name": "Amina", "scheduled_at": "2026-12-10 09:00"},
        },
        headers=headers,
    )
    assert preview_custom.json()["rendered_body"].startswith("DIGNIIN Banadir Hospital")


async def test_outbox_dispatch_idempotency_and_delivery(
    client: AsyncClient, db_session: AsyncSession, tmp_path: Path
) -> None:
    org = await _register_org(client, email="notif_eng@clinic.so", org_name="Engine Clinic")
    headers = {"Authorization": f"Bearer {org['access_token']}"}
    org_id = UUID(org["active_organization_id"])

    patient = (
        await client.post(
            "/api/v1/patients",
            json={
                "first_name": "Sahra",
                "last_name": "Yusuf",
                "phone_number": "+252615998877",
                "preferred_language": "so",
            },
            headers=headers,
        )
    ).json()

    # Create appointment -> automatically creates immediate confirmation reminder
    appt_dt = (datetime.now(UTC) + timedelta(days=2)).replace(microsecond=0)
    appt_resp = await client.post(
        "/api/v1/appointments",
        json={"patient_id": patient["id"], "scheduled_at": appt_dt.isoformat()},
        headers=headers,
    )
    assert appt_resp.status_code == 201

    # Use sync session against same SQLite test DB file created by conftest
    db_file = tmp_path / "test_loop.db"
    sync_engine = create_engine(f"sqlite:///{db_file}", future=True)
    SyncSession = sessionmaker(bind=sync_engine, expire_on_commit=False)

    with SyncSession() as sync_db:
        dispatched_1 = dispatch_due_reminders_sync(sync_db)
        assert dispatched_1 == 1
        # Second call is idempotent
        dispatched_2 = dispatch_due_reminders_sync(sync_db)
        assert dispatched_2 == 0

        notifs = (
            sync_db.execute(select(Notification).where(Notification.organization_id == org_id))
            .scalars()
            .all()
        )
        assert len(notifs) == 1
        notif = notifs[0]
        assert notif.channel == "sms"
        assert notif.status == "queued"

        outbox_rows = (
            sync_db.execute(select(OutboxEvent).where(OutboxEvent.organization_id == org_id))
            .scalars()
            .all()
        )
        assert len(outbox_rows) == 1

        # Deliver via MockSMSProvider
        status_1 = deliver_notification_sync(
            sync_db, notification_id=notif.id, organization_id=org_id
        )
        assert status_1 == "sent"

        # Calling deliver again is idempotent (already sent)
        status_2 = deliver_notification_sync(
            sync_db, notification_id=notif.id, organization_id=org_id
        )
        assert status_2 == "already_sent"

        attempts = (
            sync_db.execute(
                select(NotificationAttempt).where(NotificationAttempt.notification_id == notif.id)
            )
            .scalars()
            .all()
        )
        assert len(attempts) == 1
        assert attempts[0].status == "sent"

    sync_engine.dispose()

    # Verify history via API
    hist_resp = await client.get("/api/v1/notifications", headers=headers)
    assert hist_resp.status_code == 200
    assert hist_resp.json()["total"] == 1
    assert hist_resp.json()["items"][0]["status"] == "sent"


async def test_manual_send_respects_consent(client: AsyncClient) -> None:
    org = await _register_org(client, email="consent_chk@clinic.so", org_name="Consent Clinic")
    headers = {"Authorization": f"Bearer {org['access_token']}"}

    patient = (
        await client.post(
            "/api/v1/patients",
            json={
                "first_name": "Omar",
                "last_name": "Farah",
                "phone_number": "+252615101010",
                "consent_status": "opted_out",
            },
            headers=headers,
        )
    ).json()

    send_resp = await client.post(
        "/api/v1/notifications/send",
        json={
            "patient_id": patient["id"],
            "notification_type": "appointment_reminder",
            "channel": "sms",
        },
        headers=headers,
    )
    assert send_resp.status_code == 422


async def test_whatsapp_retry_with_exponential_backoff(
    client: AsyncClient, db_session: AsyncSession, tmp_path: Path
) -> None:
    org = await _register_org(client, email="retry_wa@clinic.so", org_name="Retry Clinic")
    headers = {"Authorization": f"Bearer {org['access_token']}"}
    org_id = UUID(org["active_organization_id"])

    await client.post(
        "/api/v1/whatsapp/connect",
        json={
            "waba_id": "111222333",
            "phone_number_id": "444555666",
            "display_phone_number": "+252615000777",
            "business_name": "Retry Clinic",
            "access_token": "EAAG-test-retry-token-123456",
        },
        headers=headers,
    )

    patient = (
        await client.post(
            "/api/v1/patients",
            json={"first_name": "Hodan", "last_name": "Ali", "phone_number": "+252615444333"},
            headers=headers,
        )
    ).json()

    send_resp = await client.post(
        "/api/v1/notifications/send",
        json={
            "patient_id": patient["id"],
            "notification_type": "appointment_reminder",
            "channel": "whatsapp",
        },
        headers=headers,
    )
    assert send_resp.status_code == 202
    notif_id = UUID(send_resp.json()["id"])

    db_file = tmp_path / "test_loop.db"
    sync_engine = create_engine(f"sqlite:///{db_file}", future=True)
    SyncSession = sessionmaker(bind=sync_engine, expire_on_commit=False)

    with SyncSession() as sync_db:
        status_after = deliver_notification_sync(
            sync_db,
            notification_id=notif_id,
            organization_id=org_id,
            whatsapp_provider=_FakeFailingWhatsAppProvider(),
        )
        assert status_after == "queued"
        notif = sync_db.execute(
            select(Notification).where(Notification.id == notif_id)
        ).scalar_one()
        assert notif.retry_count == 1
        assert notif.next_retry_at is not None
        assert notif.last_error_code == "130429"

    sync_engine.dispose()
