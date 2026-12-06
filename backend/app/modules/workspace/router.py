"""Industry-neutral records and work items API."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import require_permissions
from app.core.database import get_db
from app.core.permissions import Permission
from app.core.tenant_context import TenantContext
from app.modules.workspace.schemas import (
    RecordCreate,
    RecordOut,
    RecordUpdate,
    WorkItemCreate,
    WorkItemOut,
    WorkItemUpdate,
)
from app.modules.workspace.service import (
    archive_record,
    archive_work_item,
    create_record,
    create_work_item,
    list_records,
    list_work_items,
    update_record,
    update_work_item,
)

router = APIRouter(prefix="/workspace", tags=["Workspace"])


@router.get("/records", response_model=list[RecordOut])
async def get_records(
    record_type: str | None = Query(default=None, max_length=50),
    ctx: TenantContext = Depends(require_permissions(Permission.WORKSPACE_READ)),
    db: AsyncSession = Depends(get_db),
):
    return await list_records(db, ctx, record_type)


@router.post("/records", response_model=RecordOut, status_code=status.HTTP_201_CREATED)
async def post_record(
    payload: RecordCreate,
    ctx: TenantContext = Depends(require_permissions(Permission.WORKSPACE_CREATE)),
    db: AsyncSession = Depends(get_db),
):
    return await create_record(db, ctx, payload)


@router.patch("/records/{record_id}", response_model=RecordOut)
async def patch_record(
    record_id: UUID,
    payload: RecordUpdate,
    ctx: TenantContext = Depends(require_permissions(Permission.WORKSPACE_UPDATE)),
    db: AsyncSession = Depends(get_db),
):
    return await update_record(db, ctx, record_id, payload)


@router.post("/records/{record_id}/archive", status_code=status.HTTP_204_NO_CONTENT)
async def post_archive_record(
    record_id: UUID,
    ctx: TenantContext = Depends(require_permissions(Permission.WORKSPACE_UPDATE)),
    db: AsyncSession = Depends(get_db),
):
    await archive_record(db, ctx, record_id)


@router.get("/work-items", response_model=list[WorkItemOut])
async def get_work_items(
    status_filter: str | None = Query(default=None, alias="status"),
    ctx: TenantContext = Depends(require_permissions(Permission.WORKSPACE_READ)),
    db: AsyncSession = Depends(get_db),
):
    return await list_work_items(db, ctx, status_filter)


@router.post("/work-items", response_model=WorkItemOut, status_code=status.HTTP_201_CREATED)
async def post_work_item(
    payload: WorkItemCreate,
    ctx: TenantContext = Depends(require_permissions(Permission.WORKSPACE_CREATE)),
    db: AsyncSession = Depends(get_db),
):
    return await create_work_item(db, ctx, payload)


@router.patch("/work-items/{item_id}", response_model=WorkItemOut)
async def patch_work_item(
    item_id: UUID,
    payload: WorkItemUpdate,
    ctx: TenantContext = Depends(require_permissions(Permission.WORKSPACE_UPDATE)),
    db: AsyncSession = Depends(get_db),
):
    return await update_work_item(db, ctx, item_id, payload)


@router.post("/work-items/{item_id}/archive", status_code=status.HTTP_204_NO_CONTENT)
async def post_archive_work_item(
    item_id: UUID,
    ctx: TenantContext = Depends(require_permissions(Permission.WORKSPACE_UPDATE)),
    db: AsyncSession = Depends(get_db),
):
    await archive_work_item(db, ctx, item_id)
