"""Payment gateway abstraction for future commercial billing integration."""

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(slots=True)
class CheckoutSessionResult:
    provider_name: str
    checkout_url: str | None
    external_session_id: str | None
    requires_manual_activation: bool = True


class PaymentGatewayProvider(ABC):
    """Abstract payment gateway interface (no live gateway until commercial terms confirmed)."""

    @abstractmethod
    async def create_checkout_session(
        self,
        *,
        organization_id: str,
        plan_code: str,
        billing_period: str,
        success_url: str,
        cancel_url: str,
    ) -> CheckoutSessionResult:
        """Create a billing checkout session for an organization."""


class ManualDeferredPaymentProvider(PaymentGatewayProvider):
    """Placeholder billing adapter pending final commercial payment gateway confirmation."""

    async def create_checkout_session(
        self,
        *,
        organization_id: str,
        plan_code: str,
        billing_period: str,
        success_url: str,
        cancel_url: str,
    ) -> CheckoutSessionResult:
        return CheckoutSessionResult(
            provider_name="deferred_manual",
            checkout_url=None,
            external_session_id=None,
            requires_manual_activation=True,
        )
