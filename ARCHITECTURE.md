# System Architecture

## 1. Overview
The platform uses a **modular monolith** for the central control plane (`backend/` + `frontend/`) paired with **independently deployable Linux server agents** (`server-agent/`).

```
Browser (Next.js App Router)
        |  Same-origin HttpOnly Cookies + X-CSRF-Token
        v
FastAPI Control Plane (backend/app)
   ├── API v1 Routers (auth, users, organizations, roles, audit, dashboard)
   ├── Services & Repositories (strict organization_id isolation)
   ├── PostgreSQL (SQLAlchemy 2.x + Alembic)
   ├── Redis (Rate limiting & Celery broker/result backend)
   └── Celery Workers (long-running provisioning & monitoring tasks)
        |
        v  (Phase 2: mTLS / Signed Agent RPC)
Server Agent (server-agent/)
   └── Multi-distro Adapters (apt, dnf, systemd, nginx, mariadb, firewall, ssl)
```

## 2. Backend Layering (`backend/app/`)
- `core/`: Settings (`config.py`), Argon2id/JWT/TOTP/CSRF (`security.py`), RBAC definitions (`permissions.py`), structured JSON logging (`logging.py`), sliding-window rate limiter (`rate_limit.py`), and HTTP error handlers (`exceptions.py`).
- `models/`: Normalized SQLAlchemy 2.x ORM definitions with UUID primary keys.
- `schemas/`: Pydantic v2 request/response validation schemas.
- `repositories/`: Data-access classes enforcing soft-delete and tenant scoping.
- `services/`: Transactional business logic and audit-log emission.
- `api/v1/`: Thin HTTP route handlers enforcing authentication, CSRF, and RBAC dependencies.
- `workers/`: Celery task definitions.

## 3. Frontend Layering (`frontend/src/`)
- **App Router**: Public marketing/auth routes and protected `/dashboard/*` workspace routes.
- **Same-Origin Cookie Proxy**: `next.config.ts` rewrites `/api/v1/:path*` to `BACKEND_ORIGIN` so `HttpOnly` and `SameSite` session cookies work seamlessly without storing tokens in `localStorage`.
- **Design System**: Shared CSS custom properties (`globals.css`) and reusable components (`components/ui/primitives.tsx`).

## 4. Phased Delivery Roadmap
- **Phase 1 & 1B (Complete)**: Monorepo, 32-table schema, auth/MFA/CSRF/RBAC, multi-tenancy, audit logs, Next.js dashboard.
- **Phase 2**: Server enrollment, agent authentication, heartbeats, metrics ingestion, multi-distro service monitoring.
- **Phase 3**: Hosting accounts, websites, domains, sandboxed file manager, PHP-FPM, Nginx orchestration.
- **Phase 4**: MariaDB provisioning and DNS zone/record automation.
- **Phase 5**: ACME SSL issuance/renewal and Postfix/Dovecot email management.
- **Phase 6**: Customer and reseller quota allocation.
- **Phase 7**: Commercial billing, payment webhooks, and asymmetric licensing server.
- **Phase 8**: Production hardening, load testing, backups, and disaster-recovery verification.
