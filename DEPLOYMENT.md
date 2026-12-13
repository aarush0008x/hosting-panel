# Deployment & Operations Guide

## 1. Required Environment Variables

| Variable | Description | Production Requirement |
| --- | --- | --- |
| `APP_NAME` | Configurable UI & API product name | Set to chosen brand name |
| `APP_ENV` | `development`, `staging`, `production`, `test` | `production` |
| `SECRET_KEY` | JWT & Fernet encryption secret | 64+ random hex chars |
| `DATABASE_URL` | SQLAlchemy connection URI | `postgresql+psycopg://...` |
| `REDIS_URL` | Redis URL for rate limiting | `redis://...` |
| `CELERY_BROKER_URL` | Celery broker URL | `redis://...` |
| `CELERY_RESULT_BACKEND` | Celery result backend | `redis://...` |
| `CELERY_TASK_ALWAYS_EAGER` | Execute Celery tasks inline | `false` in production |
| `COOKIE_SECURE` | Require HTTPS for auth cookies | `true` in production |
| `COOKIE_SAMESITE` | Cookie SameSite policy | `lax` or `strict` |
| `BACKEND_CORS_ORIGINS` | Allowed frontend origins | Exact HTTPS domain(s) |
| `BACKEND_ORIGIN` | Next.js rewrite destination | Internal backend URL |

## 2. Production Startup (Docker Compose)
1. Provision `.env` with strong secrets (`SECRET_KEY`, `POSTGRES_PASSWORD`, `GRAFANA_PASSWORD`).
2. Start database and Redis, run migrations, and seed RBAC:
   ```bash
   docker compose up -d postgres redis
   docker compose run --rm backend alembic upgrade head
   docker compose run --rm backend python -m app.cli seed
   docker compose run --rm backend python -m app.cli create-owner --email admin@yourdomain.tld --name "Platform Owner"
   ```
3. Start full stack:
   ```bash
   docker compose up -d backend worker frontend prometheus grafana
   ```
4. Place Nginx (`infra/nginx/control-plane.conf`) with TLS certificates in front of port `3000` and `/api/`.

## 3. Backups, Upgrades & Rollback
- **Database Backups**: Schedule encrypted `pg_dump` snapshots before every deployment.
- **Upgrades**: Pull new release -> backup PostgreSQL -> run `alembic upgrade head` -> restart `backend`, `worker`, and `frontend`.
- **Rollback**: Stop app containers -> run `alembic downgrade <previous_rev>` (or restore `pg_dump`) -> deploy previous container image tags.
