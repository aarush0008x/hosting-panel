"""API v1 router registry across Phases 1 through 7."""

from fastapi import APIRouter

from app.api.v1.agents.routes import router as agents_router
from app.api.v1.apps.routes import router as apps_router
from app.api.v1.audit.routes import router as audit_router
from app.api.v1.auth.routes import router as auth_router
from app.api.v1.backups.routes import router as backups_router
from app.api.v1.billing.routes import router as billing_router
from app.api.v1.cron.routes import router as cron_router
from app.api.v1.dashboard.routes import router as dashboard_router
from app.api.v1.databases.routes import router as databases_router
from app.api.v1.dns.routes import router as dns_router
from app.api.v1.domains.routes import router as domains_router
from app.api.v1.email.routes import router as email_router
from app.api.v1.files.routes import router as files_router
from app.api.v1.hosting.routes import router as hosting_router
from app.api.v1.licenses.routes import router as licenses_router
from app.api.v1.organizations.routes import router as organizations_router
from app.api.v1.payments.routes import router as payments_router
from app.api.v1.php_ini.routes import router as php_ini_router
from app.api.v1.resellers.routes import router as resellers_router
from app.api.v1.roles.routes import router as roles_router
from app.api.v1.servers.routes import router as servers_router
from app.api.v1.ssl.routes import router as ssl_router
from app.api.v1.support.routes import router as support_router
from app.api.v1.users.routes import router as users_router
from app.api.v1.whmcs.routes import router as whmcs_router

api_v1_router = APIRouter(prefix="/api/v1")

for sub_router in (
    auth_router,
    users_router,
    organizations_router,
    roles_router,
    audit_router,
    dashboard_router,
    servers_router,
    agents_router,
    hosting_router,
    domains_router,
    files_router,
    php_ini_router,
    cron_router,
    apps_router,
    databases_router,
    dns_router,
    ssl_router,
    email_router,
    backups_router,
    resellers_router,
    whmcs_router,
    support_router,
    billing_router,
    payments_router,
    licenses_router,
):
    api_v1_router.include_router(sub_router)
