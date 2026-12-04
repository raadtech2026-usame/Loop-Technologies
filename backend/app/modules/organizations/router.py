"""Organization and staff management API routes."""

from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import require_permissions
from app.core.database import get_db
from app.core.permissions import Permission
from app.core.tenant_context import TenantContext
from app.modules.auth.schemas import MessageResponse
from app.modules.organizations.schemas import (
    AcceptInvitationRequest,
    InvitationCreateRequest,
    InvitationOut,
    OrganizationOut,
    OrganizationUpdateRequest,
    StaffMemberOut,
    StaffMembershipUpdateRequest,
)
from app.modules.organizations.service import (
    accept_invitation,
    create_invitation,
    get_current_organization,
    list_invitations,
    list_staff_members,
    revoke_invitation,
    update_current_organization,
    update_staff_membership,
)

router = APIRouter(prefix="/organizations", tags=["Organizations & Staff"])


@router.get("/current", response_model=OrganizationOut, summary="Get active organization profile")
async def read_current_organization(
    ctx: TenantContext = Depends(require_permissions(Permission.ORG_READ)),
    db: AsyncSession = Depends(get_db),
) -> OrganizationOut:
    return await get_current_organization(db, ctx)


@router.patch(
    "/current",
    response_model=OrganizationOut,
    summary="Update active organization profile and settings",
)
async def patch_current_organization(
    payload: OrganizationUpdateRequest,
    ctx: TenantContext = Depends(require_permissions(Permission.ORG_UPDATE)),
    db: AsyncSession = Depends(get_db),
) -> OrganizationOut:
    return await update_current_organization(db, ctx, payload)


@router.get("/staff", response_model=list[StaffMemberOut], summary="List organization staff")
async def get_staff(
    ctx: TenantContext = Depends(require_permissions(Permission.STAFF_READ)),
    db: AsyncSession = Depends(get_db),
) -> list[StaffMemberOut]:
    return await list_staff_members(db, ctx)


@router.patch(
    "/staff/{membership_id}",
    response_model=StaffMemberOut,
    summary="Update staff role, title, or active status",
)
async def patch_staff_member(
    membership_id: UUID,
    payload: StaffMembershipUpdateRequest,
    ctx: TenantContext = Depends(require_permissions(Permission.STAFF_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> StaffMemberOut:
    return await update_staff_membership(db, ctx, membership_id, payload)


@router.get(
    "/invitations",
    response_model=list[InvitationOut],
    summary="List organization staff invitations",
)
async def get_invitations(
    ctx: TenantContext = Depends(require_permissions(Permission.STAFF_INVITE)),
    db: AsyncSession = Depends(get_db),
) -> list[InvitationOut]:
    return await list_invitations(db, ctx)


@router.post(
    "/invitations",
    response_model=InvitationOut,
    status_code=status.HTTP_201_CREATED,
    summary="Invite a staff member to the organization",
)
async def invite_staff(
    payload: InvitationCreateRequest,
    ctx: TenantContext = Depends(require_permissions(Permission.STAFF_INVITE)),
    db: AsyncSession = Depends(get_db),
) -> InvitationOut:
    return await create_invitation(db, ctx, payload)


@router.post(
    "/invitations/accept",
    response_model=StaffMemberOut,
    summary="Accept a staff invitation",
)
async def accept_staff_invitation(
    payload: AcceptInvitationRequest,
    db: AsyncSession = Depends(get_db),
) -> StaffMemberOut:
    return await accept_invitation(db, payload)


@router.delete(
    "/invitations/{invitation_id}",
    response_model=MessageResponse,
    summary="Revoke a pending staff invitation",
)
async def delete_invitation(
    invitation_id: UUID,
    ctx: TenantContext = Depends(require_permissions(Permission.STAFF_INVITE)),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    await revoke_invitation(db, ctx, invitation_id)
    return MessageResponse(message="Invitation revoked")
