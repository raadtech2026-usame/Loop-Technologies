"""Medication catalog and reminder schedule API routes."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import require_permissions
from app.core.database import get_db
from app.core.pagination import PaginatedResponse
from app.core.permissions import Permission
from app.core.tenant_context import TenantContext
from app.modules.medications.schemas import (
    MedicationCatalogCreateRequest,
    MedicationCatalogOut,
    MedicationScheduleCreateRequest,
    MedicationScheduleOut,
    MedicationScheduleUpdateRequest,
)
from app.modules.medications.service import (
    create_medication_catalog_item,
    create_medication_schedule,
    list_medication_catalog,
    list_medication_schedules,
    update_medication_schedule,
)

router = APIRouter(prefix="/medications", tags=["Medications"])


@router.get(
    "/catalog",
    response_model=list[MedicationCatalogOut],
    summary="List organization medication catalog",
)
async def get_catalog(
    ctx: TenantContext = Depends(require_permissions(Permission.MEDICATION_READ)),
    db: AsyncSession = Depends(get_db),
) -> list[MedicationCatalogOut]:
    return await list_medication_catalog(db, ctx)


@router.post(
    "/catalog",
    response_model=MedicationCatalogOut,
    status_code=status.HTTP_201_CREATED,
    summary="Add medication item to organization catalog",
)
async def post_catalog(
    payload: MedicationCatalogCreateRequest,
    ctx: TenantContext = Depends(require_permissions(Permission.MEDICATION_CREATE)),
    db: AsyncSession = Depends(get_db),
) -> MedicationCatalogOut:
    return await create_medication_catalog_item(db, ctx, payload)


@router.get(
    "/schedules",
    response_model=PaginatedResponse[MedicationScheduleOut],
    summary="List patient medication reminder schedules",
)
async def get_schedules(
    patient_id: UUID | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    ctx: TenantContext = Depends(require_permissions(Permission.MEDICATION_READ)),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[MedicationScheduleOut]:
    return await list_medication_schedules(
        db,
        ctx,
        patient_id=patient_id,
        status_filter=status_filter,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/schedules",
    response_model=MedicationScheduleOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a medication reminder schedule",
)
async def post_schedule(
    payload: MedicationScheduleCreateRequest,
    ctx: TenantContext = Depends(require_permissions(Permission.MEDICATION_CREATE)),
    db: AsyncSession = Depends(get_db),
) -> MedicationScheduleOut:
    return await create_medication_schedule(db, ctx, payload)


@router.patch(
    "/schedules/{schedule_id}",
    response_model=MedicationScheduleOut,
    summary="Update or pause/cancel a medication schedule",
)
async def patch_schedule(
    schedule_id: UUID,
    payload: MedicationScheduleUpdateRequest,
    ctx: TenantContext = Depends(require_permissions(Permission.MEDICATION_UPDATE)),
    db: AsyncSession = Depends(get_db),
) -> MedicationScheduleOut:
    return await update_medication_schedule(db, ctx, schedule_id, payload)
