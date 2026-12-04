"""Appointment management and calendar API routes."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import require_permissions
from app.core.database import get_db
from app.core.pagination import PaginatedResponse
from app.core.permissions import Permission
from app.core.tenant_context import TenantContext
from app.modules.appointments.schemas import (
    AppointmentCancelRequest,
    AppointmentCreateRequest,
    AppointmentOut,
    AppointmentRescheduleRequest,
    AppointmentUpdateRequest,
)
from app.modules.appointments.service import (
    cancel_appointment,
    create_appointment,
    get_appointment,
    list_appointments,
    reschedule_appointment,
    update_appointment,
)

router = APIRouter(prefix="/appointments", tags=["Appointments"])


@router.get(
    "",
    response_model=PaginatedResponse[AppointmentOut],
    summary="List and filter organization appointments",
)
async def get_appointments(
    patient_id: UUID | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    assigned_staff_user_id: UUID | None = Query(default=None),
    start_at: datetime | None = Query(default=None),
    end_at: datetime | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    ctx: TenantContext = Depends(require_permissions(Permission.APPOINTMENT_READ)),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[AppointmentOut]:
    return await list_appointments(
        db,
        ctx,
        patient_id=patient_id,
        status_filter=status_filter,
        assigned_staff_user_id=assigned_staff_user_id,
        start_at=start_at,
        end_at=end_at,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/calendar",
    response_model=list[AppointmentOut],
    summary="Fetch appointments for calendar range",
)
async def get_calendar_appointments(
    start_at: datetime = Query(...),
    end_at: datetime = Query(...),
    assigned_staff_user_id: UUID | None = Query(default=None),
    ctx: TenantContext = Depends(require_permissions(Permission.APPOINTMENT_READ)),
    db: AsyncSession = Depends(get_db),
) -> list[AppointmentOut]:
    res = await list_appointments(
        db,
        ctx,
        assigned_staff_user_id=assigned_staff_user_id,
        start_at=start_at,
        end_at=end_at,
        page=1,
        page_size=200,
    )
    return res.items


@router.post(
    "",
    response_model=AppointmentOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a staff-managed appointment",
)
async def post_appointment(
    payload: AppointmentCreateRequest,
    ctx: TenantContext = Depends(require_permissions(Permission.APPOINTMENT_CREATE)),
    db: AsyncSession = Depends(get_db),
) -> AppointmentOut:
    return await create_appointment(db, ctx, payload)


@router.get("/{appointment_id}", response_model=AppointmentOut, summary="Get appointment details")
async def get_appointment_detail(
    appointment_id: UUID,
    ctx: TenantContext = Depends(require_permissions(Permission.APPOINTMENT_READ)),
    db: AsyncSession = Depends(get_db),
) -> AppointmentOut:
    return await get_appointment(db, ctx, appointment_id)


@router.patch("/{appointment_id}", response_model=AppointmentOut, summary="Update appointment")
async def patch_appointment(
    appointment_id: UUID,
    payload: AppointmentUpdateRequest,
    ctx: TenantContext = Depends(require_permissions(Permission.APPOINTMENT_UPDATE)),
    db: AsyncSession = Depends(get_db),
) -> AppointmentOut:
    return await update_appointment(db, ctx, appointment_id, payload)


@router.post(
    "/{appointment_id}/cancel",
    response_model=AppointmentOut,
    summary="Cancel appointment and pending reminders",
)
async def post_cancel_appointment(
    appointment_id: UUID,
    payload: AppointmentCancelRequest,
    ctx: TenantContext = Depends(require_permissions(Permission.APPOINTMENT_CANCEL)),
    db: AsyncSession = Depends(get_db),
) -> AppointmentOut:
    return await cancel_appointment(db, ctx, appointment_id, payload)


@router.post(
    "/{appointment_id}/reschedule",
    response_model=AppointmentOut,
    summary="Reschedule appointment and regenerate reminders",
)
async def post_reschedule_appointment(
    appointment_id: UUID,
    payload: AppointmentRescheduleRequest,
    ctx: TenantContext = Depends(require_permissions(Permission.APPOINTMENT_UPDATE)),
    db: AsyncSession = Depends(get_db),
) -> AppointmentOut:
    return await reschedule_appointment(db, ctx, appointment_id, payload)
