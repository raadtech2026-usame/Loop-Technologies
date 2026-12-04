"""Dashboard metrics and operational reports API routes."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import require_permissions
from app.core.database import get_db
from app.core.permissions import Permission
from app.core.tenant_context import TenantContext
from app.modules.reports.schemas import DashboardMetricsOut, ReportsOverviewOut
from app.modules.reports.service import get_dashboard_metrics, get_reports_overview

router = APIRouter(prefix="/reports", tags=["Reports & Dashboard"])


@router.get(
    "/dashboard",
    response_model=DashboardMetricsOut,
    summary="Real-time organization dashboard metrics",
)
async def read_dashboard_metrics(
    ctx: TenantContext = Depends(require_permissions(Permission.ORG_READ)),
    db: AsyncSession = Depends(get_db),
) -> DashboardMetricsOut:
    return await get_dashboard_metrics(db, ctx)


@router.get(
    "/overview",
    response_model=ReportsOverviewOut,
    summary="Detailed organization appointment and notification breakdown report",
)
async def read_reports_overview(
    ctx: TenantContext = Depends(require_permissions(Permission.REPORT_READ)),
    db: AsyncSession = Depends(get_db),
) -> ReportsOverviewOut:
    return await get_reports_overview(db, ctx)
