"""Follow-up schedule API routes."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import require_permissions
from app.core.database import get_db
from app.core.pagination import PaginatedResponse
from app.core.permissions import Permission
from app.core.tenant_context import TenantContext
from app.modules.followups.schemas import (
    FollowUpCreateRequest,
    FollowUpOut,
    FollowUpUpdateRequest,
)
from app.modules.followups.service import create_followup, list_followups, update_followup

router = APIRouter(prefix="/follow-ups", tags=["Follow-ups"])


@router.get(
    "",
    response_model=PaginatedResponse[FollowUpOut],
    summary="List organization follow-ups",
)
async def get_followups(
    patient_id: UUID | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    ctx: TenantContext = Depends(require_permissions(Permission.APPOINTMENT_READ)),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[FollowUpOut]:
    return await list_followups(
        db,
        ctx,
        patient_id=patient_id,
        status_filter=status_filter,
        page=page,
        page_size=page_size,
    )


@router.post(
    "",
    response_model=FollowUpOut,
    status_code=status.HTTP_201_CREATED,
    summary="Schedule a patient follow-up",
)
async def post_followup(
    payload: FollowUpCreateRequest,
    ctx: TenantContext = Depends(require_permissions(Permission.APPOINTMENT_CREATE)),
    db: AsyncSession = Depends(get_db),
) -> FollowUpOut:
    return await create_followup(db, ctx, payload)


@router.patch(
    "/{followup_id}", response_model=FollowUpOut, summary="Update follow-up status or notes"
)
async def patch_followup(
    followup_id: UUID,
    payload: FollowUpUpdateRequest,
    ctx: TenantContext = Depends(require_permissions(Permission.APPOINTMENT_UPDATE)),
    db: AsyncSession = Depends(get_db),
) -> FollowUpOut:
    return await update_followup(db, ctx, followup_id, payload)
