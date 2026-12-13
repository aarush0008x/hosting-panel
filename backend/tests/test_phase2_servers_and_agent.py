"""Phase 2 tests: Server registration, agent enrollment, replay protection, metrics, jobs, and isolation."""

import time
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.organization import OrganizationMember
from app.models.rbac import Role


def _promote_to_admin(db: Session, user_id: str) -> None:
    role = db.scalar(select(Role).where(Role.slug == "administrator"))
    assert role is not None
    mem = db.scalar(select(OrganizationMember).where(OrganizationMember.user_id == UUID(user_id)))
    assert mem is not None
    mem.role_id = role.id
    db.commit()


def test_server_enrollment_heartbeat_replay_and_jobs(client: TestClient, db_session: Session) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "srv-admin@example.com",
            "full_name": "Server Admin",
            "password": "StrongPass!2026",
            "organization_name": "Infra Org",
        },
    )
    assert reg.status_code == 201
    csrf = reg.json()["csrf_token"]
    _promote_to_admin(db_session, reg.json()["user"]["id"])

    # Register server
    srv_res = client.post(
        "/api/v1/servers",
        json={"hostname": "node1.example.com", "ip_address": "203.0.113.10", "region": "us-east"},
        headers={"X-CSRF-Token": csrf},
    )
    assert srv_res.status_code == 201
    server_id = srv_res.json()["server"]["id"]
    enroll_token = srv_res.json()["enrollment_token"]

    # Enroll agent
    enroll_res = client.post(
        "/api/v1/agents/enroll",
        json={
            "enrollment_token": enroll_token,
            "hostname": "node1.example.com",
            "agent_version": "0.2.0",
            "os_name": "ubuntu",
            "os_version": "24.04",
            "kernel_version": "6.8.0-generic",
            "architecture": "x86_64",
            "capabilities": [{"capability_key": "distro", "supported": True, "version": "ubuntu:24.04", "details": {}}],
        },
    )
    assert enroll_res.status_code == 200
    cred = enroll_res.json()["agent_credential"]

    # Reusing single-use enrollment token fails
    reuse_enroll = client.post(
        "/api/v1/agents/enroll",
        json={
            "enrollment_token": enroll_token,
            "hostname": "node1.example.com",
            "os_name": "ubuntu",
            "os_version": "24.04",
            "kernel_version": "6.8.0",
            "architecture": "x86_64",
        },
    )
    assert reuse_enroll.status_code == 401

    # Dispatch allowlisted job
    job_res = client.post(
        f"/api/v1/servers/{server_id}/jobs",
        json={"job_type": "validate_nginx", "payload": {}},
        headers={"X-CSRF-Token": csrf},
    )
    assert job_res.status_code == 201
    job_id = job_res.json()["id"]

    # Send replay-protected heartbeat -> picks up queued job
    ts = str(int(time.time()))
    nonce = "nonce-unique-123456"
    hb_payload = {
        "agent_version": "0.2.0",
        "metrics": {
            "cpu_percent": 18.5,
            "ram_used_mb": 2048,
            "ram_total_mb": 8192,
            "disk_used_gb": 22.5,
            "disk_total_gb": 100.0,
            "load_average_1m": 0.42,
            "network_rx_bytes": 10240,
            "network_tx_bytes": 20480,
        },
        "capabilities": [{"capability_key": "service:nginx", "supported": True, "version": "1.24", "details": {}}],
    }
    hb_res = client.post(
        "/api/v1/agents/heartbeat",
        json=hb_payload,
        headers={
            "Authorization": f"Bearer {cred}",
            "X-Agent-Timestamp": ts,
            "X-Agent-Nonce": nonce,
        },
    )
    assert hb_res.status_code == 200
    assert len(hb_res.json()["pending_jobs"]) == 1
    assert hb_res.json()["pending_jobs"][0]["id"] == job_id

    # Replaying identical nonce must be rejected
    replay_res = client.post(
        "/api/v1/agents/heartbeat",
        json=hb_payload,
        headers={
            "Authorization": f"Bearer {cred}",
            "X-Agent-Timestamp": ts,
            "X-Agent-Nonce": nonce,
        },
    )
    assert replay_res.status_code == 401

    # Complete job
    done_res = client.post(
        f"/api/v1/agents/jobs/{job_id}/result",
        json={"status": "completed", "result": {"ok": True}},
        headers={
            "Authorization": f"Bearer {cred}",
            "X-Agent-Timestamp": ts,
            "X-Agent-Nonce": "nonce-unique-999999",
        },
    )
    assert done_res.status_code == 200
    assert done_res.json()["status"] == "completed"

    # Server details reflect real telemetry
    detail = client.get(f"/api/v1/servers/{server_id}")
    assert detail.status_code == 200
    assert detail.json()["server"]["status"] == "online"
    assert detail.json()["latest_metric"]["cpu_percent"] == 18.5
    assert detail.json()["recent_jobs"][0]["status"] == "completed"


def test_server_cross_tenant_isolation(client: TestClient, db_session: Session) -> None:
    reg_a = client.post(
        "/api/v1/auth/register",
        json={"email": "a-srv@example.com", "full_name": "Alice User", "password": "StrongPass!2026", "organization_name": "Org A"},
    )
    csrf_a = reg_a.json()["csrf_token"]
    _promote_to_admin(db_session, reg_a.json()["user"]["id"])
    srv = client.post(
        "/api/v1/servers",
        json={"hostname": "isolated.example.com", "ip_address": "198.51.100.5", "region": "eu"},
        headers={"X-CSRF-Token": csrf_a},
    )
    assert srv.status_code == 201
    srv_id = srv.json()["server"]["id"]
    client.cookies.clear()

    reg_b = client.post(
        "/api/v1/auth/register",
        json={"email": "b-srv@example.com", "full_name": "Bob User", "password": "StrongPass!2026", "organization_name": "Org B"},
    )
    _promote_to_admin(db_session, reg_b.json()["user"]["id"])
    assert client.get(f"/api/v1/servers/{srv_id}").status_code == 403
