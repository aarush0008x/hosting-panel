"""Sandboxed website File Manager endpoints with strict path-traversal enforcement."""

from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session as OrmSession

from app.api.deps import AuthContext, get_client_ip, require_permission
from app.core.exceptions import AppException
from app.db.session import get_db
from app.schemas.phase3 import (
    FileEntryResponse,
    FileMkdirRequest,
    FileReadResponse,
    FileRenameRequest,
    FileWriteRequest,
)
from app.services.hosting_service import HostingService

router = APIRouter(prefix="/files", tags=["File Manager"])

MAX_UPLOAD_BYTES = 25 * 1024 * 1024


@router.get("/{website_id}/list", response_model=list[FileEntryResponse])
def list_directory(
    website_id: UUID,
    path: str = Query(default=""),
    q: str | None = Query(default=None),
    ctx: AuthContext = Depends(require_permission("files:manage", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> list[FileEntryResponse]:
    return HostingService(db).list_files(
        website_id=website_id,
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
        rel_path=path,
        query=q,
    )


@router.get("/{website_id}/read", response_model=FileReadResponse)
def read_text_file(
    website_id: UUID,
    path: str = Query(...),
    ctx: AuthContext = Depends(require_permission("files:manage", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> FileReadResponse:
    content, size = HostingService(db).read_file(
        website_id=website_id,
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
        rel_path=path,
    )
    return FileReadResponse(path=path, content=content, size_bytes=size)


@router.post("/{website_id}/write", response_model=FileEntryResponse)
def write_text_file(
    website_id: UUID,
    payload: FileWriteRequest,
    request: Request,
    ctx: AuthContext = Depends(require_permission("files:manage")),
    db: OrmSession = Depends(get_db),
) -> FileEntryResponse:
    return HostingService(db).write_file_bytes(
        website_id=website_id,
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
        actor_user_id=ctx.user.id,
        rel_path=payload.path,
        raw_bytes=payload.content.encode("utf-8"),
        ip_client=get_client_ip(request),
    )


@router.post("/{website_id}/upload", response_model=FileEntryResponse)
async def upload_file(
    website_id: UUID,
    request: Request,
    path: str = Form(default=""),
    file: UploadFile = File(...),
    ctx: AuthContext = Depends(require_permission("files:manage")),
    db: OrmSession = Depends(get_db),
) -> FileEntryResponse:
    raw = await file.read()
    if len(raw) > MAX_UPLOAD_BYTES:
        raise AppException("Uploaded file exceeds 25 MB limit", status_code=413, code="file_too_large")
    filename = (file.filename or "upload.bin").replace("\\", "/").split("/")[-1]
    rel_target = f"{path.strip().rstrip('/')}/{filename}".lstrip("/")
    return HostingService(db).write_file_bytes(
        website_id=website_id,
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
        actor_user_id=ctx.user.id,
        rel_path=rel_target,
        raw_bytes=raw,
        ip_client=get_client_ip(request),
    )


@router.get("/{website_id}/download")
def download_file(
    website_id: UUID,
    path: str = Query(...),
    ctx: AuthContext = Depends(require_permission("files:manage", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
):
    file_path = HostingService(db).get_download_path(
        website_id=website_id,
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
        rel_path=path,
    )
    return FileResponse(path=str(file_path), filename=file_path.name)


@router.post("/{website_id}/mkdir", response_model=FileEntryResponse)
def mkdir(
    website_id: UUID,
    payload: FileMkdirRequest,
    ctx: AuthContext = Depends(require_permission("files:manage")),
    db: OrmSession = Depends(get_db),
) -> FileEntryResponse:
    return HostingService(db).create_directory(
        website_id=website_id,
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
        rel_path=payload.path,
    )


@router.post("/{website_id}/rename", response_model=FileEntryResponse)
def rename_entry(
    website_id: UUID,
    payload: FileRenameRequest,
    ctx: AuthContext = Depends(require_permission("files:manage")),
    db: OrmSession = Depends(get_db),
) -> FileEntryResponse:
    return HostingService(db).rename_path(
        website_id=website_id,
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
        source_path=payload.source_path,
        target_path=payload.target_path,
    )


@router.delete("/{website_id}/entry")
def delete_entry(
    website_id: UUID,
    request: Request,
    path: str = Query(...),
    ctx: AuthContext = Depends(require_permission("files:manage")),
    db: OrmSession = Depends(get_db),
) -> dict[str, str]:
    HostingService(db).delete_path(
        website_id=website_id,
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
        actor_user_id=ctx.user.id,
        rel_path=path,
        ip_client=get_client_ip(request),
    )
    return {"message": "Entry deleted"}
