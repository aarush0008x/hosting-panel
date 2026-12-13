"""Phase 3-5 tests: Hosting, File Manager traversal defense, DB, DNS, SSL, Email, and Backups."""

from datetime import datetime, timedelta, timezone

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from fastapi.testclient import TestClient


def _generate_self_signed_pem(domain: str) -> str:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, domain)])
    now = datetime.now(timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=90))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName(domain)]), critical=False)
        .sign(key, hashes.SHA256())
    )
    return cert.public_bytes(serialization.Encoding.PEM).decode("utf-8")


def test_hosting_files_db_dns_ssl_email_and_backups(client: TestClient) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "host@example.com",
            "full_name": "Host User",
            "password": "StrongPass!2026",
            "organization_name": "Host Org",
        },
    )
    assert reg.status_code == 201
    csrf = reg.json()["csrf_token"]
    h = {"X-CSRF-Token": csrf}

    # Package -> Hosting Account -> Website
    pkg = client.post("/api/v1/hosting/packages", json={"name": "Starter"}, headers=h)
    assert pkg.status_code == 201
    acc = client.post(
        "/api/v1/hosting/accounts",
        json={"package_id": pkg.json()["id"], "system_username": "hostuser1"},
        headers=h,
    )
    assert acc.status_code == 201
    acc_id = acc.json()["id"]

    site = client.post(
        "/api/v1/hosting/websites",
        json={"hosting_account_id": acc_id, "primary_domain": "example.org", "php_version": "8.3"},
        headers=h,
    )
    assert site.status_code == 201
    site_id = site.json()["id"]
    assert "php8.3-fpm.sock" in site.json()["nginx_vhost_preview"]

    # File Manager write, read, and directory traversal rejection
    assert client.post(
        f"/api/v1/files/{site_id}/write",
        json={"path": "app.txt", "content": "hello-panel"},
        headers=h,
    ).status_code == 200
    assert client.get(f"/api/v1/files/{site_id}/read?path=app.txt").json()["content"] == "hello-panel"

    traversal = client.get(f"/api/v1/files/{site_id}/read?path=../../etc/passwd")
    assert traversal.status_code == 403

    # Database & DB User
    db_res = client.post(
        "/api/v1/databases",
        json={"hosting_account_id": acc_id, "name": "app_prod", "engine": "mariadb"},
        headers=h,
    )
    assert db_res.status_code == 201
    db_user = client.post(
        "/api/v1/databases/users",
        json={"database_id": db_res.json()["id"], "username": "app_u1", "password": "StrongDbPass!2026"},
        headers=h,
    )
    assert db_user.status_code == 201

    # DNS Zone & Records + Validation
    zone = client.post("/api/v1/dns/zones", json={"zone_name": "example.org"}, headers=h)
    assert zone.status_code == 201
    zone_id = zone.json()["id"]

    bad_a = client.post(
        f"/api/v1/dns/zones/{zone_id}/records",
        json={"record_type": "A", "name": "@", "content": "not-an-ip"},
        headers=h,
    )
    assert bad_a.status_code == 422

    assert client.post(
        f"/api/v1/dns/zones/{zone_id}/records",
        json={"record_type": "A", "name": "@", "content": "203.0.113.50"},
        headers=h,
    ).status_code == 201
    assert client.post(
        f"/api/v1/dns/zones/{zone_id}/records",
        json={"record_type": "MX", "name": "@", "content": "mail.example.org", "priority": 10},
        headers=h,
    ).status_code == 201
    assert client.post(
        f"/api/v1/dns/zones/{zone_id}/records",
        json={"record_type": "TXT", "name": "@", "content": "v=spf1 mx -all"},
        headers=h,
    ).status_code == 201
    assert "$ORIGIN example.org." in client.get(f"/api/v1/dns/zones/{zone_id}/export").text

    # Domain lookup & SSL + PEM Inspect + Email Deliverability Check
    domains = client.get("/api/v1/domains").json()
    dom_id = domains[0]["id"]
    ssl_req = client.post("/api/v1/ssl/certificates", json={"domain_id": dom_id}, headers=h)
    assert ssl_req.status_code == 201

    pem = _generate_self_signed_pem("example.org")
    inspect = client.post("/api/v1/ssl/inspect", json={"pem_certificate": pem}, headers=h)
    assert inspect.status_code == 200
    assert "example.org" in inspect.json()["san_domains"]

    mbox = client.post(
        "/api/v1/email/mailboxes",
        json={"domain_id": dom_id, "local_part": "info", "password": "MailPass!2026"},
        headers=h,
    )
    assert mbox.status_code == 201
    assert mbox.json()["address"] == "info@example.org"

    dns_check = client.get(f"/api/v1/email/verify-dns/{dom_id}")
    assert dns_check.status_code == 200
    assert dns_check.json()["has_mx"] is True
    assert dns_check.json()["has_spf"] is True

    # Real Tar.gz Backup -> Delete file -> Restore -> Verify file restored
    bkp = client.post("/api/v1/backups", json={"hosting_account_id": acc_id, "backup_type": "full"}, headers=h)
    assert bkp.status_code == 201
    assert bkp.json()["size_bytes"] > 0
    assert bkp.json()["checksum_sha256"]

    assert client.delete(f"/api/v1/files/{site_id}/entry?path=app.txt", headers=h).status_code == 200
    assert client.get(f"/api/v1/files/{site_id}/read?path=app.txt").status_code == 404

    restore = client.post(f"/api/v1/backups/{bkp.json()['id']}/restore", headers=h)
    assert restore.status_code == 200
    assert client.get(f"/api/v1/files/{site_id}/read?path=app.txt").json()["content"] == "hello-panel"
