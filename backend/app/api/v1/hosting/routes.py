"""Hosting packages, hosting accounts, and websites endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session as OrmSession

from app.api.deps import AuthContext, get_client_ip, require_permission
from app.db.session import get_db
from app.schemas.phase3 import (
    HostingAccountCreate,
    HostingAccountResponse,
    HostingAccountStatusUpdate,
    HostingPackageCreate,
    HostingPackageResponse,
    WebsiteCreate,
    WebsiteResponse,
    WebsiteUpdate,
)
from app.services.hosting_service import HostingService, render_nginx_vhost

router = APIRouter(prefix="/hosting", tags=["Hosting"])


def _website_out(site) -> WebsiteResponse:
    res = WebsiteResponse.model_validate(site)
    res.nginx_vhost_preview = render_nginx_vhost(site.primary_domain, site.document_root, site.php_version)
    return res


@router.get("/packages", response_model=list[HostingPackageResponse])
def list_packages(
    ctx: AuthContext = Depends(require_permission("hosting:read", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> list[HostingPackageResponse]:
    rows = HostingService(db).list_packages(
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
    )
    return [HostingPackageResponse.model_validate(r) for r in rows]


@router.post("/packages", response_model=HostingPackageResponse, status_code=201)
def create_package(
    payload: HostingPackageCreate,
    request: Request,
    ctx: AuthContext = Depends(require_permission("hosting:manage")),
    db: OrmSession = Depends(get_db),
) -> HostingPackageResponse:
    pkg = HostingService(db).create_package(
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        data=payload.model_dump(),
        ip_client=get_client_ip(request),
    )
    return HostingPackageResponse.model_validate(pkg)


@router.get("/accounts", response_model=list[HostingAccountResponse])
def list_accounts(
    ctx: AuthContext = Depends(require_permission("hosting:read", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> list[HostingAccountResponse]:
    rows = HostingService(db).list_accounts(
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
    )
    return [HostingAccountResponse.model_validate(r) for r in rows]


@router.post("/accounts", response_model=HostingAccountResponse, status_code=201)
def create_account(
    payload: HostingAccountCreate,
    request: Request,
    ctx: AuthContext = Depends(require_permission("hosting:manage")),
    db: OrmSession = Depends(get_db),
) -> HostingAccountResponse:
    acc = HostingService(db).create_account(
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        actor_email=ctx.user.email,
        customer_id=payload.customer_id,
        package_id=payload.package_id,
        server_id=payload.server_id,
        system_username=payload.system_username,
        ip_client=get_client_ip(request),
    )
    return HostingAccountResponse.model_validate(acc)


@router.patch("/accounts/{account_id}/status", response_model=HostingAccountResponse)
def update_account_status(
    account_id: UUID,
    payload: HostingAccountStatusUpdate,
    request: Request,
    ctx: AuthContext = Depends(require_permission("hosting:manage")),
    db: OrmSession = Depends(get_db),
) -> HostingAccountResponse:
    acc = HostingService(db).update_account_status(
        account_id=account_id,
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
        actor_user_id=ctx.user.id,
        status=payload.status,
        ip_client=get_client_ip(request),
    )
    return HostingAccountResponse.model_validate(acc)


@router.get("/websites", response_model=list[WebsiteResponse])
def list_websites(
    ctx: AuthContext = Depends(require_permission("hosting:read", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> list[WebsiteResponse]:
    rows = HostingService(db).list_websites(
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
    )
    return [_website_out(r) for r in rows]


@router.post("/websites", response_model=WebsiteResponse, status_code=201)
def create_website(
    payload: WebsiteCreate,
    request: Request,
    ctx: AuthContext = Depends(require_permission("hosting:manage")),
    db: OrmSession = Depends(get_db),
) -> WebsiteResponse:
    site = HostingService(db).create_website(
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        hosting_account_id=payload.hosting_account_id,
        primary_domain=payload.primary_domain,
        php_version=payload.php_version,
        ip_client=get_client_ip(request),
    )
    return _website_out(site)


@router.patch("/websites/{website_id}", response_model=WebsiteResponse)
def update_website(
    website_id: UUID,
    payload: WebsiteUpdate,
    request: Request,
    ctx: AuthContext = Depends(require_permission("hosting:manage")),
    db: OrmSession = Depends(get_db),
) -> WebsiteResponse:
    site = HostingService(db).update_website(
        website_id=website_id,
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
        actor_user_id=ctx.user.id,
        php_version=payload.php_version,
        status=payload.status,
        ip_client=get_client_ip(request),
    )
    return _website_out(site)
