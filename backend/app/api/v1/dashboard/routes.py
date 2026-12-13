"""Platform public branding config and authenticated real-data dashboard overview."""

from fastapi import APIRouter, Depends
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session as OrmSession

from app.api.deps import AuthContext, get_current_auth
from app.core.config import get_settings
from app.db.session import get_db
from app.models.commercial import Subscription, SupportTicket
from app.models.hosting import Customer, Domain, HostingAccount, Website
from app.models.infrastructure import Notification, Server
from app.models.organization import OrganizationMember
from app.repositories.phase1 import AuditRepository
from app.schemas.phase1 import AuditLogResponse, DashboardOverviewResponse, PlatformConfigResponse

router = APIRouter(tags=["Platform & Dashboard"])


@router.get("/platform/config", response_model=PlatformConfigResponse)
def get_platform_config() -> PlatformConfigResponse:
    settings = get_settings()
    return PlatformConfigResponse(
        product_name=settings.APP_NAME,
        tagline=settings.APP_TAGLINE,
        version=settings.APP_VERSION,
        support_email=settings.SUPPORT_EMAIL,
        environment=settings.APP_ENV,
    )


@router.get("/dashboard/overview", response_model=DashboardOverviewResponse)
def get_dashboard_overview(
    ctx: AuthContext = Depends(get_current_auth),
    db: OrmSession = Depends(get_db),
) -> DashboardOverviewResponse:
    is_platform = "platform:manage" in ctx.permissions
    org_id = ctx.organization.id

    def _count(model, *, soft_deletable: bool = True, extra_cond=None) -> int:
        stmt = select(func.count(model.id))
        if not is_platform and hasattr(model, "organization_id"):
            stmt = stmt.where(model.organization_id == org_id)
        if soft_deletable and hasattr(model, "deleted_at"):
            stmt = stmt.where(model.deleted_at.is_(None))
        if extra_cond is not None:
            stmt = stmt.where(extra_cond)
        return int(db.scalar(stmt) or 0)

    metrics = {
        "organization_members": _count(OrganizationMember, soft_deletable=False),
        "customers": _count(Customer),
        "servers": _count(Server),
        "hosting_accounts": _count(HostingAccount),
        "websites": _count(Website),
        "domains": _count(Domain),
        "active_subscriptions": _count(Subscription, extra_cond=Subscription.status == "active"),
        "open_tickets": _count(SupportTicket, soft_deletable=False, extra_cond=SupportTicket.status == "open"),
        "unread_notifications": int(
            db.scalar(
                select(func.count(Notification.id)).where(
                    Notification.user_id == ctx.user.id,
                    Notification.organization_id == org_id,
                    Notification.is_read.is_(False),
                )
            )
            or 0
        ),
    }

    recent_logs, _ = AuditRepository(db).list_logs(
        organization_id=None if is_platform else org_id,
        limit=10,
        offset=0,
    )

    db_status = "healthy"
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_status = "degraded"

    return DashboardOverviewResponse(
        scope="platform" if is_platform else "organization",
        organization_name=ctx.organization.name,
        role_slug=ctx.role_slug,
        metrics=metrics,
        recent_audit_events=[AuditLogResponse.model_validate(item) for item in recent_logs],
        system_health={
            "api": "healthy",
            "database": db_status,
        },
    )
