"""Provider interfaces and result types for WhatsApp Cloud API and SMS adapters."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class DeliveryResult:
    """Normalized outbound delivery outcome from WhatsApp or SMS providers."""

    success: bool
    provider_name: str
    provider_message_id: str | None = None
    http_status_code: int | None = None
    retryable: bool = False
    error_code: str | None = None
    error_message: str | None = None


class WhatsAppProvider(ABC):
    """Abstract interface for WhatsApp Business Platform Cloud API operations."""

    @abstractmethod
    async def send_text(
        self,
        *,
        phone_number_id: str,
        access_token: str,
        to_phone: str,
        body: str,
    ) -> DeliveryResult:
        """Send a session/customer-service window text message."""

    @abstractmethod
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
        """Send an approved WhatsApp business-initiated template message."""

    @abstractmethod
    async def get_message_status(
        self,
        *,
        access_token: str,
        message_id: str,
    ) -> dict[str, Any]:
        """Fetch message metadata/status if supported."""

    @abstractmethod
    async def validate_connection(
        self,
        *,
        waba_id: str,
        phone_number_id: str,
        access_token: str,
    ) -> dict[str, Any]:
        """Verify token and phone number ownership against Meta Graph API."""


class SMSProvider(ABC):
    """Abstract interface for pluggable SMS providers."""

    provider_name: str

    @abstractmethod
    async def send_sms(
        self,
        *,
        to_phone: str,
        body: str,
        sender_id: str | None = None,
        credentials: dict[str, Any] | None = None,
        provider_settings: dict[str, Any] | None = None,
    ) -> DeliveryResult:
        """Send an SMS message through the configured provider."""
