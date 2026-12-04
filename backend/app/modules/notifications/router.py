"""Notification history, previews, manual dispatch, templates, and reminder routes."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import require_permissions
from app.core.database import get_db
from app.core.pagination import PaginatedResponse
from app.core.permissions import Permission
from app.core.tenant_context import TenantContext
from app.modules.notifications.schemas import (
    NotificationAttemptOut,
    NotificationOut,
    NotificationPreviewOut,
    NotificationPreviewRequest,
    NotificationSendRequest,
    NotificationTemplateOut,
    NotificationTemplateUpsertRequest,
    ReminderOut,
)
from app.modules.notifications.service import (
    list_notification_attempts,
    list_notifications,
    list_reminders,
    list_templates,
    preview_notification,
    queue_manual_notification,
    upsert_template,
)

router = APIRouter(tags=["Notifications & Reminders"])


@router.get(
    "/notifications",
    response_model=PaginatedResponse[NotificationOut],
    summary="List organization notification delivery history",
)
async def get_notifications(
    patient_id: UUID | None = Query(default=None),
    channel: str | None = Query(default=None, pattern="^(whatsapp|sms)$"),
    status_filter: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    ctx: TenantContext = Depends(require_permissions(Permission.NOTIFICATION_READ)),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[NotificationOut]:
    return await list_notifications(
        db,
        ctx,
        patient_id=patient_id,
        channel=channel,
        status_filter=status_filter,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/notifications/{notification_id}/attempts",
    response_model=list[NotificationAttemptOut],
    summary="Get delivery attempts for a notification",
)
async def get_notification_attempts(
    notification_id: UUID,
    ctx: TenantContext = Depends(require_permissions(Permission.NOTIFICATION_READ)),
    db: AsyncSession = Depends(get_db),
) -> list[NotificationAttemptOut]:
    return await list_notification_attempts(db, ctx, notification_id)


@router.post(
    "/notifications/preview",
    response_model=NotificationPreviewOut,
    summary="Preview rendered notification template before sending",
)
async def post_notification_preview(
    payload: NotificationPreviewRequest,
    ctx: TenantContext = Depends(require_permissions(Permission.NOTIFICATION_READ)),
    db: AsyncSession = Depends(get_db),
) -> NotificationPreviewOut:
    return await preview_notification(db, ctx, payload)


@router.post(
    "/notifications/send",
    response_model=NotificationOut,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Queue a patient notification via background outbox",
)
async def post_send_notification(
    payload: NotificationSendRequest,
    ctx: TenantContext = Depends(require_permissions(Permission.NOTIFICATION_SEND)),
    db: AsyncSession = Depends(get_db),
) -> NotificationOut:
    return await queue_manual_notification(db, ctx, payload)


@router.get(
    "/notifications/templates",
    response_model=list[NotificationTemplateOut],
    summary="List organization and default multi-language templates",
)
async def get_notification_templates(
    ctx: TenantContext = Depends(require_permissions(Permission.NOTIFICATION_READ)),
    db: AsyncSession = Depends(get_db),
) -> list[NotificationTemplateOut]:
    return await list_templates(db, ctx)


@router.put(
    "/notifications/templates",
    response_model=NotificationTemplateOut,
    summary="Create or update an organization notification template override",
)
async def put_notification_template(
    payload: NotificationTemplateUpsertRequest,
    ctx: TenantContext = Depends(require_permissions(Permission.ORG_UPDATE)),
    db: AsyncSession = Depends(get_db),
) -> NotificationTemplateOut:
    return await upsert_template(db, ctx, payload)


@router.get(
    "/reminders",
    response_model=PaginatedResponse[ReminderOut],
    summary="List scheduled reminders for the organization",
)
async def get_reminders(
    status_filter: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    ctx: TenantContext = Depends(require_permissions(Permission.NOTIFICATION_READ)),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[ReminderOut]:
    return await list_reminders(
        db,
        ctx,
        status_filter=status_filter,
        page=page,
        page_size=page_size,
    )
