"""SaaS subscription API routes."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import require_permissions
from app.core.database import get_db
from app.core.permissions import Permission
from app.core.tenant_context import TenantContext
from app.modules.subscriptions.schemas import (
    ChangePlanRequest,
    OrganizationSubscriptionOut,
    SubscriptionPlanOut,
)
from app.modules.subscriptions.service import (
    change_subscription_plan,
    get_current_subscription,
    list_plans,
)

router = APIRouter(prefix="/subscriptions", tags=["Subscriptions & Billing"])


@router.get(
    "/plans", response_model=list[SubscriptionPlanOut], summary="List public SaaS pricing plans"
)
async def get_plans(db: AsyncSession = Depends(get_db)) -> list[SubscriptionPlanOut]:
    return await list_plans(db)


@router.get(
    "/current",
    response_model=OrganizationSubscriptionOut,
    summary="Get active organization subscription and usage limits",
)
async def read_current_subscription(
    ctx: TenantContext = Depends(require_permissions(Permission.SUBSCRIPTION_READ)),
    db: AsyncSession = Depends(get_db),
) -> OrganizationSubscriptionOut:
    return await get_current_subscription(db, ctx)


@router.post(
    "/change-plan",
    response_model=OrganizationSubscriptionOut,
    summary="Request subscription plan or billing period change",
)
async def post_change_plan(
    payload: ChangePlanRequest,
    ctx: TenantContext = Depends(require_permissions(Permission.SUBSCRIPTION_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> OrganizationSubscriptionOut:
    return await change_subscription_plan(db, ctx, payload)
