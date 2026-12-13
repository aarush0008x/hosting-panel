# Changelog

## 0.1.0 — Phase 1 & Phase 1B Foundation (2026-12-13)
- Initialized modular monorepo (`backend/`, `frontend/`, `server-agent/`, `infra/`, `.github/workflows/`).
- Created 33 normalized SQLAlchemy models and Alembic initial migration (`8c02df8338c1`).
- Implemented Argon2id auth, HttpOnly cookie JWT + refresh token rotation, CSRF double-submit protection, TOTP MFA, email verification, password reset, and brute-force lockout.
- Implemented multi-tenant organization isolation, 5-tier RBAC seeding, member management, custom roles, and audit log querying.
- Built Next.js App Router frontend with neutral configurable branding, light/dark themes, React Hook Form + Zod validation, TanStack Query, public pages, and protected dashboard views.
- Added `server-agent/` distribution detection (`distro.py`) and adapter interface scaffolding (`apt`, `dnf`, `systemd`, `nginx`, `mariadb`, `firewall`, `ssl`).
