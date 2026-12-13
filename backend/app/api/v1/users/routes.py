"""User profile and organization-scoped user endpoints."""

from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session as OrmSession

from app.api.deps import AuthContext, get_client_ip, get_current_auth, require_csrf_auth, require_permission
from app.core.exceptions import AuthenticationError, NotFoundError
from app.core.security import hash_password, verify_password
from app.db.session import get_db
from app.repositories.phase1 import AuditRepository, OrganizationRepository, SessionRepository
from app.schemas.phase1 import ChangePasswordRequest, UserResponse, UserUpdateRequest

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me", response_model=UserResponse)
def get_my_profile(ctx: AuthContext = Depends(get_current_auth)) -> UserResponse:
    return UserResponse.model_validate(ctx.user)


@router.patch("/me", response_model=UserResponse)
def update_my_profile(
    payload: UserUpdateRequest,
    request: Request,
    ctx: AuthContext = Depends(require_csrf_auth),
    db: OrmSession = Depends(get_db),
) -> UserResponse:
    ctx.user.full_name = payload.full_name.strip()
    AuditRepository(db).log(
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="user.profile_updated",
        resource_type="user",
        resource_id=str(ctx.user.id),
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(ctx.user)
    return UserResponse.model_validate(ctx.user)


@router.post("/me/change-password")
def change_my_password(
    payload: ChangePasswordRequest,
    request: Request,
    ctx: AuthContext = Depends(require_csrf_auth),
    db: OrmSession = Depends(get_db),
) -> dict[str, str]:
    if not verify_password(payload.current_password, ctx.user.password_hash):
        raise AuthenticationError("Current password is incorrect", code="invalid_credentials")

    ctx.user.password_hash = hash_password(payload.new_password)
    SessionRepository(db).revoke_all_for_user(
        ctx.user.id,
        revoked_at=datetime.now(timezone.utc),
        except_session_id=ctx.session.id,
    )
    AuditRepository(db).log(
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="user.password_changed",
        resource_type="user",
        resource_id=str(ctx.user.id),
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"message": "Password changed successfully"}


@router.get("", response_model=list[UserResponse])
def list_organization_users(
    ctx: AuthContext = Depends(require_permission("users:read", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> list[UserResponse]:
    members = OrganizationRepository(db).list_org_members(ctx.organization.id)
    return [UserResponse.model_validate(m.user) for m in members]


@router.get("/{user_id}", response_model=UserResponse)
def get_organization_user(
    user_id: UUID,
    ctx: AuthContext = Depends(require_permission("users:read", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> UserResponse:
    membership = OrganizationRepository(db).get_membership(ctx.organization.id, user_id)
    if membership is None or membership.user.deleted_at is not None:
        raise NotFoundError("User not found in current organization")
    return UserResponse.model_validate(membership.user)
