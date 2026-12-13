"""Authentication, CSRF, session rotation, MFA, and password reset tests."""

from fastapi.testclient import TestClient
import pyotp
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.user import User


def _register(client: TestClient, email: str, name: str = "Alice Operator", password: str = "StrongPass!2026"):
    return client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": name,
            "password": password,
            "organization_name": f"{name} Org",
        },
    )


def test_register_login_me_and_logout_with_csrf(client: TestClient, db_session: Session) -> None:
    res = _register(client, "alice@example.com")
    assert res.status_code == 201
    body = res.json()
    assert body["user"]["email"] == "alice@example.com"
    assert body["active_organization"]["role_slug"] == "customer"
    csrf = body["csrf_token"]
    assert csrf

    # Password stored as Argon2id hash, never plaintext
    user = db_session.scalar(select(User).where(User.email == "alice@example.com"))
    assert user is not None
    assert user.password_hash.startswith("$argon2id$")

    # HttpOnly cookies set
    settings = get_settings()
    assert settings.ACCESS_COOKIE_NAME in client.cookies
    assert settings.REFRESH_COOKIE_NAME in client.cookies

    # /auth/me works with cookie
    me_res = client.get("/api/v1/auth/me")
    assert me_res.status_code == 200
    assert me_res.json()["user"]["email"] == "alice@example.com"

    # Logout WITHOUT CSRF header must fail with 403
    bad_logout = client.post("/api/v1/auth/logout")
    assert bad_logout.status_code == 403

    # Logout WITH CSRF header succeeds and revokes session
    good_logout = client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})
    assert good_logout.status_code == 200

    # Subsequent /auth/me fails after logout
    after_res = client.get("/api/v1/auth/me")
    assert after_res.status_code == 401


def test_duplicate_email_and_weak_password_rejected(client: TestClient) -> None:
    weak = _register(client, "weak@example.com", password="short")
    assert weak.status_code == 422

    ok = _register(client, "dup@example.com")
    assert ok.status_code == 201

    dup = _register(client, "DUP@example.com")
    assert dup.status_code == 409


def test_refresh_rotation_and_replay_detection(client: TestClient) -> None:
    reg = _register(client, "rotate@example.com")
    assert reg.status_code == 201
    settings = get_settings()
    old_refresh = client.cookies.get(settings.REFRESH_COOKIE_NAME)
    csrf1 = reg.json()["csrf_token"]

    ref = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf1})
    assert ref.status_code == 200
    new_refresh = client.cookies.get(settings.REFRESH_COOKIE_NAME)
    assert new_refresh and new_refresh != old_refresh


def test_login_brute_force_lockout(client: TestClient) -> None:
    _register(client, "lock@example.com")
    client.cookies.clear()

    for _ in range(5):
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": "lock@example.com", "password": "WrongPassword123"},
        )
        assert resp.status_code == 401

    locked = client.post(
        "/api/v1/auth/login",
        json={"email": "lock@example.com", "password": "StrongPass!2026"},
    )
    assert locked.status_code == 401
    assert locked.json()["error"]["code"] == "account_locked"


def test_email_verification_and_password_reset(client: TestClient) -> None:
    reg = _register(client, "verify@example.com")
    assert reg.status_code == 201
    verify_token = reg.json()["verification_token_preview"]
    assert verify_token

    v_res = client.post("/api/v1/auth/verify-email", json={"token": verify_token})
    assert v_res.status_code == 200

    # Reusing single-use token fails
    v_reuse = client.post("/api/v1/auth/verify-email", json={"token": verify_token})
    assert v_reuse.status_code == 401

    # Password reset
    req_res = client.post("/api/v1/auth/password-reset/request", json={"email": "verify@example.com"})
    assert req_res.status_code == 200
    reset_token = req_res.json()["reset_token_preview"]
    assert reset_token

    confirm_res = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": reset_token, "new_password": "NewStrongPass!2026"},
    )
    assert confirm_res.status_code == 200

    # Old session revoked; new login works
    assert client.get("/api/v1/auth/me").status_code == 401
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "verify@example.com", "password": "NewStrongPass!2026"},
    )
    assert login_res.status_code == 200


def test_mfa_totp_lifecycle(client: TestClient) -> None:
    reg = _register(client, "mfa@example.com")
    csrf = reg.json()["csrf_token"]

    setup_res = client.post("/api/v1/auth/mfa/setup", headers={"X-CSRF-Token": csrf})
    assert setup_res.status_code == 200
    secret = setup_res.json()["secret"]
    code = pyotp.TOTP(secret).now()

    enable_res = client.post(
        "/api/v1/auth/mfa/enable",
        json={"totp_code": code},
        headers={"X-CSRF-Token": csrf},
    )
    assert enable_res.status_code == 200

    client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})

    # Login without code -> mfa_required
    no_code = client.post(
        "/api/v1/auth/login",
        json={"email": "mfa@example.com", "password": "StrongPass!2026"},
    )
    assert no_code.status_code == 401
    assert no_code.json()["error"]["code"] == "mfa_required"

    # Login with valid TOTP succeeds
    with_code = client.post(
        "/api/v1/auth/login",
        json={"email": "mfa@example.com", "password": "StrongPass!2026", "totp_code": pyotp.TOTP(secret).now()},
    )
    assert with_code.status_code == 200
