"""DNS zone and record management endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session as OrmSession

from app.api.deps import AuthContext, get_client_ip, require_permission
from app.db.session import get_db
from app.schemas.phase4 import DnsRecordCreate, DnsRecordResponse, DnsZoneCreate, DnsZoneResponse
from app.services.db_dns_service import DatabaseDnsService

router = APIRouter(prefix="/dns", tags=["DNS"])


@router.get("/zones", response_model=list[DnsZoneResponse])
def list_zones(
    ctx: AuthContext = Depends(require_permission("dns:manage", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> list[DnsZoneResponse]:
    rows = DatabaseDnsService(db).list_zones(
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
    )
    return [DnsZoneResponse.model_validate(r) for r in rows]


@router.post("/zones", response_model=DnsZoneResponse, status_code=201)
def create_zone(
    payload: DnsZoneCreate,
    request: Request,
    ctx: AuthContext = Depends(require_permission("dns:manage")),
    db: OrmSession = Depends(get_db),
) -> DnsZoneResponse:
    zone = DatabaseDnsService(db).create_zone(
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        zone_name=payload.zone_name,
        ip_client=get_client_ip(request),
    )
    return DnsZoneResponse.model_validate(zone)


@router.get("/zones/{zone_id}/records", response_model=list[DnsRecordResponse])
def list_records(
    zone_id: UUID,
    ctx: AuthContext = Depends(require_permission("dns:manage", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> list[DnsRecordResponse]:
    rows = DatabaseDnsService(db).list_records(
        zone_id=zone_id,
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
    )
    return [DnsRecordResponse.model_validate(r) for r in rows]


@router.post("/zones/{zone_id}/records", response_model=DnsRecordResponse, status_code=201)
def create_record(
    zone_id: UUID,
    payload: DnsRecordCreate,
    request: Request,
    ctx: AuthContext = Depends(require_permission("dns:manage")),
    db: OrmSession = Depends(get_db),
) -> DnsRecordResponse:
    rec = DatabaseDnsService(db).create_record(
        zone_id=zone_id,
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
        actor_user_id=ctx.user.id,
        record_type=payload.record_type,
        name=payload.name,
        content=payload.content,
        ttl=payload.ttl,
        priority=payload.priority,
        ip_client=get_client_ip(request),
    )
    return DnsRecordResponse.model_validate(rec)


@router.delete("/zones/{zone_id}/records/{record_id}")
def delete_record(
    zone_id: UUID,
    record_id: UUID,
    request: Request,
    ctx: AuthContext = Depends(require_permission("dns:manage")),
    db: OrmSession = Depends(get_db),
) -> dict[str, str]:
    DatabaseDnsService(db).delete_record(
        zone_id=zone_id,
        record_id=record_id,
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
        actor_user_id=ctx.user.id,
        ip_client=get_client_ip(request),
    )
    return {"message": "DNS record deleted"}


@router.get("/zones/{zone_id}/export", response_class=PlainTextResponse)
def export_zone(
    zone_id: UUID,
    ctx: AuthContext = Depends(require_permission("dns:manage", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> PlainTextResponse:
    zone_text = DatabaseDnsService(db).export_bind_zone(
        zone_id=zone_id,
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
    )
    return PlainTextResponse(content=zone_text)
