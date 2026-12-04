"""Unit coverage for SMS provider results and fail-closed configuration."""

import pytest
import respx
from httpx import Response

from app.core.config import get_settings
from app.integrations.sms.adapters import (
    AfricasTalkingSMSProvider,
    MockSMSProvider,
    TwilioSMSProvider,
    get_sms_provider,
)


@pytest.mark.asyncio
async def test_mock_sms_records_metadata_without_message_body() -> None:
    provider = MockSMSProvider()
    result = await provider.send_sms(to_phone="+252611111111", body="private reminder")

    assert result.success is True
    assert result.provider_message_id
    assert "private reminder" not in str(provider.sent_messages[-1])


@pytest.mark.asyncio
async def test_mock_sms_is_disabled_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("SECRET_KEY", "test-production-secret-key-with-32-chars")
    monkeypatch.setenv("ENCRYPTION_KEY", "MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://test:test@postgres:5432/loop_test")
    monkeypatch.setenv("REDIS_URL", "redis://redis:6379/0")
    monkeypatch.setenv("FRONTEND_URL", "https://app.example.invalid")
    monkeypatch.setenv("BACKEND_CORS_ORIGINS", '["https://app.example.invalid"]')
    get_settings.cache_clear()
    try:
        result = await MockSMSProvider().send_sms(to_phone="+252611111111", body="reminder")
    finally:
        get_settings.cache_clear()

    assert result.success is False
    assert result.error_code == "mock_provider_disabled"


def test_unknown_provider_fails_closed_instead_of_using_mock() -> None:
    provider = get_sms_provider("misconfigured-provider")
    assert provider.provider_name == "misconfigured-provider"
    assert not isinstance(provider, MockSMSProvider)


@pytest.mark.asyncio
async def test_twilio_adapter_returns_provider_message_id() -> None:
    with respx.mock(assert_all_called=True) as router:
        router.post("https://api.twilio.com/2010-04-01/Accounts/AC123/Messages.json").mock(
            return_value=Response(201, json={"sid": "SM123"})
        )
        result = await TwilioSMSProvider().send_sms(
            to_phone="+252611111111",
            body="reminder",
            sender_id="+15005550006",
            credentials={"account_sid": "AC123", "auth_token": "token"},
        )

    assert result.success is True
    assert result.provider_message_id == "SM123"


@pytest.mark.asyncio
async def test_africas_talking_rejects_missing_credentials() -> None:
    result = await AfricasTalkingSMSProvider().send_sms(to_phone="+252611111111", body="reminder")

    assert result.success is False
    assert result.error_code == "missing_credentials"
