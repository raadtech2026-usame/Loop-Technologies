"""Organization audit log API routes."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import require_permissions
from app.core.database import get_db
from app.core.pagination import PaginatedResponse
from app.core.permissions import Permission
from app.core.tenant_context import TenantContext
from app.modules.audit.models import AuditLog
from app.modules.reports.schemas import AuditLogOut

router = APIRouter(prefix="/audit-logs", tags=["Audit"])


@router.get(
    "", response_model=PaginatedResponse[AuditLogOut], summary="List organization audit logs"
)
async def get_audit_logs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    ctx: TenantContext = Depends(require_permissions(Permission.AUDIT_READ)),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[AuditLogOut]:
    base_stmt = select(AuditLog).where(AuditLog.organization_id == ctx.organization_id)
    total = (await db.execute(select(func.count()).select_from(base_stmt.subquery()))).scalar_one()

    rows = (
        (
            await db.execute(
                base_stmt.order_by(AuditLog.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        .scalars()
        .all()
    )

    return PaginatedResponse(
        items=[
            AuditLogOut(
                id=a.id,
                actor_user_id=a.actor_user_id,
                action=a.action,
                resource_type=a.resource_type,
                resource_id=a.resource_id,
                ip_address=a.ip_address,
                metadata_json=a.metadata_json,
                created_at=a.created_at,
            )
            for a in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
    )
