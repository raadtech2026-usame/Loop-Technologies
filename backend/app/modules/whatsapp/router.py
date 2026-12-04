"""WhatsApp onboarding management routes and Meta Cloud API webhook endpoints."""

from fastapi import APIRouter, Depends, Query, Request, Response, status
from fastapi.responses import PlainTextResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import require_permissions
from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.permissions import Permission
from app.core.security import constant_time_equals, verify_hmac_sha256
from app.core.tenant_context import TenantContext
from app.modules.whatsapp.schemas import (
    WhatsAppConnectRequest,
    WhatsAppIntegrationOut,
    WhatsAppOAuthExchangeRequest,
    WhatsAppRotateTokenRequest,
    WhatsAppWebhookEventOut,
)
from app.modules.whatsapp.service import (
    connect_whatsapp_account,
    disconnect_whatsapp_account,
    exchange_whatsapp_oauth_code,
    get_whatsapp_connection,
    ingest_whatsapp_webhook,
    list_whatsapp_webhook_events,
    rotate_whatsapp_token,
    validate_whatsapp_connection,
)

router = APIRouter(tags=["WhatsApp Integration"])


@router.get(
    "/whatsapp/connection",
    response_model=WhatsAppIntegrationOut | None,
    summary="Get organization WhatsApp Business Cloud API connection",
)
async def read_whatsapp_connection(
    ctx: TenantContext = Depends(require_permissions(Permission.INTEGRATION_READ)),
    db: AsyncSession = Depends(get_db),
) -> WhatsAppIntegrationOut | None:
    return await get_whatsapp_connection(db, ctx)


@router.post(
    "/whatsapp/connect",
    response_model=WhatsAppIntegrationOut,
    summary="Connect or update organization WhatsApp Business account",
)
async def post_whatsapp_connect(
    payload: WhatsAppConnectRequest,
    ctx: TenantContext = Depends(require_permissions(Permission.INTEGRATION_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> WhatsAppIntegrationOut:
    return await connect_whatsapp_account(db, ctx, payload)


@router.post(
    "/whatsapp/oauth/exchange",
    response_model=WhatsAppIntegrationOut,
    summary="Exchange Meta OAuth code for organization WhatsApp Business access",
)
async def post_whatsapp_oauth_exchange(
    payload: WhatsAppOAuthExchangeRequest,
    ctx: TenantContext = Depends(require_permissions(Permission.INTEGRATION_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> WhatsAppIntegrationOut:
    return await exchange_whatsapp_oauth_code(db, ctx, payload)


@router.post(
    "/whatsapp/rotate-token",
    response_model=WhatsAppIntegrationOut,
    summary="Rotate encrypted WhatsApp Cloud API access token",
)
async def post_whatsapp_rotate_token(
    payload: WhatsAppRotateTokenRequest,
    ctx: TenantContext = Depends(require_permissions(Permission.INTEGRATION_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> WhatsAppIntegrationOut:
    return await rotate_whatsapp_token(db, ctx, payload)


@router.post(
    "/whatsapp/disconnect",
    response_model=WhatsAppIntegrationOut,
    summary="Disconnect organization WhatsApp Business account",
)
async def post_whatsapp_disconnect(
    ctx: TenantContext = Depends(require_permissions(Permission.INTEGRATION_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> WhatsAppIntegrationOut:
    return await disconnect_whatsapp_account(db, ctx)


@router.post(
    "/whatsapp/validate",
    response_model=WhatsAppIntegrationOut,
    summary="Validate WhatsApp connection against Meta Graph API",
)
async def post_whatsapp_validate(
    ctx: TenantContext = Depends(require_permissions(Permission.INTEGRATION_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> WhatsAppIntegrationOut:
    return await validate_whatsapp_connection(db, ctx)


@router.get(
    "/whatsapp/webhooks/events",
    response_model=list[WhatsAppWebhookEventOut],
    summary="List recent WhatsApp webhook events for the organization",
)
async def get_whatsapp_webhook_events(
    ctx: TenantContext = Depends(require_permissions(Permission.INTEGRATION_READ)),
    db: AsyncSession = Depends(get_db),
) -> list[WhatsAppWebhookEventOut]:
    return await list_whatsapp_webhook_events(db, ctx)


@router.get(
    "/webhooks/whatsapp",
    response_class=PlainTextResponse,
    summary="Meta WhatsApp Cloud API webhook verification endpoint",
)
async def verify_whatsapp_webhook(
    hub_mode: str | None = Query(default=None, alias="hub.mode"),
    hub_verify_token: str | None = Query(default=None, alias="hub.verify_token"),
    hub_challenge: str | None = Query(default=None, alias="hub.challenge"),
) -> Response:
    settings = get_settings()
    expected = settings.meta_webhook_verify_token
    if (
        hub_mode == "subscribe"
        and expected
        and hub_verify_token is not None
        and hub_challenge is not None
        and constant_time_equals(hub_verify_token, expected)
    ):
        return PlainTextResponse(content=hub_challenge, status_code=status.HTTP_200_OK)
    raise ForbiddenError("Invalid webhook verification token", code="invalid_verify_token")


@router.post(
    "/webhooks/whatsapp",
    status_code=status.HTTP_200_OK,
    summary="Meta WhatsApp Cloud API incoming webhook receiver",
)
async def receive_whatsapp_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> dict[str, str | bool]:
    settings = get_settings()
    raw_body = await request.body()
    sig_header = request.headers.get("X-Hub-Signature-256")
    if not verify_hmac_sha256(raw_body, sig_header, settings.meta_app_secret):
        raise UnauthorizedError("Invalid X-Hub-Signature-256 signature", code="invalid_signature")

    evt, is_duplicate = await ingest_whatsapp_webhook(db, raw_body)
    if not is_duplicate and evt.organization_id is not None and settings.environment != "test":
        from app.workers.tasks import process_whatsapp_webhook_event

        process_whatsapp_webhook_event.delay(str(evt.id))

    return {"status": "accepted", "duplicate": is_duplicate}
