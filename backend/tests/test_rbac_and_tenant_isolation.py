"""Multi-tenant organization isolation and RBAC authorization tests."""

from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.organization import OrganizationMember
from app.models.rbac import Role


def test_tenant_isolation_between_organizations(client: TestClient) -> None:
    # Register Org A
    reg_a = client.post(
        "/api/v1/auth/register",
        json={
            "email": "owner-a@example.com",
            "full_name": "Owner A",
            "password": "StrongPass!2026",
            "organization_name": "Org Alpha",
        },
    )
    assert reg_a.status_code == 201
    org_a_id = reg_a.json()["active_organization"]["id"]
    user_a_id = reg_a.json()["user"]["id"]
    client.cookies.clear()

    # Register Org B
    reg_b = client.post(
        "/api/v1/auth/register",
        json={
            "email": "owner-b@example.com",
            "full_name": "Owner B",
            "password": "StrongPass!2026",
            "organization_name": "Org Beta",
        },
    )
    assert reg_b.status_code == 201
    org_b_id = reg_b.json()["active_organization"]["id"]
    assert org_a_id != org_b_id

    # Org B cannot fetch Org A details
    cross_org = client.get(f"/api/v1/organizations/{org_a_id}")
    assert cross_org.status_code == 403

    # Org B cannot switch to Org A
    csrf_b = reg_b.json()["csrf_token"]
    switch_res = client.post(
        "/api/v1/auth/switch-organization",
        json={"organization_id": org_a_id},
        headers={"X-CSRF-Token": csrf_b},
    )
    assert switch_res.status_code == 401

    # Org B's audit logs must NEVER contain Org A events
    audit_b = client.get("/api/v1/audit")
    assert audit_b.status_code == 200
    for item in audit_b.json()["items"]:
        assert item["organization_id"] == org_b_id
        assert item["actor_user_id"] != user_a_id


def test_rbac_permissions_and_privilege_escalation_blocked(client: TestClient, db_session: Session) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "cust@example.com",
            "full_name": "Customer User",
            "password": "StrongPass!2026",
            "organization_name": "Customer Co",
        },
    )
    assert reg.status_code == 201
    csrf = reg.json()["csrf_token"]
    user_id = UUID(reg.json()["user"]["id"])

    # Customer role cannot invite/add organization members
    add_denied = client.post(
        "/api/v1/organizations/current/members",
        json={
            "email": "staff@example.com",
            "full_name": "Staff User",
            "password": "StrongPass!2026",
            "role_slug": "staff",
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert add_denied.status_code == 403

    # Elevate user to administrator in DB to test administrator restrictions
    admin_role = db_session.scalar(select(Role).where(Role.slug == "administrator"))
    assert admin_role is not None
    membership = db_session.scalar(select(OrganizationMember).where(OrganizationMember.user_id == user_id))
    assert membership is not None
    membership.role_id = admin_role.id
    db_session.commit()

    # Administrator can add a staff member
    add_ok = client.post(
        "/api/v1/organizations/current/members",
        json={
            "email": "staff@example.com",
            "full_name": "Staff User",
            "password": "StrongPass!2026",
            "role_slug": "staff",
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert add_ok.status_code == 201
    assert add_ok.json()["role_slug"] == "staff"

    # Administrator CANNOT escalate someone to platform_owner
    esc_denied = client.post(
        "/api/v1/organizations/current/members",
        json={
            "email": "evil@example.com",
            "full_name": "Evil User",
            "password": "StrongPass!2026",
            "role_slug": "platform_owner",
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert esc_denied.status_code == 403
