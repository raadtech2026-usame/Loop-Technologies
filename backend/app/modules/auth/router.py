"""Authentication API routes."""

from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import AuthenticatedActor, get_current_actor
from app.core.config import get_settings
from app.core.database import get_db
from app.core.rate_limit import limiter
from app.modules.auth.schemas import (
    AuthTokenResponse,
    ForgotPasswordRequest,
    LoginRequest,
    LogoutRequest,
    MeResponse,
    MessageResponse,
    RefreshTokenRequest,
    RegisterOrganizationRequest,
    ResetPasswordRequest,
    SessionOut,
    VerifyEmailRequest,
)
from app.modules.auth.service import (
    create_password_reset_token,
    get_me_profile,
    list_active_sessions,
    login_user,
    logout_user,
    refresh_user_session,
    register_organization_and_owner,
    reset_password_with_token,
    revoke_session,
    verify_email_with_token,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register healthcare organization and owner account",
)
@limiter.limit(get_settings().rate_limit_auth)
async def register(
    request: Request,
    payload: RegisterOrganizationRequest,
    db: AsyncSession = Depends(get_db),
) -> AuthTokenResponse:
    return await register_organization_and_owner(
        db,
        payload,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


@router.post("/login", response_model=AuthTokenResponse, summary="Authenticate and issue tokens")
@limiter.limit(get_settings().rate_limit_auth)
async def login(
    request: Request,
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db),
) -> AuthTokenResponse:
    return await login_user(
        db,
        payload,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


@router.post("/refresh", response_model=AuthTokenResponse, summary="Rotate refresh token")
async def refresh(
    request: Request,
    payload: RefreshTokenRequest,
    db: AsyncSession = Depends(get_db),
) -> AuthTokenResponse:
    return await refresh_user_session(
        db,
        payload,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


@router.post("/logout", response_model=MessageResponse, summary="Logout and revoke session")
async def logout(
    payload: LogoutRequest,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    await logout_user(
        db,
        user_id=actor.user.id,
        session_id=actor.session_id,
        refresh_token=payload.refresh_token,
        revoke_all=payload.revoke_all,
    )
    return MessageResponse(message="Logged out successfully")


@router.post("/forgot-password", response_model=MessageResponse, summary="Request password reset")
@limiter.limit(get_settings().rate_limit_auth)
async def forgot_password(
    request: Request,
    payload: ForgotPasswordRequest,
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    debug_token = await create_password_reset_token(db, payload.email)
    return MessageResponse(
        message="If an account exists for that email, reset instructions have been issued.",
        debug_token=debug_token,
    )


@router.post("/reset-password", response_model=MessageResponse, summary="Reset password with token")
async def reset_password(
    payload: ResetPasswordRequest,
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    await reset_password_with_token(db, payload.token, payload.new_password)
    return MessageResponse(message="Password has been reset successfully")


@router.post("/verify-email", response_model=MessageResponse, summary="Verify email address")
async def verify_email(
    payload: VerifyEmailRequest,
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    await verify_email_with_token(db, payload.token)
    return MessageResponse(message="Email verified successfully")


@router.get("/me", response_model=MeResponse, summary="Current user profile and permissions")
async def me(
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> MeResponse:
    return await get_me_profile(db, user=actor.user, active_org_id=actor.token_org_id)


@router.get("/sessions", response_model=list[SessionOut], summary="List active sessions")
async def get_sessions(
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> list[SessionOut]:
    return await list_active_sessions(db, actor.user.id)


@router.delete(
    "/sessions/{session_id}",
    response_model=MessageResponse,
    summary="Revoke a specific session",
)
async def delete_session(
    session_id: UUID,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    await revoke_session(db, user_id=actor.user.id, session_id=session_id)
    return MessageResponse(message="Session revoked")
