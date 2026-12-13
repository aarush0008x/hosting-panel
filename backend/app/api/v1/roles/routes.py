"""RBAC roles and permissions endpoints."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session as OrmSession

from app.api.deps import AuthContext, get_client_ip, require_permission
from app.db.session import get_db
from app.repositories.phase1 import RbacRepository
from app.schemas.phase1 import CustomRoleCreateRequest, PermissionResponse, RoleResponse
from app.services.org_service import OrganizationService

router = APIRouter(prefix="/roles", tags=["RBAC"])


@router.get("/permissions", response_model=list[PermissionResponse])
def list_permissions(
    _ctx: AuthContext = Depends(require_permission("roles:read", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> list[PermissionResponse]:
    perms = RbacRepository(db).list_permissions()
    return [PermissionResponse.model_validate(p) for p in perms]


@router.get("", response_model=list[RoleResponse])
def list_roles(
    ctx: AuthContext = Depends(require_permission("roles:read", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> list[RoleResponse]:
    roles = RbacRepository(db).list_roles_for_org(ctx.organization.id)
    return [
        RoleResponse(
            id=r.id,
            organization_id=r.organization_id,
            slug=r.slug,
            name=r.name,
            description=r.description,
            is_system=r.is_system,
            permissions=sorted(rp.permission.code for rp in r.role_permissions if rp.permission is not None),
        )
        for r in roles
    ]


@router.post("", response_model=RoleResponse, status_code=201)
def create_custom_role(
    payload: CustomRoleCreateRequest,
    request: Request,
    ctx: AuthContext = Depends(require_permission("roles:manage")),
    db: OrmSession = Depends(get_db),
) -> RoleResponse:
    role = OrganizationService(db).create_custom_role(
        organization=ctx.organization,
        actor_user=ctx.user,
        actor_permissions=set(ctx.permissions),
        slug=payload.slug,
        name=payload.name,
        description=payload.description,
        permission_codes=payload.permission_codes,
        ip_address=get_client_ip(request),
    )
    # Reload via list or construct
    roles = RbacRepository(db).list_roles_for_org(ctx.organization.id)
    matched = next(r for r in roles if r.id == role.id)
    return RoleResponse(
        id=matched.id,
        organization_id=matched.organization_id,
        slug=matched.slug,
        name=matched.name,
        description=matched.description,
        is_system=matched.is_system,
        permissions=sorted(rp.permission.code for rp in matched.role_permissions if rp.permission is not None),
    )
