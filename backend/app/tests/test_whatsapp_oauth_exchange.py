"""Meta Embedded Signup server-side exchange and onboarding tests."""

import pytest
import respx
from httpx import AsyncClient, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.modules.whatsapp.models import WhatsAppIntegration
from app.tests.test_auth_and_tenancy import _register_org


@pytest.mark.asyncio
async def test_embedded_signup_exchanges_subscribes_registers_and_tenant_scopes(
    client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("META_APP_ID", "test-public-app-id")
    monkeypatch.setenv("META_APP_SECRET", "test-meta-secret-value")
    monkeypatch.setenv("META_GRAPH_API_VERSION", "v27.0")
    get_settings.cache_clear()
    org = await _register_org(client, email="whatsapp-oauth@example.com", org_name="OAuth Workspace")

    with respx.mock(assert_all_called=True) as graph:
        token_request = graph.get("https://graph.facebook.com/v27.0/oauth/access_token").mock(
            return_value=Response(200, json={"access_token": "temporary-business-token"})
        )
        phone_request = graph.get("https://graph.facebook.com/v27.0/phone-456").mock(
            return_value=Response(200, json={"display_phone_number": "+252610000456", "verified_name": "Workspace"})
        )
        account_request = graph.get("https://graph.facebook.com/v27.0/waba-123").mock(
            return_value=Response(200, json={"name": "OAuth Workspace"})
        )
        subscribe_request = graph.post("https://graph.facebook.com/v27.0/waba-123/subscribed_apps").mock(
            return_value=Response(200, json={"success": True})
        )
        register_request = graph.post("https://graph.facebook.com/v27.0/phone-456/register").mock(
            return_value=Response(200, json={"success": True})
        )

        response = await client.post(
            "/api/v1/whatsapp/oauth/exchange",
            headers={"Authorization": f"Bearer {org['access_token']}"},
            json={
                "code": "temporary-oauth-code",
                "waba_id": "waba-123",
                "phone_number_id": "phone-456",
                "registration_pin": "123456",
            },
        )

    assert response.status_code == 200, response.text
    assert response.json()["organization_id"] == org["active_organization_id"]
    assert response.json()["business_name"] == "OAuth Workspace"
    assert response.json()["display_phone_number"] == "+252610000456"
    assert "access_token" not in response.json()
    assert token_request.calls[0].request.url.params.get("redirect_uri") is None
    assert phone_request.called and account_request.called and subscribe_request.called and register_request.called
    assert register_request.calls[0].request.content == b'{"messaging_product":"whatsapp","pin":"123456"}'

    integration = (
        await db_session.execute(
            select(WhatsAppIntegration).where(WhatsAppIntegration.phone_number_id == "phone-456")
        )
    ).scalar_one()
    assert str(integration.organization_id) == org["active_organization_id"]
    assert integration.encrypted_access_token != "temporary-business-token"


@pytest.mark.asyncio
async def test_embedded_signup_requires_six_digit_registration_pin(client: AsyncClient) -> None:
    org = await _register_org(client, email="whatsapp-pin@example.com", org_name="PIN Workspace")
    response = await client.post(
        "/api/v1/whatsapp/oauth/exchange",
        headers={"Authorization": f"Bearer {org['access_token']}"},
        json={"code": "temporary-code", "waba_id": "waba-123", "phone_number_id": "phone-456", "registration_pin": "123"},
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_meta_code_exchange_failure_is_sanitized_and_does_not_create_connection(
    client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("META_APP_ID", "test-public-app-id")
    monkeypatch.setenv("META_APP_SECRET", "test-meta-secret-value")
    monkeypatch.setenv("META_GRAPH_API_VERSION", "v27.0")
    get_settings.cache_clear()
    org = await _register_org(client, email="whatsapp-exchange-failure@example.com", org_name="Failure Workspace")

    with respx.mock(assert_all_called=True) as graph:
        graph.get("https://graph.facebook.com/v27.0/oauth/access_token").mock(
            return_value=Response(400, json={"error": {"message": "Private provider detail should stay server-side"}})
        )
        response = await client.post(
            "/api/v1/whatsapp/oauth/exchange",
            headers={"Authorization": f"Bearer {org['access_token']}"},
            json={"code": "temporary-code", "waba_id": "waba-123", "phone_number_id": "phone-456", "registration_pin": "123456"},
        )

    assert response.status_code == 422
    assert "Private provider detail" not in response.text
    assert "test-meta-secret-value" not in response.text
    assert (await db_session.execute(select(WhatsAppIntegration))).scalars().all() == []
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_oauth_exchange_rejects_a_phone_number_owned_by_another_org(
    client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("META_APP_ID", "test-public-app-id")
    monkeypatch.setenv("META_APP_SECRET", "test-meta-secret-value")
    monkeypatch.setenv("META_GRAPH_API_VERSION", "v27.0")
    get_settings.cache_clear()
    owner = await _register_org(client, email="whatsapp-owner@example.com", org_name="Phone Owner")
    other = await _register_org(client, email="whatsapp-other@example.com", org_name="Other Workspace")
    initial = await client.post(
        "/api/v1/whatsapp/connect",
        headers={"Authorization": f"Bearer {owner['access_token']}"},
        json={
            "waba_id": "waba-owner",
            "phone_number_id": "shared-phone-id",
            "display_phone_number": "+252610000456",
            "business_name": "Phone Owner",
            "access_token": "test-business-access-token",
        },
    )
    assert initial.status_code == 200

    with respx.mock(assert_all_called=True) as graph:
        graph.get("https://graph.facebook.com/v27.0/oauth/access_token").mock(
            return_value=Response(200, json={"access_token": "other-business-token"})
        )
        graph.get("https://graph.facebook.com/v27.0/shared-phone-id").mock(
            return_value=Response(200, json={"display_phone_number": "+252610000456", "verified_name": "Other Workspace"})
        )
        graph.get("https://graph.facebook.com/v27.0/waba-other").mock(
            return_value=Response(200, json={"name": "Other Workspace"})
        )
        graph.post("https://graph.facebook.com/v27.0/waba-other/subscribed_apps").mock(
            return_value=Response(200, json={"success": True})
        )
        graph.post("https://graph.facebook.com/v27.0/shared-phone-id/register").mock(
            return_value=Response(200, json={"success": True})
        )
        response = await client.post(
            "/api/v1/whatsapp/oauth/exchange",
            headers={"Authorization": f"Bearer {other['access_token']}"},
            json={"code": "temporary-other-code", "waba_id": "waba-other", "phone_number_id": "shared-phone-id", "registration_pin": "123456"},
        )

    assert response.status_code == 409
    assert "already connected to another organization" in response.text
    connections = (await db_session.execute(select(WhatsAppIntegration))).scalars().all()
    assert len(connections) == 1
    assert str(connections[0].organization_id) == owner["active_organization_id"]
    get_settings.cache_clear()
