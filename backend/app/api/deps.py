"""FastAPI authentication, CSRF, and RBAC dependencies."""

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

import jwt
from fastapi import Depends, Request
from sqlalchemy.orm import Session as OrmSession

from app.core.config import get_settings
from app.core.exceptions import AuthenticationError, AuthorizationError
from app.core.security import decode_access_token, verify_csrf_tokens
from app.db.session import get_db
from app.models.organization import Organization, OrganizationMember
from app.models.session import Session
from app.models.user import User
from app.repositories.phase1 import OrganizationRepository, SessionRepository, UserRepository


@dataclass(frozen=True)
class AuthContext:
    user: User
    organization: Organization
    membership: OrganizationMember
    session: Session
    role_slug: str
    permissions: frozenset[str]


def get_client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


def verify_csrf(request: Request) -> None:
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    settings = get_settings()
    cookie_token = request.cookies.get(settings.CSRF_COOKIE_NAME)
    header_token = request.headers.get("X-CSRF-Token")
    if not verify_csrf_tokens(cookie_token, header_token):
        raise AuthorizationError("CSRF verification failed", code="csrf_invalid")


def get_current_auth(
    request: Request,
    db: OrmSession = Depends(get_db),
) -> AuthContext:
    settings = get_settings()
    access_token = request.cookies.get(settings.ACCESS_COOKIE_NAME)
    if not access_token:
        raise AuthenticationError("Authentication required", code="missing_credentials")

    try:
        payload = decode_access_token(access_token)
        user_id = UUID(payload["sub"])
        org_id = UUID(payload["org_id"])
        session_id = UUID(payload["sid"])
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise AuthenticationError("Invalid or expired session token", code="invalid_token") from exc

    session_repo = SessionRepository(db)
    sess = session_repo.get_by_id(session_id)
    now = datetime.now(timezone.utc)
    if sess is None or sess.revoked_at is not None:
        raise AuthenticationError("Session has been revoked", code="session_revoked")

    exp = sess.expires_at.replace(tzinfo=timezone.utc) if sess.expires_at.tzinfo is None else sess.expires_at
    if exp <= now:
        raise AuthenticationError("Session has expired", code="session_expired")

    user = UserRepository(db).get_by_id(user_id)
    if user is None or not user.is_active:
        raise AuthenticationError("Account is inactive or unavailable", code="account_disabled")

    membership = OrganizationRepository(db).get_membership(org_id, user.id)
    if membership is None or membership.organization.deleted_at is not None:
        raise AuthenticationError("Organization membership not found", code="org_access_denied")

    if membership.organization.status != "active":
        raise AuthorizationError("Organization is currently suspended", code="org_suspended")

    permissions = frozenset(
        rp.permission.code for rp in membership.role.role_permissions if rp.permission is not None
    )
    return AuthContext(
        user=user,
        organization=membership.organization,
        membership=membership,
        session=sess,
        role_slug=membership.role.slug,
        permissions=permissions,
    )


def require_csrf_auth(
    request: Request,
    ctx: AuthContext = Depends(get_current_auth),
) -> AuthContext:
    verify_csrf(request)
    return ctx


def require_permission(permission_code: str, *, enforce_csrf: bool = True):
    def _dependency(
        request: Request,
        ctx: AuthContext = Depends(get_current_auth),
    ) -> AuthContext:
        if enforce_csrf:
            verify_csrf(request)
        if "platform:manage" in ctx.permissions or permission_code in ctx.permissions:
            return ctx
        raise AuthorizationError(
            f"Missing required permission: {permission_code}",
            code="insufficient_permissions",
        )

    return _dependency
