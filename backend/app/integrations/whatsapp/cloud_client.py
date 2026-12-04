"""Meta WhatsApp Business Platform Cloud API provider implementation."""

from typing import Any

import httpx

from app.core.config import get_settings
from app.core.logging import get_logger
from app.integrations.contracts import DeliveryResult, WhatsAppProvider

logger = get_logger(__name__)

_RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


class MetaWhatsAppCloudProvider(WhatsAppProvider):
    """Official Meta Graph API client for WhatsApp Cloud API."""

    def __init__(self, timeout_seconds: float = 15.0) -> None:
        self._timeout = timeout_seconds

    def _base_url(self) -> str:
        version = get_settings().meta_graph_api_version
        return f"https://graph.facebook.com/{version}"

    @staticmethod
    def _normalize_wa_phone(phone: str) -> str:
        return phone.lstrip("+").strip()

    async def send_text(
        self,
        *,
        phone_number_id: str,
        access_token: str,
        to_phone: str,
        body: str,
    ) -> DeliveryResult:
        """Send free-form text (valid only within active 24h customer-service window)."""
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": self._normalize_wa_phone(to_phone),
            "type": "text",
            "text": {"preview_url": False, "body": body},
        }
        return await self._post_message(
            phone_number_id=phone_number_id,
            access_token=access_token,
            payload=payload,
        )

    async def send_template(
        self,
        *,
        phone_number_id: str,
        access_token: str,
        to_phone: str,
        template_name: str,
        language_code: str,
        components: list[dict[str, Any]] | None = None,
    ) -> DeliveryResult:
        """Send an approved WhatsApp template message (required for business-initiated reminders)."""
        template_obj: dict[str, Any] = {
            "name": template_name,
            "language": {"code": language_code},
        }
        if components:
            template_obj["components"] = components

        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": self._normalize_wa_phone(to_phone),
            "type": "template",
            "template": template_obj,
        }
        return await self._post_message(
            phone_number_id=phone_number_id,
            access_token=access_token,
            payload=payload,
        )

    async def _post_message(
        self,
        *,
        phone_number_id: str,
        access_token: str,
        payload: dict[str, Any],
    ) -> DeliveryResult:
        url = f"{self._base_url()}/{phone_number_id}/messages"
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.post(url, json=payload, headers=headers)
        except httpx.TimeoutException:
            return DeliveryResult(
                success=False,
                provider_name="meta_whatsapp_cloud",
                retryable=True,
                error_code="timeout",
                error_message="Meta Cloud API request timed out",
            )
        except httpx.HTTPError as exc:
            logger.warning("whatsapp_http_transport_error", error_type=type(exc).__name__)
            return DeliveryResult(
                success=False,
                provider_name="meta_whatsapp_cloud",
                retryable=True,
                error_code="http_transport_error",
                error_message="Network error communicating with Meta Cloud API",
            )

        data: dict[str, Any] = {}
        try:
            data = resp.json()
        except ValueError:
            data = {}

        if 200 <= resp.status_code < 300:
            messages = data.get("messages") or []
            msg_id = messages[0].get("id") if messages else None
            return DeliveryResult(
                success=True,
                provider_name="meta_whatsapp_cloud",
                provider_message_id=str(msg_id) if msg_id else None,
                http_status_code=resp.status_code,
            )

        err = data.get("error") or {}
        err_code = str(err.get("code", resp.status_code))
        err_msg = str(err.get("message", "Meta Cloud API returned an error"))[:480]
        retryable = resp.status_code in _RETRYABLE_STATUS_CODES or err_code in {"130429", "131016"}
        return DeliveryResult(
            success=False,
            provider_name="meta_whatsapp_cloud",
            http_status_code=resp.status_code,
            retryable=retryable,
            error_code=err_code,
            error_message=err_msg,
        )

    async def get_message_status(
        self,
        *,
        access_token: str,
        message_id: str,
    ) -> dict[str, Any]:
        # Meta Cloud API primarily delivers message statuses asynchronously via webhooks.
        return {
            "provider": "meta_whatsapp_cloud",
            "message_id": message_id,
            "note": "Statuses are updated via Meta webhook callbacks.",
        }

    async def validate_connection(
        self,
        *,
        waba_id: str,
        phone_number_id: str,
        access_token: str,
    ) -> dict[str, Any]:
        url = f"{self._base_url()}/{phone_number_id}"
        headers = {"Authorization": f"Bearer {access_token}"}
        params = {"fields": "id,display_phone_number,verified_name,quality_rating"}
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.get(url, headers=headers, params=params)
        if resp.status_code >= 400:
            raise ValueError(f"Meta Graph API validation failed with HTTP {resp.status_code}")
        data: dict[str, Any] = resp.json()
        data["waba_id"] = waba_id
        return data
