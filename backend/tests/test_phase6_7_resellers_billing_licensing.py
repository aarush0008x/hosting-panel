"""Phase 6-7 tests: Resellers, Customer quotas, Support, Billing, Stripe webhook verification, and Ed25519 Licensing."""

import hashlib
import hmac
import json
import time
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.organization import OrganizationMember
from app.models.rbac import Role


def _set_role(db: Session, user_id: str, slug: str) -> None:
    role = db.scalar(select(Role).where(Role.slug == slug))
    assert role is not None
    mem = db.scalar(select(OrganizationMember).where(OrganizationMember.user_id == UUID(user_id)))
    assert mem is not None
    mem.role_id = role.id
    db.commit()


def test_reseller_quotas_billing_webhooks_and_ed25519_licensing(client: TestClient, db_session: Session) -> None:
    # Bootstrap Platform Owner
    owner = client.post(
        "/api/v1/auth/register",
        json={"email": "owner@example.com", "full_name": "Owner", "password": "StrongPass!2026", "organization_name": "Platform"},
    )
    assert owner.status_code == 201
    owner_csrf = owner.json()["csrf_token"]
    owner_org_id = owner.json()["active_organization"]["id"]
    _set_role(db_session, owner.json()["user"]["id"], "platform_owner")
    oh = {"X-CSRF-Token": owner_csrf}

    # Create Billing Plan + Discount
    plan = client.post(
        "/api/v1/billing/plans",
        json={"code": "pro-monthly", "name": "Pro Monthly", "billing_cycle": "monthly", "price_amount": 50.0, "max_servers": 5},
        headers=oh,
    )
    assert plan.status_code == 201
    assert client.post("/api/v1/billing/discounts", json={"code": "LAUNCH20", "percent_off": 20}, headers=oh).status_code == 201

    # Subscribe with discount
    sub = client.post(
        "/api/v1/billing/subscriptions",
        json={"plan_code": "pro-monthly", "discount_code": "LAUNCH20"},
        headers=oh,
    )
    assert sub.status_code == 201
    invoice_id = sub.json()["invoice"]["id"]
    assert float(sub.json()["invoice"]["total_amount"]) == 40.0

    # Verify Stripe webhook signature check (rejects tampered, accepts valid HMAC-SHA256)
    event_bytes = json.dumps(
        {
            "id": "evt_test_1",
            "type": "invoice.paid",
            "data": {"object": {"payment_intent": "pi_test_123", "metadata": {"invoice_id": invoice_id}}},
        }
    ).encode("utf-8")
    assert client.post("/api/v1/payments/webhooks/stripe", content=event_bytes, headers={"stripe-signature": "t=1,v1=bad"}).status_code == 401

    ts = int(time.time())
    secret = get_settings().STRIPE_WEBHOOK_SECRET.encode("utf-8")
    sig = hmac.new(secret, f"{ts}.".encode("utf-8") + event_bytes, hashlib.sha256).hexdigest()
    ok_hook = client.post(
        "/api/v1/payments/webhooks/stripe",
        content=event_bytes,
        headers={"stripe-signature": f"t={ts},v1={sig}"},
    )
    assert ok_hook.status_code == 200
    assert client.get("/api/v1/billing/invoices").json()[0]["status"] == "paid"

    # Ed25519 Licensing: issue, validate, activate within server limit, exceed limit, revoke
    pub_res = client.get("/api/v1/licenses/public-key")
    assert pub_res.status_code == 200
    assert "BEGIN PUBLIC KEY" in pub_res.json()["public_key_pem"]

    lic = client.post(
        "/api/v1/licenses",
        json={"organization_id": owner_org_id, "tier": "pro", "max_servers": 1, "valid_days": 30, "entitlements": {"sso": True}},
        headers=oh,
    )
    assert lic.status_code == 201
    lic_id = lic.json()["id"]
    lic_key = lic.json()["license_key_id"]

    val = client.post("/api/v1/licenses/validate", json={"license_key_id": lic_key})
    assert val.status_code == 200
    assert val.json()["valid"] is True
    assert val.json()["signature_verified"] is True

    act1 = client.post(
        "/api/v1/licenses/activate",
        json={"license_key_id": lic_key, "server_fingerprint": "fp-server-01", "hostname": "s1.example.com"},
    )
    assert act1.status_code == 200

    # Exceed max_servers=1 -> 403
    act2 = client.post(
        "/api/v1/licenses/activate",
        json={"license_key_id": lic_key, "server_fingerprint": "fp-server-02", "hostname": "s2.example.com"},
    )
    assert act2.status_code == 403

    # Revoke license -> validation fails
    assert client.post(f"/api/v1/licenses/{lic_id}/revoke", headers=oh).status_code == 200
    val_after = client.post("/api/v1/licenses/validate", json={"license_key_id": lic_key})
    assert val_after.json()["valid"] is False
    assert val_after.json()["is_revoked"] is True

    # Reseller with max_customers=1 enforces allocation quota
    reseller_res = client.post(
        "/api/v1/resellers",
        json={
            "full_name": "Reseller One",
            "organization_name": "Reseller Co",
            "email": "reseller@example.com",
            "password": "StrongPass!2026",
            "max_customers": 1,
        },
        headers=oh,
    )
    assert reseller_res.status_code == 201
    client.cookies.clear()

    login_r = client.post("/api/v1/auth/login", json={"email": "reseller@example.com", "password": "StrongPass!2026"})
    assert login_r.status_code == 200
    rh = {"X-CSRF-Token": login_r.json()["csrf_token"]}

    c1 = client.post(
        "/api/v1/customers",
        json={"full_name": "Cust 1", "contact_email": "c1@example.com", "password": "StrongPass!2026"},
        headers=rh,
    )
    assert c1.status_code == 201

    c2 = client.post(
        "/api/v1/customers",
        json={"full_name": "Cust 2", "contact_email": "c2@example.com", "password": "StrongPass!2026"},
        headers=rh,
    )
    assert c2.status_code == 403
