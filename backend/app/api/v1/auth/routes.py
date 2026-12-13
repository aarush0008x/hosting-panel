"""Authentication, session, email verification, password reset, and MFA endpoints."""

from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session as OrmSession

from app.api.deps import AuthContext, get_client_ip, get_current_auth, require_csrf_auth, verify_csrf
from app.core.config import get_settings
from app.core.exceptions import AuthenticationError, NotFoundError, RateLimitError
from app.core.rate_limit import rate_limiter
from app.db.session import get_db
from app.models.organization import OrganizationMember
from app.repositories.phase1 import OrganizationRepository, SessionRepository
from app.schemas.phase1 import (
    AuthActionResponse,
    AuthMeResponse,
    LoginRequest,
    MfaCodeRequest,
    MfaDisableRequest,
    MfaSetupResponse,
    OrganizationSummary,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    RegisterRequest,
    SessionResponse,
    SwitchOrganizationRequest,
    UserResponse,
    VerifyEmailRequest,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _to_org_summary(membership: OrganizationMember) -> OrganizationSummary:
    perms = sorted(
        rp.permission.code
        for rp in membership.role.role_permissions
        if rp.permission is not None
    )
    return OrganizationSummary(
        id=membership.organization.id,
        name=membership.organization.name,
        slug=membership.organization.slug,
        account_type=membership.organization.account_type,
        status=membership.organization.status,
        role_slug=membership.role.slug,
        role_name=membership.role.name,
        permissions=perms,
    )


def _set_auth_cookies(
    response: Response,
    *,
    access_token: str,
    refresh_token: str | None = None,
    csrf_token: str | None = None,
) -> None:
    settings = get_settings()
    common = {
        "secure": settings.COOKIE_SECURE,
        "samesite": settings.COOKIE_SAMESITE,
        "domain": settings.COOKIE_DOMAIN,
        "path": "/",
    }
    response.set_cookie(
        key=settings.ACCESS_COOKIE_NAME,
        value=access_token,
        httponly=True,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        **common,
    )
    if refresh_token is not None:
        response.set_cookie(
            key=settings.REFRESH_COOKIE_NAME,
            value=refresh_token,
            httponly=True,
            max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
            **common,
        )
    if csrf_token is not None:
        response.set_cookie(
            key=settings.CSRF_COOKIE_NAME,
            value=csrf_token,
            httponly=False,
            max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
            **common,
        )


def _clear_auth_cookies(response: Response) -> None:
    settings = get_settings()
    for cookie_name in (
        settings.ACCESS_COOKIE_NAME,
        settings.REFRESH_COOKIE_NAME,
        settings.CSRF_COOKIE_NAME,
    ):
        response.delete_cookie(
            key=cookie_name,
            domain=settings.COOKIE_DOMAIN,
            path="/",
        )


def _enforce_auth_rate_limit(request: Request, scope: str) -> None:
    settings = get_settings()
    ip = get_client_ip(request) or "unknown"
    allowed, _ = rate_limiter.allow(f"auth:{scope}:{ip}", settings.AUTH_RATE_LIMIT_PER_MINUTE, 60)
    if not allowed:
        raise RateLimitError()


@router.post("/register", response_model=AuthActionResponse, status_code=201)
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: OrmSession = Depends(get_db),
) -> AuthActionResponse:
    _enforce_auth_rate_limit(request, "register")
    bundle = AuthService(db).register(
        email=payload.email,
        full_name=payload.full_name,
        password=payload.password,
        organization_name=payload.organization_name,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("User-Agent"),
    )
    _set_auth_cookies(
        response,
        access_token=bundle.access_token,
        refresh_token=bundle.refresh_token,
        csrf_token=bundle.csrf_token,
    )
    return AuthActionResponse(
        message="Account created successfully",
        user=UserResponse.model_validate(bundle.user),
        active_organization=_to_org_summary(bundle.membership),
        csrf_token=bundle.csrf_token,
        verification_token_preview=bundle.verification_token_preview,
    )


@router.post("/login", response_model=AuthActionResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: OrmSession = Depends(get_db),
) -> AuthActionResponse:
    _enforce_auth_rate_limit(request, "login")
    bundle = AuthService(db).login(
        email=payload.email,
        password=payload.password,
        totp_code=payload.totp_code,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("User-Agent"),
    )
    _set_auth_cookies(
        response,
        access_token=bundle.access_token,
        refresh_token=bundle.refresh_token,
        csrf_token=bundle.csrf_token,
    )
    return AuthActionResponse(
        message="Signed in successfully",
        user=UserResponse.model_validate(bundle.user),
        active_organization=_to_org_summary(bundle.membership),
        csrf_token=bundle.csrf_token,
    )


@router.post("/refresh", response_model=AuthActionResponse)
def refresh(
    request: Request,
    response: Response,
    db: OrmSession = Depends(get_db),
) -> AuthActionResponse:
    verify_csrf(request)
    settings = get_settings()
    raw_refresh = request.cookies.get(settings.REFRESH_COOKIE_NAME)
    if not raw_refresh:
        raise AuthenticationError("Refresh cookie missing", code="missing_refresh_token")

    bundle = AuthService(db).refresh_session(
        raw_refresh_token=raw_refresh,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("User-Agent"),
    )
    _set_auth_cookies(
        response,
        access_token=bundle.access_token,
        refresh_token=bundle.refresh_token,
        csrf_token=bundle.csrf_token,
    )
    return AuthActionResponse(
        message="Session refreshed",
        user=UserResponse.model_validate(bundle.user),
        active_organization=_to_org_summary(bundle.membership),
        csrf_token=bundle.csrf_token,
    )


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    ctx: AuthContext = Depends(require_csrf_auth),
    db: OrmSession = Depends(get_db),
) -> dict[str, str]:
    AuthService(db).logout(
        session=ctx.session,
        user=ctx.user,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("User-Agent"),
    )
    _clear_auth_cookies(response)
    return {"message": "Signed out successfully"}


@router.get("/me", response_model=AuthMeResponse)
def get_me(
    request: Request,
    ctx: AuthContext = Depends(get_current_auth),
    db: OrmSession = Depends(get_db),
) -> AuthMeResponse:
    settings = get_settings()
    memberships = OrganizationRepository(db).list_user_memberships(ctx.user.id)
    csrf_token = request.cookies.get(settings.CSRF_COOKIE_NAME) or ""
    return AuthMeResponse(
        user=UserResponse.model_validate(ctx.user),
        active_organization=_to_org_summary(ctx.membership),
        organizations=[_to_org_summary(m) for m in memberships],
        csrf_token=csrf_token,
    )


@router.post("/switch-organization", response_model=AuthMeResponse)
def switch_organization(
    payload: SwitchOrganizationRequest,
    request: Request,
    response: Response,
    ctx: AuthContext = Depends(require_csrf_auth),
    db: OrmSession = Depends(get_db),
) -> AuthMeResponse:
    membership, access_token = AuthService(db).switch_organization(
        user=ctx.user,
        session=ctx.session,
        target_org_id=payload.organization_id,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("User-Agent"),
    )
    _set_auth_cookies(response, access_token=access_token)
    settings = get_settings()
    memberships = OrganizationRepository(db).list_user_memberships(ctx.user.id)
    return AuthMeResponse(
        user=UserResponse.model_validate(ctx.user),
        active_organization=_to_org_summary(membership),
        organizations=[_to_org_summary(m) for m in memberships],
        csrf_token=request.cookies.get(settings.CSRF_COOKIE_NAME) or "",
    )


@router.get("/sessions", response_model=list[SessionResponse])
def list_sessions(
    ctx: AuthContext = Depends(get_current_auth),
    db: OrmSession = Depends(get_db),
) -> list[SessionResponse]:
    rows = SessionRepository(db).list_user_sessions(ctx.user.id)
    result: list[SessionResponse] = []
    for row in rows:
        item = SessionResponse.model_validate(row)
        item.is_current = row.id == ctx.session.id
        result.append(item)
    return result


@router.delete("/sessions/{session_id}")
def revoke_session(
    session_id: UUID,
    ctx: AuthContext = Depends(require_csrf_auth),
    db: OrmSession = Depends(get_db),
) -> dict[str, str]:
    repo = SessionRepository(db)
    target = repo.get_by_id(session_id)
    if target is None or target.user_id != ctx.user.id:
        raise NotFoundError("Session not found")
    if target.revoked_at is None:
        target.revoked_at = datetime.now(timezone.utc)
        db.commit()
    return {"message": "Session revoked"}


@router.post("/verify-email")
def verify_email(
    payload: VerifyEmailRequest,
    request: Request,
    db: OrmSession = Depends(get_db),
) -> dict[str, str]:
    AuthService(db).verify_email(raw_token=payload.token, ip_address=get_client_ip(request))
    return {"message": "Email verified successfully"}


@router.post("/password-reset/request")
def request_password_reset(
    payload: PasswordResetRequest,
    request: Request,
    db: OrmSession = Depends(get_db),
) -> dict[str, str | None]:
    _enforce_auth_rate_limit(request, "password_reset")
    preview = AuthService(db).request_password_reset(email=payload.email, ip_address=get_client_ip(request))
    return {
        "message": "If an account exists for that email, reset instructions have been issued.",
        "reset_token_preview": preview,
    }


@router.post("/password-reset/confirm")
def confirm_password_reset(
    payload: PasswordResetConfirmRequest,
    request: Request,
    db: OrmSession = Depends(get_db),
) -> dict[str, str]:
    AuthService(db).confirm_password_reset(
        raw_token=payload.token,
        new_password=payload.new_password,
        ip_address=get_client_ip(request),
    )
    return {"message": "Password has been reset successfully"}


@router.post("/mfa/setup", response_model=MfaSetupResponse)
def setup_mfa(
    ctx: AuthContext = Depends(require_csrf_auth),
    db: OrmSession = Depends(get_db),
) -> MfaSetupResponse:
    secret, uri = AuthService(db).setup_mfa(user=ctx.user)
    return MfaSetupResponse(secret=secret, otpauth_uri=uri)


@router.post("/mfa/enable")
def enable_mfa(
    payload: MfaCodeRequest,
    request: Request,
    ctx: AuthContext = Depends(require_csrf_auth),
    db: OrmSession = Depends(get_db),
) -> dict[str, str]:
    AuthService(db).enable_mfa(
        user=ctx.user,
        organization_id=ctx.organization.id,
        totp_code=payload.totp_code,
        ip_address=get_client_ip(request),
    )
    return {"message": "Multi-factor authentication enabled"}


@router.post("/mfa/disable")
def disable_mfa(
    payload: MfaDisableRequest,
    request: Request,
    ctx: AuthContext = Depends(require_csrf_auth),
    db: OrmSession = Depends(get_db),
) -> dict[str, str]:
    AuthService(db).disable_mfa(
        user=ctx.user,
        organization_id=ctx.organization.id,
        password=payload.password,
        totp_code=payload.totp_code,
        ip_address=get_client_ip(request),
    )
    return {"message": "Multi-factor authentication disabled"}
