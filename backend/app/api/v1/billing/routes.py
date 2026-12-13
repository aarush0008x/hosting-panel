"""Billing plans, discounts, subscriptions, invoices, and refunds endpoints."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session as OrmSession

from app.api.deps import AuthContext, get_client_ip, require_permission
from app.db.session import get_db
from app.schemas.phase6_7 import (
    BillingPlanCreate,
    BillingPlanResponse,
    DiscountCodeCreate,
    DiscountCodeResponse,
    InvoiceResponse,
    PaymentResponse,
    RefundCreate,
    RefundResponse,
    SubscriptionCreate,
    SubscriptionResponse,
)
from app.services.commercial_service import CommercialService

router = APIRouter(prefix="/billing", tags=["Billing"])


@router.get("/plans", response_model=list[BillingPlanResponse])
def list_plans(
    _ctx: AuthContext = Depends(require_permission("billing:read", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> list[BillingPlanResponse]:
    return [BillingPlanResponse.model_validate(p) for p in CommercialService(db).list_plans()]


@router.post("/plans", response_model=BillingPlanResponse, status_code=201)
def create_plan(
    payload: BillingPlanCreate,
    request: Request,
    ctx: AuthContext = Depends(require_permission("billing:manage")),
    db: OrmSession = Depends(get_db),
) -> BillingPlanResponse:
    plan = CommercialService(db).create_plan(
        actor_user_id=ctx.user.id,
        data=payload.model_dump(),
        ip_client=get_client_ip(request),
    )
    return BillingPlanResponse.model_validate(plan)


@router.post("/discounts", response_model=DiscountCodeResponse, status_code=201)
def create_discount(
    payload: DiscountCodeCreate,
    _ctx: AuthContext = Depends(require_permission("billing:manage")),
    db: OrmSession = Depends(get_db),
) -> DiscountCodeResponse:
    disc = CommercialService(db).create_discount(
        code=payload.code,
        percent_off=payload.percent_off,
        max_redemptions=payload.max_redemptions,
    )
    return DiscountCodeResponse.model_validate(disc)


@router.get("/subscriptions", response_model=list[SubscriptionResponse])
def list_subscriptions(
    ctx: AuthContext = Depends(require_permission("billing:read", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> list[SubscriptionResponse]:
    rows = CommercialService(db).list_subscriptions(
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
    )
    return [SubscriptionResponse.model_validate(r) for r in rows]


@router.post("/subscriptions", status_code=201)
def create_subscription(
    payload: SubscriptionCreate,
    request: Request,
    ctx: AuthContext = Depends(require_permission("billing:read")),
    db: OrmSession = Depends(get_db),
) -> dict:
    sub, inv = CommercialService(db).subscribe(
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        plan_code=payload.plan_code,
        discount_code=payload.discount_code,
        ip_client=get_client_ip(request),
    )
    return {
        "subscription": SubscriptionResponse.model_validate(sub),
        "invoice": InvoiceResponse.model_validate(inv),
    }


@router.get("/invoices", response_model=list[InvoiceResponse])
def list_invoices(
    ctx: AuthContext = Depends(require_permission("billing:read", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> list[InvoiceResponse]:
    rows = CommercialService(db).list_invoices(
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
    )
    return [InvoiceResponse.model_validate(r) for r in rows]


@router.get("/payments", response_model=list[PaymentResponse])
def list_payments(
    ctx: AuthContext = Depends(require_permission("billing:read", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> list[PaymentResponse]:
    rows = CommercialService(db).list_payments(
        organization_id=ctx.organization.id,
        is_platform="platform:manage" in ctx.permissions,
    )
    return [PaymentResponse.model_validate(r) for r in rows]


@router.post("/refunds", response_model=RefundResponse, status_code=201)
def record_refund(
    payload: RefundCreate,
    request: Request,
    ctx: AuthContext = Depends(require_permission("billing:manage")),
    db: OrmSession = Depends(get_db),
) -> RefundResponse:
    ref = CommercialService(db).record_refund(
        actor_user_id=ctx.user.id,
        payment_id=payload.payment_id,
        amount=payload.amount,
        reason=payload.reason,
        ip_client=get_client_ip(request),
    )
    return RefundResponse.model_validate(ref)
