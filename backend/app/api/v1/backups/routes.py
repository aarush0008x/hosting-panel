"""Backup archive creation, verified restore, download, and schedules endpoints."""

from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from app.api.deps import AuthContext, get_client_ip, require_permission
from app.core.exceptions import AuthorizationError, NotFoundError
from app.db.session import get_db
from app.models.hosting import Backup
from app.schemas.phase5 import (
    BackupCreateRequest,
    BackupResponse,
    BackupScheduleCreate,
    BackupScheduleResponse,
)
from app.services.ssl_email_backup_service import SslEmailBackupService

router = APIRouter(prefix="/backups", tags=["Backups"])


@router.get("", response_model=list[BackupResponse])
def list_backups(
    ctx: AuthContext = Depends(require_permission("backups:manage", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> list[BackupResponse]:
    rows = SslEmailBackupService(db).list_backups(
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
    )
    return [BackupResponse.model_validate(r) for r in rows]


@router.post("", response_model=BackupResponse, status_code=201)
def create_backup(
    payload: BackupCreateRequest,
    request: Request,
    ctx: AuthContext = Depends(require_permission("backups:manage")),
    db: OrmSession = Depends(get_db),
) -> BackupResponse:
    row = SslEmailBackupService(db).create_backup(
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
        actor_user_id=ctx.user.id,
        hosting_account_id=payload.hosting_account_id,
        backup_type=payload.backup_type,
        ip_client=get_client_ip(request),
    )
    return BackupResponse.model_validate(row)


@router.post("/{backup_id}/restore", response_model=BackupResponse)
def restore_backup(
    backup_id: UUID,
    request: Request,
    ctx: AuthContext = Depends(require_permission("backups:manage")),
    db: OrmSession = Depends(get_db),
) -> BackupResponse:
    row = SslEmailBackupService(db).restore_backup(
        backup_id=backup_id,
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
        actor_user_id=ctx.user.id,
        ip_client=get_client_ip(request),
    )
    return BackupResponse.model_validate(row)


@router.get("/{backup_id}/download")
def download_backup(
    backup_id: UUID,
    ctx: AuthContext = Depends(require_permission("backups:manage", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
):
    row = db.scalar(select(Backup).where(Backup.id == backup_id, Backup.deleted_at.is_(None)))
    if row is None:
        raise NotFoundError("Backup not found")
    if "platform:manage" not in ctx.permissions and row.organization_id != ctx.organization.id:
        raise AuthorizationError("Cross-organization download prohibited")
    if not row.storage_uri or not Path(row.storage_uri).exists():
        raise NotFoundError("Archive file missing")
    p = Path(row.storage_uri)
    return FileResponse(path=str(p), filename=p.name)


@router.get("/schedules", response_model=list[BackupScheduleResponse])
def list_schedules(
    ctx: AuthContext = Depends(require_permission("backups:manage", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> list[BackupScheduleResponse]:
    rows = SslEmailBackupService(db).list_schedules(
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
    )
    return [BackupScheduleResponse.model_validate(r) for r in rows]


@router.post("/schedules", response_model=BackupScheduleResponse, status_code=201)
def create_schedule(
    payload: BackupScheduleCreate,
    request: Request,
    ctx: AuthContext = Depends(require_permission("backups:manage")),
    db: OrmSession = Depends(get_db),
) -> BackupScheduleResponse:
    row = SslEmailBackupService(db).create_schedule(
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
        actor_user_id=ctx.user.id,
        hosting_account_id=payload.hosting_account_id,
        frequency=payload.frequency,
        retention_count=payload.retention_count,
        ip_client=get_client_ip(request),
    )
    return BackupScheduleResponse.model_validate(row)
