"""Public data-deletion request workflow and Meta callback tests."""

import base64
import hashlib
import hmac
import json
from urllib.parse import parse_qs, urlparse
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.modules.privacy.models import PublicPrivacyRequest
from app.modules.users.models import User


@pytest.mark.asyncio
async def test_deletion_request_is_queued_and_status_requires_private_tracking_key(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    response = await client.post(
        "/api/v1/privacy/requests",
        json={
            "request_type": "data_deletion",
            "full_name": "A User",
            "email": "a-user@example.com",
            "organization_name": "Example Workspace",
            "message": "This content is intentionally not stored for a deletion request.",
        },
    )
    assert response.status_code == 201
    receipt = response.json()
    assert receipt["status"] == "pending"
    assert "does not mean data has been deleted" in receipt["message"]

    request_row = (
        await db_session.execute(
            select(PublicPrivacyRequest).where(PublicPrivacyRequest.id == UUID(receipt["request_id"]))
        )
    ).scalar_one()
    assert request_row.message is None
    assert request_row.tracking_key_hash == hashlib.sha256(receipt["tracking_key"].encode()).hexdigest()
    assert request_row.tracking_key_hash != receipt["tracking_key"]

    status_response = await client.post(
        "/api/v1/privacy/requests/status",
        json={
            "request_id": receipt["request_id"],
            "confirmation_code": receipt["confirmation_code"],
            "tracking_key": receipt["tracking_key"],
        },
    )
    assert status_response.status_code == 200
    assert status_response.json()["status"] == "pending"
    assert "tracking_key" not in status_response.json()
    assert "email" not in status_response.json()

    wrong_key = await client.post(
        "/api/v1/privacy/requests/status",
        json={
            "request_id": receipt["request_id"],
            "confirmation_code": receipt["confirmation_code"],
            "tracking_key": "x" * 43,
        },
    )
    assert wrong_key.status_code == 404


def _signed_request(user_id: str, app_secret: str) -> str:
    payload = base64.urlsafe_b64encode(
        json.dumps({"algorithm": "HMAC-SHA256", "user_id": user_id}).encode()
    ).decode().rstrip("=")
    signature = hmac.new(app_secret.encode(), payload.encode("ascii"), hashlib.sha256).digest()
    encoded_signature = base64.urlsafe_b64encode(signature).decode().rstrip("=")
    return f"{encoded_signature}.{payload}"


@pytest.mark.asyncio
async def test_meta_signed_deletion_callback_is_verified_deduplicated_and_tracks_request(
    client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app_secret = "test-only-meta-app-secret-value"
    monkeypatch.setenv("META_APP_ID", "test-meta-app-id")
    monkeypatch.setenv("META_APP_SECRET", app_secret)
    monkeypatch.setenv("FRONTEND_URL", "https://loop.raadsystems.tech")
    get_settings.cache_clear()
    signed = _signed_request("meta-user-123", app_secret)

    response = await client.post(
        "/api/v1/privacy/meta-data-deletion",
        data={"signed_request": signed},
    )
    assert response.status_code == 200
    callback = response.json()
    assert callback["confirmation_code"]
    assert "https://loop.raadsystems.tech/data-deletion#request_id=" in callback["url"]

    fragment = parse_qs(urlparse(callback["url"]).fragment)
    request_id = fragment["request_id"][0]
    tracking_key = fragment["tracking_key"][0]
    confirmation_code = fragment["confirmation_code"][0]
    status_response = await client.post(
        "/api/v1/privacy/requests/status",
        json={
            "request_id": request_id,
            "confirmation_code": confirmation_code,
            "tracking_key": tracking_key,
        },
    )
    assert status_response.status_code == 200
    assert status_response.json()["request_type"] == "data_deletion"
    assert status_response.json()["status"] == "pending"
    assert "meta-user-123" not in response.text
    assert "meta-user-123" not in status_response.text

    duplicate = await client.post(
        "/api/v1/privacy/meta-data-deletion",
        data={"signed_request": signed},
    )
    assert duplicate.status_code == 200
    assert duplicate.json() == callback
    rows = (await db_session.execute(select(PublicPrivacyRequest))).scalars().all()
    assert len(rows) == 1
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_meta_deletion_callback_rejects_invalid_signature_without_queueing(
    client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("META_APP_SECRET", "test-only-meta-app-secret-value")
    get_settings.cache_clear()
    response = await client.post(
        "/api/v1/privacy/meta-data-deletion",
        data={"signed_request": _signed_request("meta-user-456", "wrong-signing-secret")},
    )
    assert response.status_code == 401
    assert (await db_session.execute(select(PublicPrivacyRequest))).scalars().all() == []
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_privacy_request_queue_is_superadmin_only_and_can_update_public_status(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    guest = await client.get("/api/v1/admin/privacy-requests")
    assert guest.status_code == 401

    request_response = await client.post(
        "/api/v1/privacy/requests",
        json={
            "request_type": "data_deletion",
            "full_name": "Request Owner",
            "email": "owner@example.com",
        },
    )
    assert request_response.status_code == 201
    registration = await client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Platform Operator",
            "email": "operator@example.com",
            "password": "test-password-123",
            "organization_name": "Operator Workspace",
            "industry": "technology",
        },
    )
    assert registration.status_code == 201
    operator = (
        await db_session.execute(select(User).where(User.email == "operator@example.com"))
    ).scalar_one()
    headers = {"Authorization": f"Bearer {registration.json()['access_token']}"}

    forbidden = await client.get("/api/v1/admin/privacy-requests", headers=headers)
    assert forbidden.status_code == 403

    operator.is_superadmin = True
    await db_session.commit()
    allowed = await client.get("/api/v1/admin/privacy-requests", headers=headers)
    assert allowed.status_code == 200
    assert len(allowed.json()) == 1

    request_id = request_response.json()["request_id"]
    updated = await client.patch(
        f"/api/v1/admin/privacy-requests/{request_id}",
        headers=headers,
        json={
            "status": "verifying",
            "public_note": "We are verifying authority before taking action.",
            "internal_note": "Confirm organization authority before any deletion work.",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "verifying"
    assert updated.json()["public_note"] == "We are verifying authority before taking action."
