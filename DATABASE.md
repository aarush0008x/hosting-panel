# Database Schema Documentation

All tables use **UUID** primary keys, timezone-aware `created_at` / `updated_at` timestamps, foreign key constraints, and explicit multi-tenant `organization_id` scoping.

## Initial Alembic Migration
- Revision `8c02df8338c1` (`backend/migrations/versions/8c02df8338c1_initial_schema.py`) creates all 33 normalized tables (32 core domain tables + `auth_tokens`).
- Tested on SQLite (`upgrade` -> `downgrade` -> `upgrade`) and designed with PostgreSQL `JSONB` variants (`JSON().with_variant(JSONB(), "postgresql")`) and `Uuid` types.

## Table Groups

### Identity, Tenancy & RBAC
- `users`: Email (unique), Argon2id password hash, verification flags, encrypted TOTP secret, lockout counters.
- `auth_tokens`: Hashed single-use tokens for `email_verification` and `password_reset`.
- `organizations`: Tenant boundary (`platform`, `reseller`, `customer`), unique slug, soft deletion.
- `organization_members`: Join table linking `(organization_id, user_id)` with `role_id`.
- `roles`, `permissions`, `role_permissions`: System and org-scoped RBAC model.
- `sessions`: Revocable refresh sessions storing SHA-256 refresh token hashes.
- `audit_logs`: Immutable security and administrative action log.

### Infrastructure & Operations (Phase 2+)
- `servers`, `server_agents`, `server_capabilities`, `server_metrics`
- `background_jobs`, `notifications`

### Hosting, DNS, Databases, SSL & Email (Phase 3–5)
- `customers`, `resellers`, `hosting_packages`, `hosting_accounts`
- `websites`, `domains`, `dns_zones`, `dns_records`
- `databases`, `database_users`, `ssl_certificates`, `email_accounts`, `backups`

### Commercial & Support (Phase 6–7)
- `subscriptions`, `invoices`, `payments`, `licenses`, `support_tickets`
