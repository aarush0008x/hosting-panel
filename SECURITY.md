# Security Architecture & Controls

## 1. Credential Storage & Authentication
- **Password Hashing**: Argon2id (`argon2-cffi`, `time_cost=3`, `memory_cost=65536`, `parallelism=2`) with automatic rehash detection.
- **Session Cookies**:
  - `panel_access_token`: Short-lived JWT (default 15 minutes), `HttpOnly`, `SameSite=Lax` (configurable), `Secure` in production.
  - `panel_refresh_token`: Opaque CSPRNG token (48 bytes), `HttpOnly`, stored as a SHA-256 hash in the `sessions` table.
  - Refresh tokens rotate on every `/api/v1/auth/refresh` call. Reuse of a previously rotated/revoked refresh token immediately revokes all active sessions for the user and writes an `auth.refresh_reuse_detected` audit log.
- **No Browser Token Storage**: Tokens are never stored in `localStorage` or `sessionStorage`.

## 2. CSRF & Brute-Force Protection
- **CSRF**: Double-submit cookie pattern. State-changing requests (`POST`, `PUT`, `PATCH`, `DELETE`) on authenticated routes require `X-CSRF-Token` matching the `panel_csrf_token` cookie via constant-time comparison (`hmac.compare_digest`).
- **Brute-Force Lockout**: Failed login attempts increment `failed_login_attempts`; reaching `LOGIN_MAX_ATTEMPTS` (default 5) locks the account for `LOGIN_LOCKOUT_MINUTES` (default 15).
- **Rate Limiting**: Per-IP sliding-window rate limits on `/api/v1/*` and stricter limits on authentication endpoints.

## 3. Multi-Factor Authentication (TOTP)
- TOTP secrets are generated with `pyotp` and encrypted at rest using Fernet key derivation from `SECRET_KEY` before storage in `users.mfa_secret_encrypted`.

## 4. Multi-Tenant Isolation & RBAC
- Every tenant-scoped endpoint reads `organization_id` exclusively from the authenticated session context (`AuthContext`), never trusting client-supplied tenant claims without membership verification.
- Cross-organization requests (e.g. `/api/v1/organizations/{other_id}` or `/api/v1/auth/switch-organization`) fail with `403` / `401`.
- Non-`platform_owner` roles cannot assign `platform_owner` or grant `platform:manage` / `licensing:manage` permissions in custom roles.

## 5. Logging & Secret Hygiene
- `structlog` redacts fields matching `password`, `secret`, `token`, `authorization`, `cookie`, and `totp_code`.
- Never commit `.env` files, private signing keys, or production secrets to version control.
