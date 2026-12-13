"""PHP INI Editor endpoints per website."""

from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session as OrmSession

from app.api.deps import AuthContext, get_client_ip, require_permission
from app.db.session import get_db
from app.schemas.extras import PhpIniResponse, PhpIniUpdateRequest
from app.services.extras_service import ExtrasService, render_fpm_pool_directives, render_user_ini

router = APIRouter(prefix="/php-ini", tags=["PHP INI Editor"])


@router.get("/{website_id}", response_model=PhpIniResponse)
def get_php_ini(
    website_id: UUID,
    ctx: AuthContext = Depends(require_permission("hosting:manage", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> PhpIniResponse:
    site, directives, updated_at = ExtrasService(db).get_php_ini(
        website_id=website_id,
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
    )
    return PhpIniResponse(
        website_id=site.id,
        primary_domain=site.primary_domain,
        php_version=site.php_version,
        directives=directives,
        user_ini_preview=render_user_ini(directives),
        fpm_pool_preview=render_fpm_pool_directives(directives),
        updated_at=updated_at,
    )


@router.put("/{website_id}", response_model=PhpIniResponse)
def update_php_ini(
    website_id: UUID,
    payload: PhpIniUpdateRequest,
    request: Request,
    ctx: AuthContext = Depends(require_permission("hosting:manage")),
    db: OrmSession = Depends(get_db),
) -> PhpIniResponse:
    site, directives, updated_at = ExtrasService(db).update_php_ini(
        website_id=website_id,
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
        actor_user_id=ctx.user.id,
        php_version=payload.php_version,
        directives=payload.directives,
        ip_client=get_client_ip(request),
    )
    return PhpIniResponse(
        website_id=site.id,
        primary_domain=site.primary_domain,
        php_version=site.php_version,
        directives=directives,
        user_ini_preview=render_user_ini(directives),
        fpm_pool_preview=render_fpm_pool_directives(directives),
        updated_at=updated_at,
    )
