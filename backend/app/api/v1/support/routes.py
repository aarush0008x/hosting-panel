"""Support tickets and user notifications endpoints."""

from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from app.api.deps import AuthContext, get_client_ip, get_current_auth, require_csrf_auth, require_permission
from app.core.exceptions import NotFoundError
from app.db.session import get_db
from app.models.infrastructure import Notification
from app.schemas.phase6_7 import (
    NotificationResponse,
    SupportTicketCreate,
    SupportTicketResponse,
    SupportTicketStatusUpdate,
)
from app.services.commercial_service import CommercialService

router = APIRouter(tags=["Support & Notifications"])


@router.get("/support/tickets", response_model=list[SupportTicketResponse])
def list_tickets(
    ctx: AuthContext = Depends(require_permission("support:manage", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> list[SupportTicketResponse]:
    is_staff = ctx.role_slug in ("platform_owner", "administrator", "staff")
    rows = CommercialService(db).list_tickets(
        organization_id=ctx.organization.id,
        is_staff_or_admin=is_staff,
    )
    return [SupportTicketResponse.model_validate(r) for r in rows]


@router.post("/support/tickets", response_model=SupportTicketResponse, status_code=201)
def create_ticket(
    payload: SupportTicketCreate,
    request: Request,
    ctx: AuthContext = Depends(require_permission("support:manage")),
    db: OrmSession = Depends(get_db),
) -> SupportTicketResponse:
    row = CommercialService(db).create_ticket(
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        subject=payload.subject,
        description=payload.description,
        priority=payload.priority,
        ip_client=get_client_ip(request),
    )
    return SupportTicketResponse.model_validate(row)


@router.patch("/support/tickets/{ticket_id}/status", response_model=SupportTicketResponse)
def update_ticket_status(
    ticket_id: UUID,
    payload: SupportTicketStatusUpdate,
    request: Request,
    ctx: AuthContext = Depends(require_permission("support:manage")),
    db: OrmSession = Depends(get_db),
) -> SupportTicketResponse:
    is_staff = ctx.role_slug in ("platform_owner", "administrator", "staff")
    row = CommercialService(db).update_ticket_status(
        ticket_id=ticket_id,
        organization_id=ctx.organization.id,
        is_staff_or_admin=is_staff,
        actor_user_id=ctx.user.id,
        status=payload.status,
        ip_client=get_client_ip(request),
    )
    return SupportTicketResponse.model_validate(row)


@router.get("/notifications", response_model=list[NotificationResponse])
def list_notifications(
    ctx: AuthContext = Depends(get_current_auth),
    db: OrmSession = Depends(get_db),
) -> list[NotificationResponse]:
    rows = CommercialService(db).list_notifications(organization_id=ctx.organization.id, user_id=ctx.user.id)
    return [NotificationResponse.model_validate(r) for r in rows]


@router.post("/notifications/{notification_id}/read", response_model=NotificationResponse)
def mark_notification_read(
    notification_id: UUID,
    ctx: AuthContext = Depends(require_csrf_auth),
    db: OrmSession = Depends(get_db),
) -> NotificationResponse:
    row = db.scalar(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.organization_id == ctx.organization.id,
            Notification.user_id == ctx.user.id,
        )
    )
    if row is None:
        raise NotFoundError("Notification not found")
    row.is_read = True
    row.read_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(row)
    return NotificationResponse.model_validate(row)
