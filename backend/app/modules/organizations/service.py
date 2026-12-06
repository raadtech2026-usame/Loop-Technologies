"""Organization, staff membership, and invitation service."""

from datetime import UTC, datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationAppError,
)
from app.core.permissions import Role
from app.core.security import generate_secure_token, hash_password, hash_token
from app.core.tenant_context import TenantContext
from app.modules.audit.service import record_audit_event
from app.modules.organizations.models import (
    Organization,
    OrganizationInvitation,
    OrganizationMembership,
)
from app.modules.organizations.schemas import (
    AcceptInvitationRequest,
    InvitationCreateRequest,
    InvitationOut,
    OrganizationOut,
    OrganizationUpdateRequest,
    StaffMemberOut,
    StaffMembershipUpdateRequest,
)
from app.modules.users.models import User


def _to_org_out(org: Organization) -> OrganizationOut:
    return OrganizationOut(
        id=org.id,
        name=org.name,
        slug=org.slug,
        industry=org.industry,
        workspace_profile=org.workspace_profile,
        facility_type=org.facility_type,
        timezone=org.timezone,
        default_language=org.default_language,
        phone=org.phone,
        email=org.email,
        address=org.address,
        country=org.country,
        working_hours=org.working_hours,
        reminder_settings=org.reminder_settings,
        is_active=org.is_active,
        created_at=org.created_at,
    )


async def get_current_organization(db: AsyncSession, ctx: TenantContext) -> OrganizationOut:
    org = (
        await db.execute(select(Organization).where(Organization.id == ctx.organization_id))
    ).scalar_one_or_none()
    if org is None:
        raise NotFoundError("Organization not found")
    return _to_org_out(org)


async def update_current_organization(
    db: AsyncSession, ctx: TenantContext, payload: OrganizationUpdateRequest
) -> OrganizationOut:
    org = (
        await db.execute(select(Organization).where(Organization.id == ctx.organization_id))
    ).scalar_one_or_none()
    if org is None:
        raise NotFoundError("Organization not found")

    data = payload.model_dump(exclude_unset=True)
    if "industry" in data and isinstance(data["industry"], str):
        industry = data["industry"].strip().lower()
        if len(industry) < 2:
            raise ValidationAppError("Industry must contain at least two characters")
        data["industry"] = industry
        is_healthcare = any(
            sector in industry
            for sector in (
                "health",
                "medical",
                "medicine",
                "clinical",
                "hospital",
                "clinic",
                "dental",
                "pharmacy",
                "laboratory",
            )
        )
        profile = dict(org.workspace_profile or {})
        modules = list(profile.get("modules", []))
        labels = dict(profile.get("labels", {}))
        if is_healthcare:
            if "healthcare" not in modules:
                modules.append("healthcare")
            labels.update(
                {
                    "contact": "Patient",
                    "contacts": "Patients",
                    "work_item": "Appointment",
                    "work_items": "Appointments",
                }
            )
        else:
            modules = [module for module in modules if module != "healthcare"]
            labels.update(
                {
                    "contact": "Contact",
                    "contacts": "Contacts",
                    "work_item": "Work item",
                    "work_items": "Work items",
                }
            )
        data["workspace_profile"] = {**profile, "modules": modules, "labels": labels}
    if "timezone" in data and data["timezone"] is not None:
        try:
            ZoneInfo(data["timezone"])
        except ZoneInfoNotFoundError as exc:
            raise ValidationAppError(f"Invalid IANA timezone: {data['timezone']}") from exc

    for key, value in data.items():
        if key == "country" and isinstance(value, str):
            value = value.upper()
        setattr(org, key, value)

    await record_audit_event(
        db,
        action="organization.updated",
        resource_type="organization",
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user_id,
        resource_id=org.id,
        metadata={"updated_fields": sorted(data.keys())},
    )
    await db.commit()
    await db.refresh(org)
    return _to_org_out(org)


async def list_staff_members(db: AsyncSession, ctx: TenantContext) -> list[StaffMemberOut]:
    stmt = (
        select(OrganizationMembership, User)
        .join(User, User.id == OrganizationMembership.user_id)
        .where(OrganizationMembership.organization_id == ctx.organization_id)
        .order_by(OrganizationMembership.created_at.asc())
    )
    rows = (await db.execute(stmt)).all()
    return [
        StaffMemberOut(
            membership_id=m.id,
            user_id=u.id,
            email=u.email,
            full_name=u.full_name,
            phone=u.phone,
            role=m.role,
            title=m.title,
            is_active=m.is_active,
            created_at=m.created_at,
        )
        for m, u in rows
    ]


async def update_staff_membership(
    db: AsyncSession,
    ctx: TenantContext,
    membership_id: UUID,
    payload: StaffMembershipUpdateRequest,
) -> StaffMemberOut:
    row = (
        await db.execute(
            select(OrganizationMembership, User)
            .join(User, User.id == OrganizationMembership.user_id)
            .where(
                OrganizationMembership.id == membership_id,
                OrganizationMembership.organization_id == ctx.organization_id,
            )
        )
    ).first()
    if row is None:
        raise NotFoundError("Staff membership not found")

    membership, user = row
    if (
        membership.role == Role.ORG_OWNER.value
        and ctx.role != Role.ORG_OWNER
        and not ctx.is_superadmin
    ):
        raise ForbiddenError("Only an organization owner can modify another owner")

    data = payload.model_dump(exclude_unset=True)
    if data.get("is_active") is False and membership.user_id == ctx.user_id:
        raise ValidationAppError("You cannot deactivate your own active membership")

    for k, v in data.items():
        setattr(membership, k, v)

    await record_audit_event(
        db,
        action="staff.membership_updated",
        resource_type="organization_membership",
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user_id,
        resource_id=membership.id,
        metadata={"updated_fields": sorted(data.keys())},
    )
    await db.commit()
    await db.refresh(membership)

    return StaffMemberOut(
        membership_id=membership.id,
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        role=membership.role,
        title=membership.title,
        is_active=membership.is_active,
        created_at=membership.created_at,
    )


async def create_invitation(
    db: AsyncSession, ctx: TenantContext, payload: InvitationCreateRequest
) -> InvitationOut:
    settings = get_settings()
    email_norm = payload.email.strip().lower()

    existing_member = (
        await db.execute(
            select(OrganizationMembership)
            .join(User, User.id == OrganizationMembership.user_id)
            .where(
                OrganizationMembership.organization_id == ctx.organization_id,
                User.email == email_norm,
                OrganizationMembership.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if existing_member is not None:
        raise ConflictError("User is already an active member of this organization")

    raw_token = generate_secure_token(32)
    invitation = OrganizationInvitation(
        organization_id=ctx.organization_id,
        email=email_norm,
        role=payload.role,
        token_hash=hash_token(raw_token),
        invited_by_user_id=ctx.user_id,
        expires_at=datetime.now(UTC) + timedelta(hours=settings.invitation_token_expire_hours),
    )
    db.add(invitation)
    await record_audit_event(
        db,
        action="staff.invited",
        resource_type="organization_invitation",
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user_id,
        metadata={"role": payload.role},
    )
    await db.commit()
    await db.refresh(invitation)

    return InvitationOut(
        id=invitation.id,
        organization_id=invitation.organization_id,
        email=invitation.email,
        role=invitation.role,
        expires_at=invitation.expires_at,
        accepted_at=invitation.accepted_at,
        revoked_at=invitation.revoked_at,
        created_at=invitation.created_at,
        debug_token=raw_token if settings.environment in ("test", "development") else None,
    )


async def list_invitations(db: AsyncSession, ctx: TenantContext) -> list[InvitationOut]:
    rows = (
        (
            await db.execute(
                select(OrganizationInvitation)
                .where(OrganizationInvitation.organization_id == ctx.organization_id)
                .order_by(OrganizationInvitation.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return [
        InvitationOut(
            id=inv.id,
            organization_id=inv.organization_id,
            email=inv.email,
            role=inv.role,
            expires_at=inv.expires_at,
            accepted_at=inv.accepted_at,
            revoked_at=inv.revoked_at,
            created_at=inv.created_at,
        )
        for inv in rows
    ]


async def revoke_invitation(db: AsyncSession, ctx: TenantContext, invitation_id: UUID) -> None:
    inv = (
        await db.execute(
            select(OrganizationInvitation).where(
                OrganizationInvitation.id == invitation_id,
                OrganizationInvitation.organization_id == ctx.organization_id,
            )
        )
    ).scalar_one_or_none()
    if inv is None:
        raise NotFoundError("Invitation not found")
    if inv.accepted_at is not None:
        raise ConflictError("Accepted invitation cannot be revoked")
    inv.revoked_at = datetime.now(UTC)
    await db.commit()


async def accept_invitation(db: AsyncSession, payload: AcceptInvitationRequest) -> StaffMemberOut:
    now = datetime.now(UTC)
    inv = (
        await db.execute(
            select(OrganizationInvitation).where(
                OrganizationInvitation.token_hash == hash_token(payload.token)
            )
        )
    ).scalar_one_or_none()
    if (
        inv is None
        or inv.accepted_at is not None
        or inv.revoked_at is not None
        or inv.expires_at <= now
    ):
        raise ValidationAppError("Invalid, revoked, or expired invitation token")

    user = (await db.execute(select(User).where(User.email == inv.email))).scalar_one_or_none()
    if user is None:
        if not payload.full_name or not payload.password:
            raise ValidationAppError("full_name and password are required for new user accounts")
        user = User(
            email=inv.email,
            full_name=payload.full_name.strip(),
            phone=payload.phone.strip() if payload.phone else None,
            password_hash=hash_password(payload.password),
            is_active=True,
            is_email_verified=True,
        )
        db.add(user)
        await db.flush()

    existing_membership = (
        await db.execute(
            select(OrganizationMembership).where(
                OrganizationMembership.organization_id == inv.organization_id,
                OrganizationMembership.user_id == user.id,
            )
        )
    ).scalar_one_or_none()
    if existing_membership is not None:
        existing_membership.is_active = True
        existing_membership.role = inv.role
        membership = existing_membership
    else:
        membership = OrganizationMembership(
            organization_id=inv.organization_id,
            user_id=user.id,
            role=inv.role,
            is_active=True,
            is_default=False,
        )
        db.add(membership)

    inv.accepted_at = now
    await record_audit_event(
        db,
        action="staff.invitation_accepted",
        resource_type="organization_membership",
        organization_id=inv.organization_id,
        actor_user_id=user.id,
        metadata={"role": inv.role},
    )
    await db.commit()
    await db.refresh(membership)

    return StaffMemberOut(
        membership_id=membership.id,
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        role=membership.role,
        title=membership.title,
        is_active=membership.is_active,
        created_at=membership.created_at,
    )
