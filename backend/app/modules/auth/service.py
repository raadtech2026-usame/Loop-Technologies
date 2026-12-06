"""Authentication, session management, password reset, and email verification service."""

import re
from datetime import UTC, datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import ConflictError, NotFoundError, UnauthorizedError, ValidationAppError
from app.core.permissions import ROLE_PERMISSIONS, Permission, Role
from app.core.security import (
    create_access_token,
    generate_secure_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.modules.audit.service import record_audit_event
from app.modules.auth.schemas import (
    AuthTokenResponse,
    LoginRequest,
    MembershipSummary,
    MeResponse,
    RefreshTokenRequest,
    RegisterOrganizationRequest,
    SessionOut,
    UserSummary,
)
from app.modules.organizations.models import Organization, OrganizationMembership
from app.modules.subscriptions.models import OrganizationSubscription, SubscriptionPlan
from app.modules.users.models import (
    EmailVerificationToken,
    PasswordResetToken,
    User,
    UserSession,
)


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug[:90] or "clinic"


def _validate_timezone(tz_name: str) -> str:
    try:
        ZoneInfo(tz_name)
    except ZoneInfoNotFoundError as exc:
        raise ValidationAppError(f"Unsupported IANA timezone: {tz_name}") from exc
    return tz_name


async def _load_memberships(db: AsyncSession, user_id: UUID) -> list[MembershipSummary]:
    stmt = (
        select(OrganizationMembership, Organization)
        .join(Organization, Organization.id == OrganizationMembership.organization_id)
        .where(
            OrganizationMembership.user_id == user_id,
            OrganizationMembership.is_active.is_(True),
            Organization.is_active.is_(True),
            Organization.archived_at.is_(None),
        )
        .order_by(OrganizationMembership.is_default.desc(), OrganizationMembership.created_at.asc())
    )
    rows = (await db.execute(stmt)).all()
    return [
        MembershipSummary(
            membership_id=m.id,
            organization_id=o.id,
            organization_name=o.name,
            organization_slug=o.slug,
            role=m.role,
            is_default=m.is_default,
        )
        for m, o in rows
    ]


async def _issue_session_tokens(
    db: AsyncSession,
    *,
    user: User,
    organization_id: UUID | None,
    role: str | None,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> tuple[str, str]:
    settings = get_settings()
    raw_refresh = generate_secure_token(48)
    now = datetime.now(UTC)
    session = UserSession(
        user_id=user.id,
        organization_id=organization_id,
        refresh_token_hash=hash_token(raw_refresh),
        user_agent=user_agent[:512] if user_agent else None,
        ip_address=ip_address[:64] if ip_address else None,
        expires_at=now + timedelta(days=settings.refresh_token_expire_days),
        last_used_at=now,
    )
    db.add(session)
    await db.flush()

    access_token = create_access_token(
        subject=user.id,
        organization_id=organization_id,
        role=role,
        is_superadmin=user.is_superadmin,
        session_id=session.id,
    )
    return access_token, raw_refresh


async def register_organization_and_owner(
    db: AsyncSession,
    payload: RegisterOrganizationRequest,
    *,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> AuthTokenResponse:
    """Register a new healthcare organization and its initial owner user."""
    settings = get_settings()
    email_norm = payload.email.strip().lower()
    _validate_timezone(payload.timezone)

    existing_user = (
        await db.execute(select(User).where(User.email == email_norm))
    ).scalar_one_or_none()
    if existing_user is not None:
        raise ConflictError("An account with this email already exists", code="email_exists")

    base_slug = _slugify(payload.organization_name)
    slug = base_slug
    suffix = 1
    while (
        await db.execute(select(Organization.id).where(Organization.slug == slug))
    ).scalar_one_or_none() is not None:
        suffix += 1
        slug = f"{base_slug}-{suffix}"

    user = User(
        email=email_norm,
        full_name=payload.full_name.strip(),
        phone=payload.phone.strip() if payload.phone else None,
        password_hash=hash_password(payload.password),
        is_active=True,
        is_email_verified=False,
        is_superadmin=False,
        last_login_at=datetime.now(UTC),
    )
    industry = (
        payload.industry.strip().lower()
        if payload.industry
        else "healthcare"
        if payload.facility_type
        else "general"
    )
    is_healthcare = any(
        sector in industry
        for sector in ("health", "medical", "medicine", "clinical", "hospital", "clinic", "dental", "pharmacy", "laboratory")
    )
    workspace_modules = ["contacts", "work_items", "messaging", "reports"]
    workspace_labels = {
        "contact": "Contact",
        "contacts": "Contacts",
        "work_item": "Work item",
        "work_items": "Work items",
    }
    if is_healthcare:
        workspace_modules.append("healthcare")
        workspace_labels.update(
            {
                "contact": "Patient",
                "contacts": "Patients",
                "work_item": "Appointment",
                "work_items": "Appointments",
            }
        )

    org = Organization(
        name=payload.organization_name.strip(),
        slug=slug,
        industry=industry,
        workspace_profile={
            "modules": workspace_modules,
            "labels": workspace_labels,
        },
        facility_type=payload.facility_type or "other",
        timezone=payload.timezone,
        default_language=payload.default_language,
        country=payload.country.upper(),
        email=email_norm,
        phone=payload.phone.strip() if payload.phone else None,
    )
    db.add_all([user, org])
    await db.flush()

    membership = OrganizationMembership(
        organization_id=org.id,
        user_id=user.id,
        role=Role.ORG_OWNER.value,
        title="Owner",
        is_active=True,
        is_default=True,
    )
    db.add(membership)

    # Assign starter trial subscription if starter plan exists
    starter_plan = (
        (
            await db.execute(
                select(SubscriptionPlan)
                .where(SubscriptionPlan.is_active.is_(True))
                .order_by(SubscriptionPlan.monthly_price_cents.asc())
            )
        )
        .scalars()
        .first()
    )
    if starter_plan is not None:
        now = datetime.now(UTC)
        db.add(
            OrganizationSubscription(
                organization_id=org.id,
                plan_id=starter_plan.id,
                status="trialing",
                billing_period="monthly",
                payment_status="pending",
                trial_ends_at=now + timedelta(days=14),
                current_period_start=now,
                current_period_end=now + timedelta(days=14),
            )
        )

    raw_verify_token = generate_secure_token(32)
    db.add(
        EmailVerificationToken(
            user_id=user.id,
            token_hash=hash_token(raw_verify_token),
            expires_at=datetime.now(UTC)
            + timedelta(hours=settings.email_verification_token_expire_hours),
        )
    )

    access_token, refresh_token = await _issue_session_tokens(
        db,
        user=user,
        organization_id=org.id,
        role=Role.ORG_OWNER.value,
        user_agent=user_agent,
        ip_address=ip_address,
    )
    await record_audit_event(
        db,
        action="organization.registered",
        resource_type="organization",
        organization_id=org.id,
        actor_user_id=user.id,
        resource_id=org.id,
        ip_address=ip_address,
        metadata={"industry": org.industry},
    )
    await db.commit()

    memberships = await _load_memberships(db, user.id)
    return AuthTokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.access_token_expire_minutes * 60,
        user=UserSummary(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            phone=user.phone,
            is_email_verified=user.is_email_verified,
            is_superadmin=user.is_superadmin,
        ),
        active_organization_id=org.id,
        memberships=memberships,
        verification_token_debug=raw_verify_token
        if settings.environment in ("test", "development")
        else None,
    )


async def login_user(
    db: AsyncSession,
    payload: LoginRequest,
    *,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> AuthTokenResponse:
    """Authenticate user credentials and create a refresh-backed session."""
    settings = get_settings()
    email_norm = payload.email.strip().lower()
    user = (await db.execute(select(User).where(User.email == email_norm))).scalar_one_or_none()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise UnauthorizedError("Invalid email or password", code="invalid_credentials")
    if not user.is_active:
        raise UnauthorizedError("Account is disabled", code="account_disabled")

    memberships = await _load_memberships(db, user.id)
    selected_membership: MembershipSummary | None = None
    if payload.organization_id is not None:
        selected_membership = next(
            (m for m in memberships if m.organization_id == payload.organization_id),
            None,
        )
        if selected_membership is None and not user.is_superadmin:
            raise UnauthorizedError("You do not belong to the requested organization")
    elif memberships:
        selected_membership = memberships[0]

    active_org_id = selected_membership.organization_id if selected_membership else None
    active_role = (
        selected_membership.role
        if selected_membership
        else (Role.PLATFORM_SUPER_ADMIN.value if user.is_superadmin else None)
    )

    user.last_login_at = datetime.now(UTC)
    access_token, refresh_token = await _issue_session_tokens(
        db,
        user=user,
        organization_id=active_org_id,
        role=active_role,
        user_agent=user_agent,
        ip_address=ip_address,
    )
    await record_audit_event(
        db,
        action="auth.login",
        resource_type="user",
        organization_id=active_org_id,
        actor_user_id=user.id,
        resource_id=user.id,
        ip_address=ip_address,
    )
    await db.commit()

    return AuthTokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.access_token_expire_minutes * 60,
        user=UserSummary(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            phone=user.phone,
            is_email_verified=user.is_email_verified,
            is_superadmin=user.is_superadmin,
        ),
        active_organization_id=active_org_id,
        memberships=memberships,
    )


async def refresh_user_session(
    db: AsyncSession,
    payload: RefreshTokenRequest,
    *,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> AuthTokenResponse:
    """Rotate refresh token and issue a fresh JWT access token."""
    settings = get_settings()
    token_hash = hash_token(payload.refresh_token)
    session = (
        await db.execute(select(UserSession).where(UserSession.refresh_token_hash == token_hash))
    ).scalar_one_or_none()
    now = datetime.now(UTC)
    if session is None or session.revoked_at is not None or session.expires_at <= now:
        raise UnauthorizedError("Invalid or expired refresh token")

    user = (await db.execute(select(User).where(User.id == session.user_id))).scalar_one_or_none()
    if user is None or not user.is_active:
        raise UnauthorizedError("User account is inactive")

    memberships = await _load_memberships(db, user.id)
    target_org_id = payload.organization_id or session.organization_id
    selected = next((m for m in memberships if m.organization_id == target_org_id), None)
    if selected is None and memberships:
        selected = memberships[0]

    active_org_id = selected.organization_id if selected else None
    active_role = (
        selected.role
        if selected
        else (Role.PLATFORM_SUPER_ADMIN.value if user.is_superadmin else None)
    )

    # Rotate refresh token in-place on the active session
    new_raw_refresh = generate_secure_token(48)
    session.refresh_token_hash = hash_token(new_raw_refresh)
    session.organization_id = active_org_id
    session.last_used_at = now
    session.expires_at = now + timedelta(days=settings.refresh_token_expire_days)
    if ip_address:
        session.ip_address = ip_address[:64]
    if user_agent:
        session.user_agent = user_agent[:512]

    access_token = create_access_token(
        subject=user.id,
        organization_id=active_org_id,
        role=active_role,
        is_superadmin=user.is_superadmin,
        session_id=session.id,
    )
    await db.commit()

    return AuthTokenResponse(
        access_token=access_token,
        refresh_token=new_raw_refresh,
        expires_in=settings.access_token_expire_minutes * 60,
        user=UserSummary(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            phone=user.phone,
            is_email_verified=user.is_email_verified,
            is_superadmin=user.is_superadmin,
        ),
        active_organization_id=active_org_id,
        memberships=memberships,
    )


async def logout_user(
    db: AsyncSession,
    *,
    user_id: UUID,
    session_id: UUID | None,
    refresh_token: str | None = None,
    revoke_all: bool = False,
) -> None:
    """Revoke active session(s) on logout."""
    now = datetime.now(UTC)
    if revoke_all:
        await db.execute(
            update(UserSession)
            .where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
            .values(revoked_at=now)
        )
    elif refresh_token:
        await db.execute(
            update(UserSession)
            .where(
                UserSession.user_id == user_id,
                UserSession.refresh_token_hash == hash_token(refresh_token),
            )
            .values(revoked_at=now)
        )
    elif session_id is not None:
        await db.execute(
            update(UserSession)
            .where(UserSession.id == session_id, UserSession.user_id == user_id)
            .values(revoked_at=now)
        )
    await record_audit_event(
        db,
        action="auth.logout",
        resource_type="user_session",
        actor_user_id=user_id,
        resource_id=session_id,
        metadata={"revoke_all": revoke_all},
    )
    await db.commit()


async def create_password_reset_token(db: AsyncSession, email: str) -> str | None:
    """Generate a single-use password reset token if account exists."""
    settings = get_settings()
    user = (
        await db.execute(select(User).where(User.email == email.strip().lower()))
    ).scalar_one_or_none()
    if user is None or not user.is_active:
        return None

    raw_token = generate_secure_token(32)
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            expires_at=datetime.now(UTC)
            + timedelta(minutes=settings.password_reset_token_expire_minutes),
        )
    )
    await record_audit_event(
        db,
        action="auth.password_reset_requested",
        resource_type="user",
        actor_user_id=user.id,
        resource_id=user.id,
    )
    await db.commit()
    return raw_token if settings.environment in ("test", "development") else None


async def reset_password_with_token(db: AsyncSession, token: str, new_password: str) -> None:
    """Verify reset token, update Argon2id password hash, and revoke all existing sessions."""
    now = datetime.now(UTC)
    reset_row = (
        await db.execute(
            select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_token(token))
        )
    ).scalar_one_or_none()
    if reset_row is None or reset_row.used_at is not None or reset_row.expires_at <= now:
        raise ValidationAppError("Invalid or expired password reset token")

    user = (await db.execute(select(User).where(User.id == reset_row.user_id))).scalar_one_or_none()
    if user is None:
        raise NotFoundError("User not found")

    user.password_hash = hash_password(new_password)
    reset_row.used_at = now
    await db.execute(
        update(UserSession)
        .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    await record_audit_event(
        db,
        action="auth.password_reset_completed",
        resource_type="user",
        actor_user_id=user.id,
        resource_id=user.id,
    )
    await db.commit()


async def verify_email_with_token(db: AsyncSession, token: str) -> None:
    """Verify user email address using a single-use verification token."""
    now = datetime.now(UTC)
    row = (
        await db.execute(
            select(EmailVerificationToken).where(
                EmailVerificationToken.token_hash == hash_token(token)
            )
        )
    ).scalar_one_or_none()
    if row is None or row.verified_at is not None or row.expires_at <= now:
        raise ValidationAppError("Invalid or expired verification token")

    user = (await db.execute(select(User).where(User.id == row.user_id))).scalar_one_or_none()
    if user is None:
        raise NotFoundError("User not found")

    user.is_email_verified = True
    row.verified_at = now
    await record_audit_event(
        db,
        action="auth.email_verified",
        resource_type="user",
        actor_user_id=user.id,
        resource_id=user.id,
    )
    await db.commit()


async def get_me_profile(
    db: AsyncSession,
    *,
    user: User,
    active_org_id: UUID | None,
) -> MeResponse:
    """Build current user profile with active organization permissions."""
    memberships = await _load_memberships(db, user.id)
    selected = next((m for m in memberships if m.organization_id == active_org_id), None)
    if selected is None and memberships:
        selected = memberships[0]

    resolved_org_id = selected.organization_id if selected else None
    resolved_role = (
        selected.role
        if selected
        else (Role.PLATFORM_SUPER_ADMIN.value if user.is_superadmin else None)
    )

    perms: list[str] = []
    if user.is_superadmin:
        perms = sorted(p.value for p in Permission)
    elif resolved_role:
        perms = sorted(p.value for p in ROLE_PERMISSIONS.get(Role(resolved_role), set()))

    return MeResponse(
        user=UserSummary(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            phone=user.phone,
            is_email_verified=user.is_email_verified,
            is_superadmin=user.is_superadmin,
        ),
        active_organization_id=resolved_org_id,
        active_role=resolved_role,
        permissions=perms,
        memberships=memberships,
    )


async def list_active_sessions(db: AsyncSession, user_id: UUID) -> list[SessionOut]:
    now = datetime.now(UTC)
    rows = (
        (
            await db.execute(
                select(UserSession)
                .where(
                    UserSession.user_id == user_id,
                    UserSession.revoked_at.is_(None),
                    UserSession.expires_at > now,
                )
                .order_by(UserSession.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return [
        SessionOut(
            id=s.id,
            organization_id=s.organization_id,
            user_agent=s.user_agent,
            ip_address=s.ip_address,
            expires_at=s.expires_at,
            last_used_at=s.last_used_at,
            created_at=s.created_at,
        )
        for s in rows
    ]


async def revoke_session(db: AsyncSession, *, user_id: UUID, session_id: UUID) -> None:
    row = (
        await db.execute(
            select(UserSession).where(UserSession.id == session_id, UserSession.user_id == user_id)
        )
    ).scalar_one_or_none()
    if row is None:
        raise NotFoundError("Session not found")
    row.revoked_at = datetime.now(UTC)
    await db.commit()
