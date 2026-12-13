"""SSL certificate management and X.509 PEM inspection endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session as OrmSession

from app.api.deps import AuthContext, get_client_ip, require_permission
from app.db.session import get_db
from app.schemas.phase5 import (
    SslCertificateResponse,
    SslInspectRequest,
    SslInspectResponse,
    SslIssueRequest,
)
from app.services.ssl_email_backup_service import SslEmailBackupService, inspect_pem_certificate

router = APIRouter(prefix="/ssl", tags=["SSL Certificates"])


def _to_out(cert, domain_name: str, svc: SslEmailBackupService) -> SslCertificateResponse:
    res = SslCertificateResponse.model_validate(cert)
    res.domain_name = domain_name
    res.acme_configured = bool(svc.settings.ACME_EMAIL and svc.settings.ACME_WEBROOT)
    return res


@router.get("/certificates", response_model=list[SslCertificateResponse])
def list_certificates(
    ctx: AuthContext = Depends(require_permission("ssl:manage", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> list[SslCertificateResponse]:
    svc = SslEmailBackupService(db)
    rows = svc.list_certificates(
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
    )
    return [_to_out(cert, dom, svc) for cert, dom in rows]


@router.post("/certificates", response_model=SslCertificateResponse, status_code=201)
def issue_certificate(
    payload: SslIssueRequest,
    request: Request,
    ctx: AuthContext = Depends(require_permission("ssl:manage")),
    db: OrmSession = Depends(get_db),
) -> SslCertificateResponse:
    svc = SslEmailBackupService(db)
    cert, dom = svc.issue_certificate(
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
        actor_user_id=ctx.user.id,
        domain_id=payload.domain_id,
        issuer=payload.issuer,
        ip_client=get_client_ip(request),
    )
    return _to_out(cert, dom, svc)


@router.post("/certificates/{cert_id}/renew", response_model=SslCertificateResponse)
def renew_certificate(
    cert_id: UUID,
    request: Request,
    ctx: AuthContext = Depends(require_permission("ssl:manage")),
    db: OrmSession = Depends(get_db),
) -> SslCertificateResponse:
    svc = SslEmailBackupService(db)
    cert, dom = svc.renew_certificate(
        cert_id=cert_id,
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
        actor_user_id=ctx.user.id,
        ip_client=get_client_ip(request),
    )
    return _to_out(cert, dom, svc)


@router.post("/inspect", response_model=SslInspectResponse)
def inspect_certificate(
    payload: SslInspectRequest,
    _ctx: AuthContext = Depends(require_permission("ssl:manage")),
) -> SslInspectResponse:
    return inspect_pem_certificate(payload.pem_certificate)
