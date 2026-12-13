"""Email mailboxes, forwarders, and DNS deliverability endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session as OrmSession

from app.api.deps import AuthContext, get_client_ip, require_permission
from app.db.session import get_db
from app.schemas.phase5 import (
    EmailAccountCreate,
    EmailAccountResponse,
    EmailDnsVerificationResponse,
    EmailForwarderCreate,
    EmailForwarderResponse,
)
from app.services.ssl_email_backup_service import SslEmailBackupService

router = APIRouter(prefix="/email", tags=["Email"])


@router.get("/mailboxes", response_model=list[EmailAccountResponse])
def list_mailboxes(
    ctx: AuthContext = Depends(require_permission("email:manage", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> list[EmailAccountResponse]:
    rows = SslEmailBackupService(db).list_mailboxes(
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
    )
    return [EmailAccountResponse.model_validate(r) for r in rows]


@router.post("/mailboxes", response_model=EmailAccountResponse, status_code=201)
def create_mailbox(
    payload: EmailAccountCreate,
    request: Request,
    ctx: AuthContext = Depends(require_permission("email:manage")),
    db: OrmSession = Depends(get_db),
) -> EmailAccountResponse:
    row = SslEmailBackupService(db).create_mailbox(
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
        actor_user_id=ctx.user.id,
        domain_id=payload.domain_id,
        local_part=payload.local_part,
        password=payload.password,
        quota_mb=payload.quota_mb,
        ip_client=get_client_ip(request),
    )
    return EmailAccountResponse.model_validate(row)


@router.get("/forwarders", response_model=list[EmailForwarderResponse])
def list_forwarders(
    ctx: AuthContext = Depends(require_permission("email:manage", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> list[EmailForwarderResponse]:
    rows = SslEmailBackupService(db).list_forwarders(
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
    )
    return [EmailForwarderResponse.model_validate(r) for r in rows]


@router.post("/forwarders", response_model=EmailForwarderResponse, status_code=201)
def create_forwarder(
    payload: EmailForwarderCreate,
    request: Request,
    ctx: AuthContext = Depends(require_permission("email:manage")),
    db: OrmSession = Depends(get_db),
) -> EmailForwarderResponse:
    row = SslEmailBackupService(db).create_forwarder(
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
        actor_user_id=ctx.user.id,
        domain_id=payload.domain_id,
        source_local_part=payload.source_local_part,
        destination_address=payload.destination_address,
        ip_client=get_client_ip(request),
    )
    return EmailForwarderResponse.model_validate(row)


@router.get("/verify-dns/{domain_id}", response_model=EmailDnsVerificationResponse)
def verify_email_dns(
    domain_id: UUID,
    ctx: AuthContext = Depends(require_permission("email:manage", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> EmailDnsVerificationResponse:
    return SslEmailBackupService(db).verify_email_dns(
        domain_id=domain_id,
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
    )
