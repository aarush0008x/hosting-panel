"""Payment provider status and cryptographically verified webhook endpoints."""

import json

from fastapi import APIRouter, Depends, Header, Request
from sqlalchemy.orm import Session as OrmSession

from app.api.deps import AuthContext, require_permission
from app.core.config import get_settings
from app.core.exceptions import AppException, AuthenticationError
from app.db.session import get_db
from app.integrations.payments import StripeWebhookProvider
from app.schemas.phase6_7 import PaymentGatewayStatusResponse
from app.services.commercial_service import CommercialService

router = APIRouter(prefix="/payments", tags=["Payments"])


@router.get("/gateway-status", response_model=PaymentGatewayStatusResponse)
def get_gateway_status(
    _ctx: AuthContext = Depends(require_permission("billing:read", enforce_csrf=False)),
) -> PaymentGatewayStatusResponse:
    settings = get_settings()
    provider = StripeWebhookProvider(settings.STRIPE_SECRET_KEY, settings.STRIPE_WEBHOOK_SECRET)
    return PaymentGatewayStatusResponse(
        provider=provider.name,
        configured=provider.is_configured(),
        webhook_configured=bool(settings.STRIPE_WEBHOOK_SECRET.strip()),
        tax_rate_percent=settings.DEFAULT_TAX_RATE_PERCENT,
    )


@router.post("/webhooks/stripe")
async def stripe_webhook(
    request: Request,
    stripe_signature: str | None = Header(default=None),
    db: OrmSession = Depends(get_db),
) -> dict[str, str]:
    settings = get_settings()
    if not settings.STRIPE_WEBHOOK_SECRET.strip():
        raise AppException("Stripe webhook secret is not configured", status_code=503, code="gateway_unconfigured")

    raw_body = await request.body()
    provider = StripeWebhookProvider(settings.STRIPE_SECRET_KEY, settings.STRIPE_WEBHOOK_SECRET)
    if not provider.verify_webhook_signature(raw_body, stripe_signature):
        raise AuthenticationError("Invalid webhook signature", code="invalid_webhook_signature")

    try:
        event = json.loads(raw_body.decode("utf-8"))
    except ValueError as exc:
        raise AppException("Malformed webhook JSON payload", status_code=400, code="invalid_json") from exc

    data_obj = event.get("data", {}).get("object", {})
    return CommercialService(db).process_payment_webhook_event(
        event_type=str(event.get("type", "")),
        invoice_id=data_obj.get("metadata", {}).get("invoice_id"),
        provider_ref=data_obj.get("payment_intent") or event.get("id"),
    )
