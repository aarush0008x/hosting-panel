# Hosting Control Plane (Phase 1 & 1B)

An independent, multi-tenant, commercial-oriented Linux web hosting control plane built with **Next.js (App Router)**, **FastAPI**, **SQLAlchemy**, **Alembic**, **PostgreSQL**, **Redis**, and **Celery**, paired with an independently deployable **Server Agent** architecture.

> **Product Branding**: Final product name is undecided and configurable via `APP_NAME` (backend) and `NEXT_PUBLIC_PRODUCT_NAME` (frontend).

---

## Implemented Scope (Phase 1 & Phase 1B)

- **Monorepo Layout**: `backend/`, `frontend/`, `server-agent/`, `infra/`, `.github/workflows/`.
- **Database & Migrations**: 32 normalized SQLAlchemy models using UUID primary keys, timestamps, soft deletes, and Alembic migrations (`backend/migrations/`).
- **Authentication & Security**: Argon2id password hashing, HttpOnly cookie JWT access tokens + rotating opaque refresh tokens in revocable DB sessions, double-submit CSRF protection (`X-CSRF-Token`), TOTP MFA, brute-force account lockout, email verification, and password reset.
- **Multi-Tenancy & RBAC**: Organization isolation enforced at repository/service/API boundaries with five canonical roles (`platform_owner`, `administrator`, `staff`, `reseller`, `customer`) and granular permissions.
- **Frontend**: Responsive Next.js App Router UI with light/dark theme support, React Hook Form + Zod validation, TanStack Query, Lucide icons, public pages, and authenticated dashboard modules.

---

## Local Development Quick Start

### 1. Environment Configuration
Copy `.env.example` to `.env` and adjust values as needed.

### 2. Backend Setup (FastAPI + Alembic)
```powershell
cd backend
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m app.cli seed
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```
API docs: `http://127.0.0.1:8000/api/v1/docs`

Optional: bootstrap an initial Platform Owner account without hardcoding passwords:
```powershell
.\.venv\Scripts\python.exe -m app.cli create-owner --email owner@example.com --name "Platform Owner"
```

### 3. Frontend Setup (Next.js App Router)
```powershell
cd frontend
npm install
npm run dev
```
UI URL: `http://localhost:3000` (same-origin `/api/v1/*` proxy forwards to `http://127.0.0.1:8000`).

### 4. Full Stack via Docker Compose (PostgreSQL + Redis + Celery + Prometheus + Grafana)
```bash
docker compose up --build
```

---

## Running Automated Tests

### Backend (`pytest` + `ruff`)
```powershell
cd backend
.\.venv\Scripts\ruff.exe check app tests
.\.venv\Scripts\pytest.exe -v
```

### Frontend (`vitest` + `eslint` + `next build`)
```powershell
cd frontend
npm run lint
npm test -- --run
npm run build
```

---

## Documentation Index
- [Architecture](ARCHITECTURE.md)
- [Security](SECURITY.md)
- [API Reference](API.md)
- [Database Schema](DATABASE.md)
- [Server Agent](SERVER_AGENT.md)
- [Supported Systems](SUPPORTED_SYSTEMS.md)
- [Deployment Guide](DEPLOYMENT.md)
- [Phone 24/7 Server Guide (Android / Termux)](PHONE_SERVER_GUIDE.md)
- [Contributing](CONTRIBUTING.md)
- [Changelog](CHANGELOG.md)
