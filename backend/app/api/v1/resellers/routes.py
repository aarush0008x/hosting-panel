"""Customer and Reseller management endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session as OrmSession

from app.api.deps import AuthContext, get_client_ip, require_permission
from app.core.exceptions import AuthorizationError
from app.db.session import get_db
from app.schemas.phase6_7 import (
    CustomerCreate,
    CustomerResponse,
    CustomerStatusUpdate,
    ResellerCreate,
    ResellerResponse,
    ResellerUpdate,
)
from app.services.commercial_service import CommercialService

router = APIRouter(tags=["Customers & Resellers"])


@router.get("/customers", response_model=list[CustomerResponse])
def list_customers(
    ctx: AuthContext = Depends(require_permission("customers:manage", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> list[CustomerResponse]:
    is_admin = "platform:manage" in ctx.permissions or ctx.role_slug in ("platform_owner", "administrator")
    rows = CommercialService(db).list_customers(
        organization_id=ctx.organization.id,
        is_admin_or_platform=is_admin,
    )
    return [CustomerResponse.model_validate(r) for r in rows]


@router.post("/customers", response_model=CustomerResponse, status_code=201)
def create_customer(
    payload: CustomerCreate,
    request: Request,
    ctx: AuthContext = Depends(require_permission("customers:manage")),
    db: OrmSession = Depends(get_db),
) -> CustomerResponse:
    cust = CommercialService(db).create_customer(
        actor_org_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        full_name=payload.full_name,
        company_name=payload.company_name,
        contact_email=payload.contact_email,
        password=payload.password,
        ip_client=get_client_ip(request),
    )
    return CustomerResponse.model_validate(cust)


@router.patch("/customers/{customer_id}/status", response_model=CustomerResponse)
def update_customer_status(
    customer_id: UUID,
    payload: CustomerStatusUpdate,
    request: Request,
    ctx: AuthContext = Depends(require_permission("customers:manage")),
    db: OrmSession = Depends(get_db),
) -> CustomerResponse:
    is_admin = "platform:manage" in ctx.permissions or ctx.role_slug in ("platform_owner", "administrator")
    cust = CommercialService(db).update_customer_status(
        customer_id=customer_id,
        actor_org_id=ctx.organization.id,
        is_admin_or_platform=is_admin,
        actor_user_id=ctx.user.id,
        status=payload.status,
        ip_client=get_client_ip(request),
    )
    return CustomerResponse.model_validate(cust)


@router.get("/resellers", response_model=list[ResellerResponse])
def list_resellers(
    _ctx: AuthContext = Depends(require_permission("resellers:manage", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> list[ResellerResponse]:
    rows = CommercialService(db).list_resellers()
    out: list[ResellerResponse] = []
    for reseller, allocated in rows:
        item = ResellerResponse.model_validate(reseller)
        item.allocated_customers = allocated
        out.append(item)
    return out


@router.post("/resellers", response_model=ResellerResponse, status_code=201)
def create_reseller(
    payload: ResellerCreate,
    request: Request,
    ctx: AuthContext = Depends(require_permission("resellers:manage")),
    db: OrmSession = Depends(get_db),
) -> ResellerResponse:
    reseller = CommercialService(db).create_reseller(
        actor_user_id=ctx.user.id,
        full_name=payload.full_name,
        organization_name=payload.organization_name,
        email=payload.email,
        password=payload.password,
        max_customers=payload.max_customers,
        max_disk_gb=payload.max_disk_gb,
        max_bandwidth_gb=payload.max_bandwidth_gb,
        ip_client=get_client_ip(request),
    )
    out = ResellerResponse.model_validate(reseller)
    out.allocated_customers = 0
    return out


@router.patch("/resellers/{reseller_id}", response_model=ResellerResponse)
def update_reseller(
    reseller_id: UUID,
    payload: ResellerUpdate,
    ctx: AuthContext = Depends(require_permission("resellers:manage")),
    db: OrmSession = Depends(get_db),
) -> ResellerResponse:
    from sqlalchemy import select
    from app.models.hosting import Reseller

    if "resellers:manage" not in ctx.permissions and "platform:manage" not in ctx.permissions:
        raise AuthorizationError()
    res = db.scalar(select(Reseller).where(Reseller.id == reseller_id, Reseller.deleted_at.is_(None)))
    if res is None:
        from app.core.exceptions import NotFoundError
        raise NotFoundError("Reseller not found")
    if payload.max_customers is not None:
        res.max_customers = payload.max_customers
    if payload.max_disk_gb is not None:
        res.max_disk_gb = payload.max_disk_gb
    if payload.max_bandwidth_gb is not None:
        res.max_bandwidth_gb = payload.max_bandwidth_gb
    if payload.status is not None:
        res.status = payload.status
    db.commit()
    db.refresh(res)
    return ResellerResponse.model_validate(res)
