"""Tests for PHP INI Editor, Cron Jobs, App/WHMCS Zip Installer, and WHMCS Provisioning."""

import io
from uuid import UUID
import zipfile

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.organization import OrganizationMember
from app.models.rbac import Role


def _set_role(db: Session, user_id: str, slug: str) -> None:
    role = db.scalar(select(Role).where(Role.slug == slug))
    assert role is not None
    mem = db.scalar(select(OrganizationMember).where(OrganizationMember.user_id == UUID(user_id)))
    assert mem is not None
    mem.role_id = role.id
    db.commit()


def test_php_ini_cron_apps_zip_and_whmcs_provisioning(client: TestClient, db_session: Session) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "extras@example.com", "full_name": "Admin User", "password": "StrongPass!2026", "organization_name": "Extras Org"},
    )
    assert reg.status_code == 201
    csrf = reg.json()["csrf_token"]
    _set_role(db_session, reg.json()["user"]["id"], "administrator")
    h = {"X-CSRF-Token": csrf}

    # Provision package -> account -> website
    pkg = client.post("/api/v1/hosting/packages", json={"name": "Standard"}, headers=h).json()
    acc = client.post("/api/v1/hosting/accounts", json={"package_id": pkg["id"], "system_username": "extrauser1"}, headers=h).json()
    site = client.post("/api/v1/hosting/websites", json={"hosting_account_id": acc["id"], "primary_domain": "extras.example.com"}, headers=h).json()
    site_id = site["id"]

    # PHP INI Editor update -> writes real .user.ini
    ini_res = client.put(
        f"/api/v1/php-ini/{site_id}",
        json={
            "php_version": "8.4",
            "directives": {
                "memory_limit": "512M",
                "upload_max_filesize": "128M",
                "post_max_size": "128M",
                "max_execution_time": 120,
                "max_input_time": 120,
                "max_input_vars": 5000,
                "display_errors": "Off",
                "date_timezone": "Asia/Kolkata",
                "session_gc_maxlifetime": 3600,
            },
        },
        headers=h,
    )
    assert ini_res.status_code == 200
    assert "memory_limit = 512M" in ini_res.json()["user_ini_preview"]
    assert client.get(f"/api/v1/files/{site_id}/read?path=.user.ini").status_code == 200

    # Cron job validation (rejects traversal, accepts valid relative script)
    bad_cron = client.post(
        "/api/v1/cron",
        json={"website_id": site_id, "schedule_expr": "*/5 * * * *", "script_path": "../../evil.sh"},
        headers=h,
    )
    assert bad_cron.status_code == 422

    ok_cron = client.post(
        "/api/v1/cron",
        json={"website_id": site_id, "schedule_expr": "*/5 * * * *", "script_path": "crons/cron.php"},
        headers=h,
    )
    assert ok_cron.status_code == 201

    # App Installer: WHMCS preflight scaffold + zip-slip rejection + valid zip extraction
    preflight = client.post(
        "/api/v1/apps/install",
        json={"website_id": site_id, "app_slug": "whmcs_preflight", "install_path": "billing"},
        headers=h,
    )
    assert preflight.status_code == 201
    assert client.get(f"/api/v1/files/{site_id}/read?path=billing/whmcs_preflight.php").status_code == 200

    # Zip-slip attempt rejected
    evil_buf = io.BytesIO()
    with zipfile.ZipFile(evil_buf, "w") as zf:
        zf.writestr("../../outside.php", "<?php echo 1;")
    evil_zip = client.post(
        "/api/v1/apps/install-zip",
        data={"website_id": site_id, "app_slug": "whmcs", "install_path": "billing"},
        files={"file": ("evil.zip", evil_buf.getvalue(), "application/zip")},
        headers=h,
    )
    assert evil_zip.status_code == 403

    # Valid WHMCS zip upload extracted cleanly
    good_buf = io.BytesIO()
    with zipfile.ZipFile(good_buf, "w") as zf:
        zf.writestr("index.php", "<?php echo 'WHMCS Ready';")
    good_zip = client.post(
        "/api/v1/apps/install-zip",
        data={"website_id": site_id, "app_slug": "whmcs", "install_path": "billing"},
        files={"file": ("whmcs.zip", good_buf.getvalue(), "application/zip")},
        headers=h,
    )
    assert good_zip.status_code == 201
    assert "WHMCS Ready" in client.get(f"/api/v1/files/{site_id}/read?path=billing/index.php").json()["content"]

    # WHMCS Server Provisioning Integration
    cfg = client.post(
        "/api/v1/whmcs/config?rotate_token=true",
        json={"whmcs_url": "https://billing.example.com", "whmcs_identifier": "whmcs-prod"},
        headers=h,
    )
    assert cfg.status_code == 200
    whmcs_token = cfg.json()["new_api_token"]
    assert whmcs_token and whmcs_token.startswith("whmcs_")

    # Invalid token rejected
    assert client.post("/api/v1/whmcs/provision", json={"action": "test_connection"}, headers={"X-WHMCS-Token": "bad"}).status_code == 401

    # Valid token tests connection, creates account, suspends, unsuspends, terminates
    wh = {"X-WHMCS-Token": whmcs_token}
    assert client.post("/api/v1/whmcs/provision", json={"action": "test_connection"}, headers=wh).status_code == 200
    assert (
        client.post(
            "/api/v1/whmcs/provision",
            json={
                "action": "create_account",
                "system_username": "whmcsuser1",
                "domain": "client1.example.com",
                "package_name": "Standard",
                "customer_email": "client1@example.com",
            },
            headers=wh,
        ).status_code
        == 200
    )
    assert client.post("/api/v1/whmcs/provision", json={"action": "suspend_account", "system_username": "whmcsuser1"}, headers=wh).status_code == 200
    assert client.post("/api/v1/whmcs/provision", json={"action": "unsuspend_account", "system_username": "whmcsuser1"}, headers=wh).status_code == 200
    assert client.post("/api/v1/whmcs/provision", json={"action": "terminate_account", "system_username": "whmcsuser1"}, headers=wh).status_code == 200

    # Module download returns PHP code
    mod = client.get("/api/v1/whmcs/module-download")
    assert mod.status_code == 200
    assert "hostingpanel_CreateAccount" in mod.text
