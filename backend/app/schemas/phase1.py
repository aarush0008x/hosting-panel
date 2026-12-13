"""Pydantic schemas for authentication, users, organizations, RBAC, audit logs, and dashboard."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


def _validate_password_strength(password: str) -> str:
    if len(password) < 10:
        raise ValueError("Password must be at least 10 characters long")
    has_upper = any(c.isupper() for c in password)
    has_lower = any(c.islower() for c in password)
    has_digit = any(c.isdigit() for c in password)
    if not (has_upper and has_lower and has_digit):
        raise ValueError("Password must include uppercase, lowercase, and numeric characters")
    return password


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=10, max_length=128)
    organization_name: str | None = Field(default=None, min_length=2, max_length=150)

    @field_validator("password")
    @classmethod
    def check_password(cls, value: str) -> str:
        return _validate_password_strength(value)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    totp_code: str | None = Field(default=None, max_length=12)


class SwitchOrganizationRequest(BaseModel):
    organization_id: UUID


class VerifyEmailRequest(BaseModel):
    token: str = Field(min_length=10, max_length=256)


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirmRequest(BaseModel):
    token: str = Field(min_length=10, max_length=256)
    new_password: str = Field(min_length=10, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_password(cls, value: str) -> str:
        return _validate_password_strength(value)


class MfaCodeRequest(BaseModel):
    totp_code: str = Field(min_length=6, max_length=12)


class MfaDisableRequest(BaseModel):
    password: str = Field(min_length=1, max_length=128)
    totp_code: str = Field(min_length=6, max_length=12)


class UserUpdateRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=10, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_password(cls, value: str) -> str:
        return _validate_password_strength(value)


class OrganizationUpdateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=150)


class OrganizationMemberCreateRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str | None = Field(default=None, min_length=10, max_length=128)
    role_slug: str = Field(min_length=2, max_length=64)

    @field_validator("password")
    @classmethod
    def check_optional_password(cls, value: str | None) -> str | None:
        if value is not None:
            return _validate_password_strength(value)
        return value


class OrganizationMemberUpdateRequest(BaseModel):
    role_slug: str = Field(min_length=2, max_length=64)


class CustomRoleCreateRequest(BaseModel):
    slug: str = Field(min_length=2, max_length=64, pattern=r"^[a-z0-9_-]+$")
    name: str = Field(min_length=2, max_length=100)
    description: str = Field(default="", max_length=255)
    permission_codes: list[str] = Field(min_length=1)


# --- Response Schemas ---

class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: EmailStr
    full_name: str
    is_active: bool
    email_verified: bool
    mfa_enabled: bool
    last_login_at: datetime | None = None
    created_at: datetime


class OrganizationSummary(BaseModel):
    id: UUID
    name: str
    slug: str
    account_type: str
    status: str
    role_slug: str
    role_name: str
    permissions: list[str]


class AuthMeResponse(BaseModel):
    user: UserResponse
    active_organization: OrganizationSummary
    organizations: list[OrganizationSummary]
    csrf_token: str


class AuthActionResponse(BaseModel):
    message: str
    user: UserResponse
    active_organization: OrganizationSummary
    csrf_token: str
    verification_token_preview: str | None = None


class SessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    ip_address: str | None
    user_agent: str | None
    created_at: datetime
    last_used_at: datetime | None
    expires_at: datetime
    revoked_at: datetime | None
    is_current: bool = False


class MfaSetupResponse(BaseModel):
    secret: str
    otpauth_uri: str


class OrganizationMemberResponse(BaseModel):
    member_id: UUID
    user_id: UUID
    email: EmailStr
    full_name: str
    is_active: bool
    email_verified: bool
    role_slug: str
    role_name: str
    joined_at: datetime | None


class PermissionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    category: str
    description: str


class RoleResponse(BaseModel):
    id: UUID
    organization_id: UUID | None
    slug: str
    name: str
    description: str
    is_system: bool
    permissions: list[str]


class AuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID | None
    actor_user_id: UUID | None
    action: str
    resource_type: str
    resource_id: str | None
    status: str
    ip_address: str | None
    created_at: datetime
    metadata_json: dict[str, Any]


class AuditLogListResponse(BaseModel):
    items: list[AuditLogResponse]
    total: int
    limit: int
    offset: int


class PlatformConfigResponse(BaseModel):
    product_name: str
    tagline: str
    version: str
    support_email: str
    environment: str


class DashboardOverviewResponse(BaseModel):
    scope: str
    organization_name: str
    role_slug: str
    metrics: dict[str, int]
    recent_audit_events: list[AuditLogResponse]
    system_health: dict[str, str]
