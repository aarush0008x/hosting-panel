"""Domains management endpoints."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session as OrmSession

from app.api.deps import AuthContext, get_client_ip, require_permission
from app.db.session import get_db
from app.schemas.phase3 import DomainCreate, DomainResponse
from app.services.hosting_service import HostingService

router = APIRouter(prefix="/domains", tags=["Domains"])


@router.get("", response_model=list[DomainResponse])
def list_domains(
    ctx: AuthContext = Depends(require_permission("hosting:read", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> list[DomainResponse]:
    rows = HostingService(db).list_domains(
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
    )
    return [DomainResponse.model_validate(r) for r in rows]


@router.post("", response_model=DomainResponse, status_code=201)
def create_domain(
    payload: DomainCreate,
    request: Request,
    ctx: AuthContext = Depends(require_permission("domains:manage")),
    db: OrmSession = Depends(get_db),
) -> DomainResponse:
    dom = HostingService(db).create_domain(
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        website_id=payload.website_id,
        domain_name=payload.domain_name,
        is_primary=payload.is_primary,
        ip_client=get_client_ip(request),
    )
    return DomainResponse.model_validate(dom)
