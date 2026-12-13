# API Reference (v1)

Interactive OpenAPI documentation is served at `/api/v1/docs` and `/api/v1/openapi.json`.
All authenticated state-changing endpoints (`POST`, `PATCH`, `PUT`, `DELETE`) require `X-CSRF-Token` matching the `panel_csrf_token` cookie.

## Health & Configuration
- `GET /api/v1/health`, `GET /api/v1/ready`, `GET /api/v1/platform/config`, `GET /metrics`

## Phase 1 — Auth, Users, Organizations, RBAC, Audit & Dashboard
- `/api/v1/auth`: `register`, `login`, `refresh`, `logout`, `me`, `switch-organization`, `sessions`, `verify-email`, `password-reset/request`, `password-reset/confirm`, `mfa/setup`, `mfa/enable`, `mfa/disable`
- `/api/v1/users`: `me`, `me/change-password`, list/get org-scoped users
- `/api/v1/organizations`: `current`, `current/members`, `{organization_id}`
- `/api/v1/roles`: list roles, `permissions`, create custom org role
- `/api/v1/audit`, `/api/v1/dashboard/overview`

## Phase 2 — Server Fleet & Agents
- `GET/POST /api/v1/servers`, `GET/PATCH/DELETE /api/v1/servers/{server_id}`
- `POST /api/v1/servers/{server_id}/rotate-token`, `POST /api/v1/servers/{server_id}/revoke-agent`
- `GET /api/v1/servers/{server_id}/metrics`, `POST /api/v1/servers/{server_id}/jobs`
- `POST /api/v1/agents/enroll`, `POST /api/v1/agents/heartbeat`, `POST /api/v1/agents/jobs/{job_id}/result` (bearer credential + `X-Agent-Timestamp` + `X-Agent-Nonce` replay protection)

## Phase 3 — Hosting, Domains & Sandboxed File Manager
- `GET/POST /api/v1/hosting/packages`, `GET/POST /api/v1/hosting/accounts`, `PATCH /api/v1/hosting/accounts/{id}/status`
- `GET/POST /api/v1/hosting/websites`, `PATCH /api/v1/hosting/websites/{id}`, `GET/POST /api/v1/domains`
- `/api/v1/files/{website_id}/list|read|write|upload|download|mkdir|rename|entry` (jailed to `HOSTING_ROOT/<org>/<site>/public_html`)
- `GET/PUT /api/v1/php-ini/{website_id}` — MultiPHP INI Editor (writes `.user.ini` and renders PHP-FPM directives)
- `GET/POST/DELETE /api/v1/cron` — Website Cron Jobs (validated 5-field schedules and relative script paths)
- `GET /api/v1/apps`, `POST /api/v1/apps/install`, `POST /api/v1/apps/install-zip` — App & licensed WHMCS zip package installer (zip-slip protected)
- `GET/POST /api/v1/whmcs/config`, `GET /api/v1/whmcs/module-download`, `POST /api/v1/whmcs/provision` — WHMCS server module integration (`X-WHMCS-Token`)

## Phase 4 — Databases & DNS
- `GET/POST /api/v1/databases`, `DELETE /api/v1/databases/{id}`, `GET/POST /api/v1/databases/users`
- `GET/POST /api/v1/dns/zones`, `GET/POST /api/v1/dns/zones/{id}/records`, `DELETE /api/v1/dns/zones/{id}/records/{rec_id}`, `GET /api/v1/dns/zones/{id}/export`

## Phase 5 — SSL, Email & Backups
- `GET/POST /api/v1/ssl/certificates`, `POST /api/v1/ssl/certificates/{id}/renew`, `POST /api/v1/ssl/inspect`
- `GET/POST /api/v1/email/mailboxes`, `GET/POST /api/v1/email/forwarders`, `GET /api/v1/email/verify-dns/{domain_id}`
- `GET/POST /api/v1/backups`, `POST /api/v1/backups/{id}/restore`, `GET /api/v1/backups/{id}/download`, `GET/POST /api/v1/backups/schedules`

## Phase 6 & 7 — Customers, Resellers, Support, Billing & Licensing
- `GET/POST /api/v1/customers`, `PATCH /api/v1/customers/{id}/status`, `GET/POST /api/v1/resellers`, `PATCH /api/v1/resellers/{id}`
- `GET/POST /api/v1/support/tickets`, `PATCH /api/v1/support/tickets/{id}/status`, `GET /api/v1/notifications`, `POST /api/v1/notifications/{id}/read`
- `GET/POST /api/v1/billing/plans`, `POST /api/v1/billing/discounts`, `GET/POST /api/v1/billing/subscriptions`, `GET /api/v1/billing/invoices`, `GET /api/v1/billing/payments`, `POST /api/v1/billing/refunds`
- `GET /api/v1/payments/gateway-status`, `POST /api/v1/payments/webhooks/stripe`
- `GET /api/v1/licenses/public-key`, `GET/POST /api/v1/licenses`, `POST /api/v1/licenses/{id}/revoke`, `POST /api/v1/licenses/validate`, `POST /api/v1/licenses/activate`, `GET /api/v1/licenses/{id}/activations`
