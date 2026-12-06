"""Tenant-scoped operations for generic records and work items."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError, ValidationAppError
from app.core.tenant_context import TenantContext
from app.modules.organizations.models import OrganizationMembership
from app.modules.workspace.models import WorkspaceRecord, WorkspaceWorkItem
from app.modules.workspace.schemas import RecordCreate, RecordUpdate, WorkItemCreate, WorkItemUpdate


async def _validate_work_item_links(
    db: AsyncSession,
    ctx: TenantContext,
    record_id: UUID | None,
    assigned_user_id: UUID | None,
) -> None:
    if record_id is not None:
        linked_record = (
            await db.execute(
                select(WorkspaceRecord.id).where(
                    WorkspaceRecord.id == record_id,
                    WorkspaceRecord.organization_id == ctx.organization_id,
                    WorkspaceRecord.archived_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        if linked_record is None:
            raise NotFoundError("Related record not found")
    if assigned_user_id is not None:
        membership = (
            await db.execute(
                select(OrganizationMembership.id).where(
                    OrganizationMembership.organization_id == ctx.organization_id,
                    OrganizationMembership.user_id == assigned_user_id,
                    OrganizationMembership.is_active.is_(True),
                )
            )
        ).scalar_one_or_none()
        if membership is None:
            raise NotFoundError("Assigned team member not found")


async def list_records(db: AsyncSession, ctx: TenantContext, record_type: str | None):
    query = select(WorkspaceRecord).where(
        WorkspaceRecord.organization_id == ctx.organization_id,
        WorkspaceRecord.archived_at.is_(None),
    )
    if record_type:
        query = query.where(WorkspaceRecord.record_type == record_type)
    result = await db.execute(query.order_by(WorkspaceRecord.display_name).limit(500))
    return list(result.scalars().all())


async def create_record(db: AsyncSession, ctx: TenantContext, payload: RecordCreate):
    record = WorkspaceRecord(
        organization_id=ctx.organization_id,
        created_by_user_id=ctx.user_id,
        **payload.model_dump(),
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return record


async def update_record(db: AsyncSession, ctx: TenantContext, record_id: UUID, payload: RecordUpdate):
    record = (
        await db.execute(
            select(WorkspaceRecord).where(
                WorkspaceRecord.id == record_id,
                WorkspaceRecord.organization_id == ctx.organization_id,
                WorkspaceRecord.archived_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if record is None:
        raise NotFoundError("Record not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(record, key, value)
    await db.commit()
    await db.refresh(record)
    return record


async def archive_record(db: AsyncSession, ctx: TenantContext, record_id: UUID) -> None:
    record = (
        await db.execute(
            select(WorkspaceRecord).where(
                WorkspaceRecord.id == record_id,
                WorkspaceRecord.organization_id == ctx.organization_id,
                WorkspaceRecord.archived_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if record is None:
        raise NotFoundError("Record not found")
    record.archived_at = datetime.now(UTC)
    await db.commit()


async def list_work_items(db: AsyncSession, ctx: TenantContext, status: str | None):
    query = select(WorkspaceWorkItem).where(
        WorkspaceWorkItem.organization_id == ctx.organization_id,
        WorkspaceWorkItem.archived_at.is_(None),
    )
    if status:
        query = query.where(WorkspaceWorkItem.status == status)
    result = await db.execute(query.order_by(WorkspaceWorkItem.starts_at, WorkspaceWorkItem.created_at.desc()).limit(500))
    return list(result.scalars().all())


async def create_work_item(db: AsyncSession, ctx: TenantContext, payload: WorkItemCreate):
    await _validate_work_item_links(db, ctx, payload.record_id, payload.assigned_user_id)
    if payload.starts_at and payload.ends_at and payload.ends_at < payload.starts_at:
        raise ValidationAppError("Work item end time must be after its start time")
    item = WorkspaceWorkItem(
        organization_id=ctx.organization_id,
        created_by_user_id=ctx.user_id,
        **payload.model_dump(),
    )
    db.add(item)
    await db.commit()
    await db.refresh(item)
    return item


async def update_work_item(
    db: AsyncSession, ctx: TenantContext, item_id: UUID, payload: WorkItemUpdate
):
    item = (
        await db.execute(
            select(WorkspaceWorkItem).where(
                WorkspaceWorkItem.id == item_id,
                WorkspaceWorkItem.organization_id == ctx.organization_id,
                WorkspaceWorkItem.archived_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if item is None:
        raise NotFoundError("Work item not found")
    updates = payload.model_dump(exclude_unset=True)
    await _validate_work_item_links(
        db,
        ctx,
        updates.get("record_id", item.record_id),
        updates.get("assigned_user_id", item.assigned_user_id),
    )
    start = updates.get("starts_at", item.starts_at)
    end = updates.get("ends_at", item.ends_at)
    if start and end and end < start:
        raise ValidationAppError("Work item end time must be after its start time")
    for key, value in updates.items():
        setattr(item, key, value)
    await db.commit()
    await db.refresh(item)
    return item


async def archive_work_item(db: AsyncSession, ctx: TenantContext, item_id: UUID) -> None:
    item = (
        await db.execute(
            select(WorkspaceWorkItem).where(
                WorkspaceWorkItem.id == item_id,
                WorkspaceWorkItem.organization_id == ctx.organization_id,
                WorkspaceWorkItem.archived_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if item is None:
        raise NotFoundError("Work item not found")
    item.archived_at = datetime.now(UTC)
    await db.commit()
