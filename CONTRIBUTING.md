# Contributing Guidelines

## Development Principles
1. Preserve strict separation between routes (`api/`), validation (`schemas/`), business logic (`services/`), persistence (`repositories/`), and models (`models/`).
2. Enforce organization isolation and RBAC permission checks on every new endpoint.
3. Never execute user-provided strings in a shell (`shell=True` is prohibited).
4. Pin dependencies in `backend/requirements.txt` and `frontend/package.json`.
5. Every schema change requires an Alembic migration verified with both `upgrade` and `downgrade`.

## Verification Checklist Before Committing
```powershell
# Backend lint & tests
cd backend
.\.venv\Scripts\ruff.exe check app tests
.\.venv\Scripts\pytest.exe -v

# Frontend lint, tests & production build
cd ..\frontend
npm run lint
npm test -- --run
npm run build
```

## Dependency Upgrades
1. Test dependency bumps in an isolated branch and verify compatibility with the target Python (3.12+ / 3.15) and Node.js (22+/24+) runtimes.
2. Update pinned versions in `backend/requirements.txt` and `frontend/package-lock.json`.
3. Run the full CI test suite and Alembic migration round-trip before merging.
