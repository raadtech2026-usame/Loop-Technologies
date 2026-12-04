"""SMS settings and delivery webhook API routes."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Header, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import require_permissions
from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import UnauthorizedError
from app.core.permissions import Permission
from app.core.security import constant_time_equals
from app.core.tenant_context import TenantContext
from app.modules.notifications.models import Notification
from app.modules.sms.schemas import (
    SMSIntegrationOut,
    SMSIntegrationUpdateRequest,
    SMSProviderCatalogItem,
)
from app.modules.sms.service import (
    get_sms_settings,
    list_sms_provider_catalog,
    upsert_sms_settings,
)

router = APIRouter(tags=["SMS Integration"])


class SMSStatusCallback(BaseModel):
    provider_message_id: str
    status: str
    error_code: str | None = None
    error_message: str | None = None


@router.get(
    "/sms/providers",
    response_model=list[SMSProviderCatalogItem],
    summary="List available SMS adapters and Somalia/regional coverage requirements",
)
async def get_sms_providers(
    _ctx: TenantContext = Depends(require_permissions(Permission.INTEGRATION_READ)),
) -> list[SMSProviderCatalogItem]:
    return list_sms_provider_catalog()


@router.get(
    "/sms/settings",
    response_model=SMSIntegrationOut,
    summary="Get organization SMS provider settings",
)
async def read_sms_settings(
    ctx: TenantContext = Depends(require_permissions(Permission.INTEGRATION_READ)),
    db: AsyncSession = Depends(get_db),
) -> SMSIntegrationOut:
    return await get_sms_settings(db, ctx)


@router.put(
    "/sms/settings",
    response_model=SMSIntegrationOut,
    summary="Configure organization SMS provider settings and encrypted credentials",
)
async def put_sms_settings(
    payload: SMSIntegrationUpdateRequest,
    ctx: TenantContext = Depends(require_permissions(Permission.INTEGRATION_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> SMSIntegrationOut:
    return await upsert_sms_settings(db, ctx, payload)


@router.post(
    "/webhooks/sms/status",
    summary="Receive signed SMS provider delivery status callback",
)
async def sms_delivery_status_webhook(
    payload: SMSStatusCallback,
    _request: Request,
    x_sms_webhook_secret: str | None = Header(default=None),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    expected = get_settings().sms_webhook_secret
    if (
        not expected
        or not x_sms_webhook_secret
        or not constant_time_equals(x_sms_webhook_secret, expected)
    ):
        raise UnauthorizedError("Invalid SMS webhook secret")

    notif = (
        await db.execute(
            select(Notification).where(
                Notification.provider_message_id == payload.provider_message_id
            )
        )
    ).scalar_one_or_none()
    if notif is None:
        return {"status": "ignored"}

    now = datetime.now(UTC)
    norm = payload.status.lower()
    if norm == "delivered":
        notif.status = "delivered"
        notif.delivered_at = now
    elif norm in ("failed", "undelivered"):
        notif.status = "failed"
        notif.failed_at = now
        notif.last_error_code = payload.error_code
        notif.last_error_message = payload.error_message[:480] if payload.error_message else None
    await db.commit()
    return {"status": "updated"}
