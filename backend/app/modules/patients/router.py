"""Patient management API routes."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import require_permissions
from app.core.database import get_db
from app.core.pagination import PaginatedResponse
from app.core.permissions import Permission
from app.core.tenant_context import TenantContext
from app.modules.patients.schemas import (
    PatientConsentCreateRequest,
    PatientConsentOut,
    PatientCreateRequest,
    PatientHistoryOut,
    PatientOut,
    PatientUpdateRequest,
)
from app.modules.patients.service import (
    archive_patient,
    create_patient,
    get_patient,
    get_patient_history,
    list_patients,
    record_patient_consent,
    restore_patient,
    update_patient,
)

router = APIRouter(prefix="/patients", tags=["Patients"])


@router.get("", response_model=PaginatedResponse[PatientOut], summary="Search and list patients")
async def get_patients(
    search: str | None = Query(default=None),
    preferred_language: str | None = Query(default=None, pattern="^(en|so|ar)$"),
    consent_status: str | None = Query(default=None, pattern="^(opted_in|opted_out|pending)$"),
    include_archived: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    ctx: TenantContext = Depends(require_permissions(Permission.PATIENT_READ)),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[PatientOut]:
    return await list_patients(
        db,
        ctx,
        search=search,
        preferred_language=preferred_language,
        consent_status=consent_status,
        include_archived=include_archived,
        page=page,
        page_size=page_size,
    )


@router.post(
    "",
    response_model=PatientOut,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new patient",
)
async def post_patient(
    payload: PatientCreateRequest,
    ctx: TenantContext = Depends(require_permissions(Permission.PATIENT_CREATE)),
    db: AsyncSession = Depends(get_db),
) -> PatientOut:
    return await create_patient(db, ctx, payload)


@router.get("/{patient_id}", response_model=PatientOut, summary="Get patient profile")
async def get_patient_detail(
    patient_id: UUID,
    ctx: TenantContext = Depends(require_permissions(Permission.PATIENT_READ)),
    db: AsyncSession = Depends(get_db),
) -> PatientOut:
    return await get_patient(db, ctx, patient_id)


@router.patch("/{patient_id}", response_model=PatientOut, summary="Update patient profile")
async def patch_patient(
    patient_id: UUID,
    payload: PatientUpdateRequest,
    ctx: TenantContext = Depends(require_permissions(Permission.PATIENT_UPDATE)),
    db: AsyncSession = Depends(get_db),
) -> PatientOut:
    return await update_patient(db, ctx, patient_id, payload)


@router.post("/{patient_id}/archive", response_model=PatientOut, summary="Archive patient")
async def post_archive_patient(
    patient_id: UUID,
    ctx: TenantContext = Depends(require_permissions(Permission.PATIENT_ARCHIVE)),
    db: AsyncSession = Depends(get_db),
) -> PatientOut:
    return await archive_patient(db, ctx, patient_id)


@router.post("/{patient_id}/restore", response_model=PatientOut, summary="Restore archived patient")
async def post_restore_patient(
    patient_id: UUID,
    ctx: TenantContext = Depends(require_permissions(Permission.PATIENT_ARCHIVE)),
    db: AsyncSession = Depends(get_db),
) -> PatientOut:
    return await restore_patient(db, ctx, patient_id)


@router.post(
    "/{patient_id}/consents",
    response_model=PatientConsentOut,
    status_code=status.HTTP_201_CREATED,
    summary="Record patient notification consent",
)
async def post_patient_consent(
    patient_id: UUID,
    payload: PatientConsentCreateRequest,
    ctx: TenantContext = Depends(require_permissions(Permission.PATIENT_UPDATE)),
    db: AsyncSession = Depends(get_db),
) -> PatientConsentOut:
    return await record_patient_consent(db, ctx, patient_id, payload)


@router.get(
    "/{patient_id}/history",
    response_model=PatientHistoryOut,
    summary="Get complete patient follow-up, appointment, medication, and communication history",
)
async def get_patient_full_history(
    patient_id: UUID,
    ctx: TenantContext = Depends(require_permissions(Permission.PATIENT_READ)),
    db: AsyncSession = Depends(get_db),
) -> PatientHistoryOut:
    return await get_patient_history(db, ctx, patient_id)
