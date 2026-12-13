"""Audit log query endpoints scoped strictly to organization ownership."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session as OrmSession

from app.api.deps import AuthContext, require_permission
from app.db.session import get_db
from app.repositories.phase1 import AuditRepository
from app.schemas.phase1 import AuditLogListResponse, AuditLogResponse

router = APIRouter(prefix="/audit", tags=["Audit Logs"])


@router.get("", response_model=AuditLogListResponse)
def list_audit_logs(
    action: str | None = Query(default=None),
    resource_type: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    ctx: AuthContext = Depends(require_permission("audit:read", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> AuditLogListResponse:
    org_filter = None if "platform:manage" in ctx.permissions else ctx.organization.id
    items, total = AuditRepository(db).list_logs(
        organization_id=org_filter,
        action=action,
        resource_type=resource_type,
        limit=limit,
        offset=offset,
    )
    return AuditLogListResponse(
        items=[AuditLogResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )
