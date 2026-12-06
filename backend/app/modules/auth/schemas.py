"""Authentication request and response schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator


class RegisterOrganizationRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    phone: str | None = Field(default=None, max_length=32)
    organization_name: str = Field(min_length=2, max_length=200)
    industry: str | None = Field(default=None, min_length=2, max_length=80)
    # Accepted during transition for older clients; not used to select product behavior.
    facility_type: str | None = Field(default=None, max_length=50)
    timezone: str = Field(default="Africa/Mogadishu", max_length=64)
    default_language: str = Field(default="en", pattern="^(en|so|ar)$")
    country: str = Field(default="SO", min_length=2, max_length=64)

    @field_validator("industry")
    @classmethod
    def normalize_industry(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if value and len(value) < 2:
            raise ValueError("Industry must contain at least two characters")
        return value or None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    organization_id: UUID | None = None


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(min_length=16)
    organization_id: UUID | None = None


class LogoutRequest(BaseModel):
    refresh_token: str | None = None
    revoke_all: bool = False


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=16)
    new_password: str = Field(min_length=8, max_length=128)


class VerifyEmailRequest(BaseModel):
    token: str = Field(min_length=16)


class MembershipSummary(BaseModel):
    membership_id: UUID
    organization_id: UUID
    organization_name: str
    organization_slug: str
    role: str
    is_default: bool


class UserSummary(BaseModel):
    id: UUID
    email: str
    full_name: str
    phone: str | None
    is_email_verified: bool
    is_superadmin: bool


class AuthTokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserSummary
    active_organization_id: UUID | None
    memberships: list[MembershipSummary]
    verification_token_debug: str | None = None


class MeResponse(BaseModel):
    user: UserSummary
    active_organization_id: UUID | None
    active_role: str | None
    permissions: list[str]
    memberships: list[MembershipSummary]


class SessionOut(BaseModel):
    id: UUID
    organization_id: UUID | None
    user_agent: str | None
    ip_address: str | None
    expires_at: datetime
    last_used_at: datetime | None
    created_at: datetime


class MessageResponse(BaseModel):
    message: str
    debug_token: str | None = None
