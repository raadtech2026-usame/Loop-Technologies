"""Pluggable SMS provider adapters (Mock, Twilio, Africa's Talking, Custom HTTP)."""

from typing import Any
from uuid import uuid4

import httpx

from app.core.config import get_settings
from app.core.logging import get_logger
from app.integrations.contracts import DeliveryResult, SMSProvider

logger = get_logger(__name__)


class MockSMSProvider(SMSProvider):
    """Testable non-production SMS adapter for local dev and automated tests."""

    provider_name = "mock"
    sent_messages: list[dict[str, str | None]] = []

    async def send_sms(
        self,
        *,
        to_phone: str,
        body: str,
        sender_id: str | None = None,
        credentials: dict[str, Any] | None = None,
        provider_settings: dict[str, Any] | None = None,
    ) -> DeliveryResult:
        if get_settings().environment == "production":
            return DeliveryResult(
                success=False,
                provider_name=self.provider_name,
                retryable=False,
                error_code="mock_provider_disabled",
                error_message="Mock SMS delivery is disabled in production",
            )
        msg_id = f"mock_sms_{uuid4().hex[:16]}"
        self.sent_messages.append({"id": msg_id, "sender_id": sender_id, "length": str(len(body))})
        return DeliveryResult(
            success=True,
            provider_name=self.provider_name,
            provider_message_id=msg_id,
            http_status_code=200,
        )


class TwilioSMSProvider(SMSProvider):
    """Twilio Programmable SMS REST adapter (verify destination country support before enabling)."""

    provider_name = "twilio"

    async def send_sms(
        self,
        *,
        to_phone: str,
        body: str,
        sender_id: str | None = None,
        credentials: dict[str, Any] | None = None,
        provider_settings: dict[str, Any] | None = None,
    ) -> DeliveryResult:
        creds = credentials or {}
        account_sid = str(creds.get("account_sid", ""))
        auth_token = str(creds.get("auth_token", ""))
        from_number = sender_id or str(creds.get("from_number", ""))
        if not account_sid or not auth_token or not from_number:
            return DeliveryResult(
                success=False,
                provider_name=self.provider_name,
                retryable=False,
                error_code="missing_credentials",
                error_message="Twilio account_sid, auth_token, and sender_id/from_number are required",
            )

        url = f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json"
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    url,
                    auth=(account_sid, auth_token),
                    data={"To": to_phone, "From": from_number, "Body": body},
                )
        except httpx.HTTPError as exc:
            logger.warning("twilio_http_error", error_type=type(exc).__name__)
            return DeliveryResult(
                success=False,
                provider_name=self.provider_name,
                retryable=True,
                error_code="http_transport_error",
                error_message="Network error reaching Twilio API",
            )

        data = (
            resp.json()
            if resp.headers.get("content-type", "").startswith("application/json")
            else {}
        )
        if 200 <= resp.status_code < 300:
            return DeliveryResult(
                success=True,
                provider_name=self.provider_name,
                provider_message_id=str(data.get("sid", "")),
                http_status_code=resp.status_code,
            )

        return DeliveryResult(
            success=False,
            provider_name=self.provider_name,
            http_status_code=resp.status_code,
            retryable=resp.status_code in {429, 500, 502, 503, 504},
            error_code=str(data.get("code", resp.status_code)),
            error_message=str(data.get("message", "Twilio SMS request failed"))[:480],
        )


class AfricasTalkingSMSProvider(SMSProvider):
    """Africa's Talking SMS adapter supporting East African carriers where enabled."""

    provider_name = "africastalking"

    async def send_sms(
        self,
        *,
        to_phone: str,
        body: str,
        sender_id: str | None = None,
        credentials: dict[str, Any] | None = None,
        provider_settings: dict[str, Any] | None = None,
    ) -> DeliveryResult:
        creds = credentials or {}
        username = str(creds.get("username", ""))
        api_key = str(creds.get("api_key", ""))
        if not username or not api_key:
            return DeliveryResult(
                success=False,
                provider_name=self.provider_name,
                retryable=False,
                error_code="missing_credentials",
                error_message="Africa's Talking username and api_key are required",
            )

        is_sandbox = username == "sandbox"
        url = (
            "https://api.sandbox.africastalking.com/version1/messaging"
            if is_sandbox
            else "https://api.africastalking.com/version1/messaging"
        )
        form: dict[str, str] = {"username": username, "to": to_phone, "message": body}
        if sender_id:
            form["from"] = sender_id

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    url,
                    headers={"apiKey": api_key, "Accept": "application/json"},
                    data=form,
                )
        except httpx.HTTPError as exc:
            logger.warning("africastalking_http_error", error_type=type(exc).__name__)
            return DeliveryResult(
                success=False,
                provider_name=self.provider_name,
                retryable=True,
                error_code="http_transport_error",
                error_message="Network error reaching Africa's Talking API",
            )

        if 200 <= resp.status_code < 300:
            data = resp.json()
            recipients = data.get("SMSMessageData", {}).get("Recipients", [])
            msg_id = recipients[0].get("messageId") if recipients else None
            return DeliveryResult(
                success=True,
                provider_name=self.provider_name,
                provider_message_id=str(msg_id) if msg_id else None,
                http_status_code=resp.status_code,
            )

        return DeliveryResult(
            success=False,
            provider_name=self.provider_name,
            http_status_code=resp.status_code,
            retryable=resp.status_code in {429, 500, 502, 503, 504},
            error_code=str(resp.status_code),
            error_message="Africa's Talking SMS request failed",
        )


class CustomHTTPSMSProvider(SMSProvider):
    """Generic webhook-style HTTP SMS gateway adapter for regional telecom aggregators."""

    provider_name = "custom_http"

    async def send_sms(
        self,
        *,
        to_phone: str,
        body: str,
        sender_id: str | None = None,
        credentials: dict[str, Any] | None = None,
        provider_settings: dict[str, Any] | None = None,
    ) -> DeliveryResult:
        creds = credentials or {}
        settings_map = provider_settings or {}
        endpoint = str(settings_map.get("endpoint_url", "")).strip()
        api_key = str(creds.get("api_key", ""))
        if not endpoint:
            return DeliveryResult(
                success=False,
                provider_name=self.provider_name,
                retryable=False,
                error_code="missing_endpoint",
                error_message="Custom HTTP SMS endpoint_url is required",
            )
        headers: dict[str, str] = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    endpoint,
                    headers=headers,
                    json={"to": to_phone, "message": body, "sender_id": sender_id},
                )
        except httpx.HTTPError:
            return DeliveryResult(
                success=False,
                provider_name=self.provider_name,
                retryable=True,
                error_code="http_transport_error",
                error_message="Network error reaching custom SMS gateway",
            )

        if 200 <= resp.status_code < 300:
            data = resp.json() if "application/json" in resp.headers.get("content-type", "") else {}
            return DeliveryResult(
                success=True,
                provider_name=self.provider_name,
                provider_message_id=str(data.get("message_id", uuid4().hex)),
                http_status_code=resp.status_code,
            )

        return DeliveryResult(
            success=False,
            provider_name=self.provider_name,
            http_status_code=resp.status_code,
            retryable=resp.status_code in {429, 500, 502, 503, 504},
            error_code=str(resp.status_code),
            error_message="Custom SMS gateway rejected request",
        )


class UnsupportedSMSProvider(SMSProvider):
    """Fail closed when deployment configuration names an unknown provider."""

    def __init__(self, provider_name: str) -> None:
        self.provider_name = provider_name

    async def send_sms(
        self,
        *,
        to_phone: str,
        body: str,
        sender_id: str | None = None,
        credentials: dict[str, Any] | None = None,
        provider_settings: dict[str, Any] | None = None,
    ) -> DeliveryResult:
        return DeliveryResult(
            success=False,
            provider_name=self.provider_name,
            retryable=False,
            error_code="unsupported_provider",
            error_message="Configured SMS provider is not supported",
        )


def get_sms_provider(provider_name: str) -> SMSProvider:
    """Resolve SMSProvider adapter by configured provider name."""
    providers: dict[str, SMSProvider] = {
        "mock": MockSMSProvider(),
        "twilio": TwilioSMSProvider(),
        "africastalking": AfricasTalkingSMSProvider(),
        "custom_http": CustomHTTPSMSProvider(),
    }
    return providers.get(provider_name, UnsupportedSMSProvider(provider_name))
