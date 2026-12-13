"""Database and database-user management endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session as OrmSession

from app.api.deps import AuthContext, get_client_ip, require_permission
from app.core.config import get_settings
from app.db.session import get_db
from app.schemas.phase4 import DatabaseCreate, DatabaseResponse, DatabaseUserCreate, DatabaseUserResponse
from app.services.db_dns_service import DatabaseDnsService

router = APIRouter(prefix="/databases", tags=["Databases"])


def _db_out(row) -> DatabaseResponse:
    settings = get_settings()
    res = DatabaseResponse.model_validate(row)
    configured = bool(settings.MYSQL_HOST and settings.MYSQL_ADMIN_USER)
    res.connection_host = settings.MYSQL_HOST or "127.0.0.1"
    res.connection_port = settings.MYSQL_PORT if row.engine == "mariadb" else 5432
    res.provisioning_mode = "mariadb_live" if configured else "host_not_configured"
    return res


@router.get("", response_model=list[DatabaseResponse])
def list_databases(
    ctx: AuthContext = Depends(require_permission("databases:manage", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> list[DatabaseResponse]:
    rows = DatabaseDnsService(db).list_databases(
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
    )
    return [_db_out(r) for r in rows]


@router.post("", response_model=DatabaseResponse, status_code=201)
def create_database(
    payload: DatabaseCreate,
    request: Request,
    ctx: AuthContext = Depends(require_permission("databases:manage")),
    db: OrmSession = Depends(get_db),
) -> DatabaseResponse:
    row = DatabaseDnsService(db).create_database(
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        hosting_account_id=payload.hosting_account_id,
        name=payload.name,
        engine=payload.engine,
        ip_client=get_client_ip(request),
    )
    return _db_out(row)


@router.delete("/{database_id}")
def delete_database(
    database_id: UUID,
    request: Request,
    ctx: AuthContext = Depends(require_permission("databases:manage")),
    db: OrmSession = Depends(get_db),
) -> dict[str, str]:
    DatabaseDnsService(db).delete_database(
        db_id=database_id,
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
        actor_user_id=ctx.user.id,
        ip_client=get_client_ip(request),
    )
    return {"message": "Database removed"}


@router.get("/users", response_model=list[DatabaseUserResponse])
def list_database_users(
    ctx: AuthContext = Depends(require_permission("databases:manage", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> list[DatabaseUserResponse]:
    rows = DatabaseDnsService(db).list_database_users(
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
    )
    return [DatabaseUserResponse.model_validate(r) for r in rows]


@router.post("/users", response_model=DatabaseUserResponse, status_code=201)
def create_database_user(
    payload: DatabaseUserCreate,
    request: Request,
    ctx: AuthContext = Depends(require_permission("databases:manage")),
    db: OrmSession = Depends(get_db),
) -> DatabaseUserResponse:
    row = DatabaseDnsService(db).create_database_user(
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
        actor_user_id=ctx.user.id,
        database_id=payload.database_id,
        username=payload.username,
        privileges=payload.privileges,
        ip_client=get_client_ip(request),
    )
    return DatabaseUserResponse.model_validate(row)
