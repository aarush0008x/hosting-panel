"""Organization and member management endpoints with strict tenant isolation."""

from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session as OrmSession

from app.api.deps import AuthContext, get_client_ip, require_permission
from app.core.exceptions import AuthorizationError, NotFoundError
from app.db.session import get_db
from app.models.organization import OrganizationMember
from app.repositories.phase1 import OrganizationRepository
from app.schemas.phase1 import (
    OrganizationMemberCreateRequest,
    OrganizationMemberResponse,
    OrganizationMemberUpdateRequest,
    OrganizationSummary,
    OrganizationUpdateRequest,
)
from app.services.org_service import OrganizationService

router = APIRouter(prefix="/organizations", tags=["Organizations"])


def _member_to_response(member: OrganizationMember) -> OrganizationMemberResponse:
    return OrganizationMemberResponse(
        member_id=member.id,
        user_id=member.user.id,
        email=member.user.email,
        full_name=member.user.full_name,
        is_active=member.user.is_active,
        email_verified=member.user.email_verified,
        role_slug=member.role.slug,
        role_name=member.role.name,
        joined_at=member.joined_at,
    )


@router.get("/current", response_model=OrganizationSummary)
def get_current_organization(
    ctx: AuthContext = Depends(require_permission("org:read", enforce_csrf=False)),
) -> OrganizationSummary:
    return OrganizationSummary(
        id=ctx.organization.id,
        name=ctx.organization.name,
        slug=ctx.organization.slug,
        account_type=ctx.organization.account_type,
        status=ctx.organization.status,
        role_slug=ctx.role_slug,
        role_name=ctx.membership.role.name,
        permissions=sorted(ctx.permissions),
    )


@router.patch("/current", response_model=OrganizationSummary)
def update_current_organization(
    payload: OrganizationUpdateRequest,
    request: Request,
    ctx: AuthContext = Depends(require_permission("org:update")),
    db: OrmSession = Depends(get_db),
) -> OrganizationSummary:
    updated = OrganizationService(db).update_organization(
        organization=ctx.organization,
        actor_user=ctx.user,
        name=payload.name,
        ip_address=get_client_ip(request),
    )
    return OrganizationSummary(
        id=updated.id,
        name=updated.name,
        slug=updated.slug,
        account_type=updated.account_type,
        status=updated.status,
        role_slug=ctx.role_slug,
        role_name=ctx.membership.role.name,
        permissions=sorted(ctx.permissions),
    )


@router.get("/current/members", response_model=list[OrganizationMemberResponse])
def list_current_members(
    ctx: AuthContext = Depends(require_permission("users:read", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> list[OrganizationMemberResponse]:
    members = OrganizationRepository(db).list_org_members(ctx.organization.id)
    return [_member_to_response(m) for m in members]


@router.post("/current/members", response_model=OrganizationMemberResponse, status_code=201)
def add_member(
    payload: OrganizationMemberCreateRequest,
    request: Request,
    ctx: AuthContext = Depends(require_permission("org:members:manage")),
    db: OrmSession = Depends(get_db),
) -> OrganizationMemberResponse:
    member = OrganizationService(db).add_member(
        organization=ctx.organization,
        actor_user=ctx.user,
        actor_permissions=set(ctx.permissions),
        email=payload.email,
        full_name=payload.full_name,
        password=payload.password,
        role_slug=payload.role_slug,
        ip_address=get_client_ip(request),
    )
    return _member_to_response(member)


@router.patch("/current/members/{member_id}", response_model=OrganizationMemberResponse)
def update_member_role(
    member_id: UUID,
    payload: OrganizationMemberUpdateRequest,
    request: Request,
    ctx: AuthContext = Depends(require_permission("org:members:manage")),
    db: OrmSession = Depends(get_db),
) -> OrganizationMemberResponse:
    member = OrganizationService(db).update_member_role(
        organization=ctx.organization,
        actor_user=ctx.user,
        actor_permissions=set(ctx.permissions),
        member_id=member_id,
        role_slug=payload.role_slug,
        ip_address=get_client_ip(request),
    )
    return _member_to_response(member)


@router.delete("/current/members/{member_id}")
def remove_member(
    member_id: UUID,
    request: Request,
    ctx: AuthContext = Depends(require_permission("org:members:manage")),
    db: OrmSession = Depends(get_db),
) -> dict[str, str]:
    OrganizationService(db).remove_member(
        organization=ctx.organization,
        actor_user=ctx.user,
        member_id=member_id,
        ip_address=get_client_ip(request),
    )
    return {"message": "Member removed from organization"}


@router.get("/{organization_id}", response_model=OrganizationSummary)
def get_organization_by_id(
    organization_id: UUID,
    ctx: AuthContext = Depends(require_permission("org:read", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> OrganizationSummary:
    if organization_id != ctx.organization.id and "platform:manage" not in ctx.permissions:
        raise AuthorizationError("Cross-organization access is prohibited")

    org = OrganizationRepository(db).get_by_id(organization_id)
    if org is None:
        raise NotFoundError("Organization not found")

    return OrganizationSummary(
        id=org.id,
        name=org.name,
        slug=org.slug,
        account_type=org.account_type,
        status=org.status,
        role_slug=ctx.role_slug,
        role_name=ctx.membership.role.name,
        permissions=sorted(ctx.permissions),
    )
