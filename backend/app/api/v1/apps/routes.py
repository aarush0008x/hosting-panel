"""App and WHMCS zip package installer endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from sqlalchemy.orm import Session as OrmSession

from app.api.deps import AuthContext, get_client_ip, require_permission
from app.core.exceptions import AppException
from app.db.session import get_db
from app.schemas.extras import AppInstallRequest, InstalledAppResponse
from app.services.extras_service import ExtrasService

router = APIRouter(prefix="/apps", tags=["App Installer"])

MAX_ZIP_BYTES = 100 * 1024 * 1024


@router.get("", response_model=list[InstalledAppResponse])
def list_installed_apps(
    ctx: AuthContext = Depends(require_permission("hosting:read", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> list[InstalledAppResponse]:
    rows = ExtrasService(db).list_installed_apps(
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
    )
    return [InstalledAppResponse.model_validate(r) for r in rows]


@router.post("/install", response_model=InstalledAppResponse, status_code=201)
def install_scaffold(
    payload: AppInstallRequest,
    request: Request,
    ctx: AuthContext = Depends(require_permission("hosting:manage")),
    db: OrmSession = Depends(get_db),
) -> InstalledAppResponse:
    rec = ExtrasService(db).install_scaffold_app(
        website_id=payload.website_id,
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
        actor_user_id=ctx.user.id,
        app_slug=payload.app_slug,
        install_path=payload.install_path,
        ip_client=get_client_ip(request),
    )
    return InstalledAppResponse.model_validate(rec)


@router.post("/install-zip", response_model=InstalledAppResponse, status_code=201)
async def install_zip(
    request: Request,
    website_id: UUID = Form(...),
    app_slug: str = Form(default="whmcs"),
    install_path: str = Form(default=""),
    file: UploadFile = File(...),
    ctx: AuthContext = Depends(require_permission("hosting:manage")),
    db: OrmSession = Depends(get_db),
) -> InstalledAppResponse:
    raw = await file.read()
    if len(raw) > MAX_ZIP_BYTES:
        raise AppException("Zip package exceeds 100 MB limit", status_code=413, code="zip_too_large")
    clean_slug = "whmcs" if "whmcs" in app_slug.lower() else "custom_zip"
    rec = ExtrasService(db).install_zip_package(
        website_id=website_id,
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
        actor_user_id=ctx.user.id,
        app_slug=clean_slug,
        install_path=install_path,
        zip_bytes=raw,
        ip_client=get_client_ip(request),
    )
    return InstalledAppResponse.model_validate(rec)
