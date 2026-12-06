"""Authentication, tenant resolution, and RBAC dependencies."""

from collections.abc import Callable, Coroutine
from typing import Any
from uuid import UUID

import jwt
from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db, set_pg_tenant_context
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.logging import request_id_ctx, tenant_id_ctx
from app.core.permissions import Permission, Role, has_permission
from app.core.security import decode_access_token
from app.core.tenant_context import TenantContext
from app.modules.organizations.models import Organization, OrganizationMembership
from app.modules.users.models import User, UserSession

_bearer_scheme = HTTPBearer(auto_error=False)


class AuthenticatedActor:
    """Decoded user + token claims before tenant scoping."""

    def __init__(self, user: User, token_org_id: UUID | None, session_id: UUID | None) -> None:
        self.user = user
        self.token_org_id = token_org_id
        self.session_id = session_id


async def get_current_actor(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> AuthenticatedActor:
    """Authenticate Bearer JWT and ensure user and session remain active."""
    if credentials is None or not credentials.credentials:
        raise UnauthorizedError("Missing bearer authentication token")

    try:
        payload = decode_access_token(credentials.credentials)
        user_id = UUID(str(payload["sub"]))
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise UnauthorizedError("Invalid or expired access token") from exc

    session_id: UUID | None = None
    if sid_raw := payload.get("sid"):
        try:
            session_id = UUID(str(sid_raw))
        except ValueError as exc:
            raise UnauthorizedError("Invalid session claim") from exc

        session_result = await db.execute(
            select(UserSession).where(
                UserSession.id == session_id,
                UserSession.user_id == user_id,
            )
        )
        session = session_result.scalar_one_or_none()
        if session is None or session.revoked_at is not None:
            raise UnauthorizedError("Session has been revoked")

    user_result = await db.execute(select(User).where(User.id == user_id))
    user = user_result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise UnauthorizedError("User account is inactive or unavailable")

    token_org_id: UUID | None = None
    if org_raw := payload.get("org_id"):
        try:
            token_org_id = UUID(str(org_raw))
        except ValueError:
            token_org_id = None

    return AuthenticatedActor(user=user, token_org_id=token_org_id, session_id=session_id)


async def get_current_user(
    actor: AuthenticatedActor = Depends(get_current_actor),
) -> User:
    """Return authenticated User model."""
    return actor.user


async def get_tenant_context(
    actor: AuthenticatedActor = Depends(get_current_actor),
    x_organization_id: str | None = Header(default=None, alias="X-Organization-ID"),
    db: AsyncSession = Depends(get_db),
) -> TenantContext:
    """Resolve active tenant membership from DB — never trusting client organization IDs blindly."""
    requested_org_id: UUID | None = None
    if x_organization_id:
        try:
            requested_org_id = UUID(x_organization_id.strip())
        except ValueError as exc:
            raise ForbiddenError("Invalid X-Organization-ID header") from exc
    elif actor.token_org_id is not None:
        requested_org_id = actor.token_org_id

    stmt = (
        select(OrganizationMembership, Organization)
        .join(Organization, Organization.id == OrganizationMembership.organization_id)
        .where(
            OrganizationMembership.user_id == actor.user.id,
            OrganizationMembership.is_active.is_(True),
            Organization.is_active.is_(True),
            Organization.archived_at.is_(None),
        )
    )

    if requested_org_id is not None:
        stmt = stmt.where(OrganizationMembership.organization_id == requested_org_id)
    else:
        stmt = stmt.order_by(
            OrganizationMembership.is_default.desc(),
            OrganizationMembership.created_at.asc(),
        )

    result = await db.execute(stmt)
    row = result.first()
    if row is None:
        raise ForbiddenError("You do not have active access to this organization")

    membership, _org = row
    tenant_id_ctx.set(str(membership.organization_id))
    await set_pg_tenant_context(db, membership.organization_id)

    return TenantContext(
        user_id=actor.user.id,
        organization_id=membership.organization_id,
        membership_id=membership.id,
        role=Role(membership.role),
        is_superadmin=actor.user.is_superadmin,
        request_id=request_id_ctx.get(),
    )


def require_permissions(
    *permissions: Permission,
) -> Callable[..., Coroutine[Any, Any, TenantContext]]:
    """Dependency factory enforcing RBAC permissions on tenant endpoints."""

    async def _dependency(
        ctx: TenantContext = Depends(get_tenant_context),
        db: AsyncSession = Depends(get_db),
    ) -> TenantContext:
        for perm in permissions:
            if not has_permission(ctx.role, perm, is_superadmin=ctx.is_superadmin):
                raise ForbiddenError(f"Missing required permission: {perm.value}")
        healthcare_permissions = {
            Permission.PATIENT_READ,
            Permission.PATIENT_CREATE,
            Permission.PATIENT_UPDATE,
            Permission.PATIENT_ARCHIVE,
            Permission.APPOINTMENT_READ,
            Permission.APPOINTMENT_CREATE,
            Permission.APPOINTMENT_UPDATE,
            Permission.APPOINTMENT_CANCEL,
            Permission.MEDICATION_READ,
            Permission.MEDICATION_CREATE,
            Permission.MEDICATION_UPDATE,
        }
        if healthcare_permissions.intersection(permissions) and not ctx.is_superadmin:
            organization = (
                await db.execute(
                    select(Organization).where(Organization.id == ctx.organization_id)
                )
            ).scalar_one_or_none()
            enabled_modules = organization.workspace_profile.get("modules", []) if organization else []
            if "healthcare" not in enabled_modules:
                raise ForbiddenError("The healthcare module is not enabled for this workspace")
        return ctx

    return _dependency


async def require_superadmin(
    user: User = Depends(get_current_user),
) -> User:
    """Ensure the authenticated user is a Platform Super Admin."""
    if not user.is_superadmin:
        raise ForbiddenError("Platform super admin privileges required")
    return user
