"""API v1 router registry."""

from fastapi import APIRouter

from app.api.v1.audit.routes import router as audit_router
from app.api.v1.auth.routes import router as auth_router
from app.api.v1.dashboard.routes import router as dashboard_router
from app.api.v1.organizations.routes import router as organizations_router
from app.api.v1.roles.routes import router as roles_router
from app.api.v1.users.routes import router as users_router

api_v1_router = APIRouter(prefix="/api/v1")

api_v1_router.include_router(auth_router)
api_v1_router.include_router(users_router)
api_v1_router.include_router(organizations_router)
api_v1_router.include_router(roles_router)
api_v1_router.include_router(audit_router)
api_v1_router.include_router(dashboard_router)
