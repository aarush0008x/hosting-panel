"""Server fleet inventory, enrollment token, telemetry, and job endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session as OrmSession

from app.api.deps import AuthContext, get_client_ip, require_permission
from app.db.session import get_db
from app.schemas.phase2 import (
    BackgroundJobResponse,
    ServerCapabilityResponse,
    ServerCreateRequest,
    ServerDetailResponse,
    ServerJobCreateRequest,
    ServerMetricResponse,
    ServerRegistrationResponse,
    ServerResponse,
    ServerUpdateRequest,
)
from app.services.server_service import ServerService

router = APIRouter(prefix="/servers", tags=["Servers"])


@router.get("", response_model=list[ServerResponse])
def list_servers(
    ctx: AuthContext = Depends(require_permission("servers:read", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> list[ServerResponse]:
    servers = ServerService(db).list_servers(
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
    )
    return [ServerResponse.model_validate(s) for s in servers]


@router.post("", response_model=ServerRegistrationResponse, status_code=201)
def register_server(
    payload: ServerCreateRequest,
    request: Request,
    ctx: AuthContext = Depends(require_permission("servers:manage")),
    db: OrmSession = Depends(get_db),
) -> ServerRegistrationResponse:
    server, token, expires_at = ServerService(db).register_server(
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        hostname=payload.hostname,
        ip_address=payload.ip_address,
        region=payload.region,
        ip_client=get_client_ip(request),
    )
    return ServerRegistrationResponse(
        server=ServerResponse.model_validate(server),
        enrollment_token=token,
        enrollment_expires_at=expires_at,
    )


@router.get("/{server_id}", response_model=ServerDetailResponse)
def get_server_detail(
    server_id: UUID,
    ctx: AuthContext = Depends(require_permission("servers:read", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> ServerDetailResponse:
    server, agent, caps, metric, jobs = ServerService(db).get_server_details(
        server_id=server_id,
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
    )
    return ServerDetailResponse(
        server=ServerResponse.model_validate(server),
        agent_version=agent.agent_version if agent else None,
        last_heartbeat_at=agent.last_heartbeat_at if agent else None,
        agent_revoked_at=agent.revoked_at if agent else None,
        capabilities=[ServerCapabilityResponse.model_validate(c) for c in caps],
        latest_metric=ServerMetricResponse.model_validate(metric) if metric else None,
        recent_jobs=[BackgroundJobResponse.model_validate(j) for j in jobs],
    )


@router.patch("/{server_id}", response_model=ServerResponse)
def update_server(
    server_id: UUID,
    payload: ServerUpdateRequest,
    request: Request,
    ctx: AuthContext = Depends(require_permission("servers:manage")),
    db: OrmSession = Depends(get_db),
) -> ServerResponse:
    server = ServerService(db).update_server(
        server_id=server_id,
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
        actor_user_id=ctx.user.id,
        ip_address=payload.ip_address,
        region=payload.region,
        maintenance_mode=payload.maintenance_mode,
        ip_client=get_client_ip(request),
    )
    return ServerResponse.model_validate(server)


@router.post("/{server_id}/rotate-token", response_model=ServerRegistrationResponse)
def rotate_server_token(
    server_id: UUID,
    request: Request,
    ctx: AuthContext = Depends(require_permission("servers:manage")),
    db: OrmSession = Depends(get_db),
) -> ServerRegistrationResponse:
    server, token, expires_at = ServerService(db).rotate_enrollment_token(
        server_id=server_id,
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
        actor_user_id=ctx.user.id,
        ip_client=get_client_ip(request),
    )
    return ServerRegistrationResponse(
        server=ServerResponse.model_validate(server),
        enrollment_token=token,
        enrollment_expires_at=expires_at,
    )


@router.post("/{server_id}/revoke-agent", response_model=ServerResponse)
def revoke_server_agent(
    server_id: UUID,
    request: Request,
    ctx: AuthContext = Depends(require_permission("servers:manage")),
    db: OrmSession = Depends(get_db),
) -> ServerResponse:
    server = ServerService(db).revoke_agent(
        server_id=server_id,
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
        actor_user_id=ctx.user.id,
        ip_client=get_client_ip(request),
    )
    return ServerResponse.model_validate(server)


@router.delete("/{server_id}")
def delete_server(
    server_id: UUID,
    request: Request,
    ctx: AuthContext = Depends(require_permission("servers:manage")),
    db: OrmSession = Depends(get_db),
) -> dict[str, str]:
    ServerService(db).delete_server(
        server_id=server_id,
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
        actor_user_id=ctx.user.id,
        ip_client=get_client_ip(request),
    )
    return {"message": "Server removed"}


@router.get("/{server_id}/metrics", response_model=list[ServerMetricResponse])
def get_server_metrics(
    server_id: UUID,
    limit: int = Query(default=50, ge=1, le=200),
    ctx: AuthContext = Depends(require_permission("servers:read", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> list[ServerMetricResponse]:
    rows = ServerService(db).list_metrics(
        server_id=server_id,
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
        limit=limit,
    )
    return [ServerMetricResponse.model_validate(r) for r in rows]


@router.post("/{server_id}/jobs", response_model=BackgroundJobResponse, status_code=201)
def dispatch_server_job(
    server_id: UUID,
    payload: ServerJobCreateRequest,
    request: Request,
    ctx: AuthContext = Depends(require_permission("servers:manage")),
    db: OrmSession = Depends(get_db),
) -> BackgroundJobResponse:
    job = ServerService(db).create_job(
        server_id=server_id,
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
        actor_user_id=ctx.user.id,
        job_type=payload.job_type,
        payload=payload.payload,
        ip_client=get_client_ip(request),
    )
    return BackgroundJobResponse.model_validate(job)
