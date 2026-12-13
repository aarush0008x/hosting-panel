"""Cron jobs management endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session as OrmSession

from app.api.deps import AuthContext, get_client_ip, require_permission
from app.db.session import get_db
from app.schemas.extras import CronJobCreateRequest, CronJobResponse
from app.services.extras_service import ExtrasService

router = APIRouter(prefix="/cron", tags=["Cron Jobs"])


@router.get("", response_model=list[CronJobResponse])
def list_cron_jobs(
    ctx: AuthContext = Depends(require_permission("hosting:manage", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> list[CronJobResponse]:
    rows = ExtrasService(db).list_cron_jobs(
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
    )
    return [CronJobResponse.model_validate(r) for r in rows]


@router.post("", response_model=CronJobResponse, status_code=201)
def create_cron_job(
    payload: CronJobCreateRequest,
    request: Request,
    ctx: AuthContext = Depends(require_permission("hosting:manage")),
    db: OrmSession = Depends(get_db),
) -> CronJobResponse:
    row = ExtrasService(db).create_cron_job(
        website_id=payload.website_id,
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
        actor_user_id=ctx.user.id,
        schedule_expr=payload.schedule_expr,
        script_path=payload.script_path,
        ip_client=get_client_ip(request),
    )
    return CronJobResponse.model_validate(row)


@router.delete("/{cron_id}")
def delete_cron_job(
    cron_id: UUID,
    request: Request,
    ctx: AuthContext = Depends(require_permission("hosting:manage")),
    db: OrmSession = Depends(get_db),
) -> dict[str, str]:
    ExtrasService(db).delete_cron_job(
        cron_id=cron_id,
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
        actor_user_id=ctx.user.id,
        ip_client=get_client_ip(request),
    )
    return {"message": "Cron job deleted"}
