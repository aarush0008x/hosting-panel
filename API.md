# API Reference (v1)

Interactive OpenAPI documentation is served at `/api/v1/docs` and `/api/v1/openapi.json`.
All authenticated state-changing endpoints (`POST`, `PATCH`, `PUT`, `DELETE`) require `X-CSRF-Token` matching the `panel_csrf_token` cookie.

## Health & Configuration
- `GET /api/v1/health` — Basic liveness check + configured product name/version.
- `GET /api/v1/ready` — Verifies database connectivity (`SELECT 1`).
- `GET /api/v1/platform/config` — Public branding & non-sensitive metadata.
- `GET /metrics` — Prometheus metrics scrape endpoint.

## Authentication (`/api/v1/auth`)
- `POST /api/v1/auth/register` — Register user, create isolated organization, issue HttpOnly session cookies.
- `POST /api/v1/auth/login` — Authenticate with email/password (and optional `totp_code` when MFA enabled).
- `POST /api/v1/auth/refresh` — Rotate refresh token & issue fresh access cookie (CSRF required).
- `POST /api/v1/auth/logout` — Revoke active session in DB and clear cookies (CSRF required).
- `GET /api/v1/auth/me` — Current user, active organization, memberships, and CSRF token.
- `POST /api/v1/auth/switch-organization` — Switch active tenant context for verified member.
- `GET /api/v1/auth/sessions` — List active & historical sessions for current user.
- `DELETE /api/v1/auth/sessions/{session_id}` — Revoke a specific session.
- `POST /api/v1/auth/verify-email` — Consume single-use email verification token.
- `POST /api/v1/auth/password-reset/request` — Issue password reset token (non-enumerating).
- `POST /api/v1/auth/password-reset/confirm` — Reset password and revoke active sessions.
- `POST /api/v1/auth/mfa/setup` — Generate encrypted TOTP secret and provisioning URI.
- `POST /api/v1/auth/mfa/enable` — Verify 6-digit TOTP code and enable MFA.
- `POST /api/v1/auth/mfa/disable` — Verify password + TOTP code and disable MFA.

## Users (`/api/v1/users`)
- `GET /api/v1/users/me` — Read own profile.
- `PATCH /api/v1/users/me` — Update own display name.
- `POST /api/v1/users/me/change-password` — Change password and revoke other sessions.
- `GET /api/v1/users` — List members within current organization (`users:read`).
- `GET /api/v1/users/{user_id}` — Read organization member (`users:read`).

## Organizations (`/api/v1/organizations`)
- `GET /api/v1/organizations/current` — Read active organization (`org:read`).
- `PATCH /api/v1/organizations/current` — Rename active organization (`org:update`).
- `GET /api/v1/organizations/current/members` — List organization members (`users:read`).
- `POST /api/v1/organizations/current/members` — Add member with scoped role (`org:members:manage`).
- `PATCH /api/v1/organizations/current/members/{member_id}` — Update member role (`org:members:manage`).
- `DELETE /api/v1/organizations/current/members/{member_id}` — Remove non-owner member (`org:members:manage`).
- `GET /api/v1/organizations/{organization_id}` — Read org by ID (prohibits cross-tenant access).

## RBAC, Audit & Dashboard
- `GET /api/v1/roles` — List system and org-scoped roles (`roles:read`).
- `GET /api/v1/roles/permissions` — List canonical permissions (`roles:read`).
- `POST /api/v1/roles` — Create org-scoped custom role (`roles:manage`).
- `GET /api/v1/audit` — Query paginated, filterable org audit logs (`audit:read`).
- `GET /api/v1/dashboard/overview` — Real database counts, system health, and recent audit events.
