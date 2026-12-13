"""Customer, Reseller, Support, Notification, Billing, and Payment services."""

from datetime import datetime, timedelta, timezone
import re
import secrets
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session as OrmSession

from app.core.config import get_settings
from app.core.exceptions import AppException, AuthorizationError, ConflictError, NotFoundError
from app.core.security import hash_password
from app.models.commercial import BillingPlan, DiscountCode, Invoice, Payment, Refund, Subscription, SupportTicket
from app.models.hosting import Customer, Reseller
from app.models.infrastructure import Notification
from app.models.organization import Organization, OrganizationMember
from app.repositories.phase1 import AuditRepository, OrganizationRepository, RbacRepository, UserRepository


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower().strip()).strip("-")[:48] or "tenant"


class CommercialService:
    def __init__(self, db: OrmSession) -> None:
        self.db = db
        self.settings = get_settings()
        self.audit = AuditRepository(db)
        self.users = UserRepository(db)
        self.orgs = OrganizationRepository(db)
        self.rbac = RbacRepository(db)

    def _unique_slug(self, base: str) -> str:
        slug = _slugify(base)
        if self.orgs.get_by_slug(slug) is None:
            return slug
        return f"{slug}-{secrets.token_hex(3)}"

    # --- Resellers & Customers ---
    def list_resellers(self) -> list[tuple[Reseller, int]]:
        resellers = list(
            self.db.scalars(select(Reseller).where(Reseller.deleted_at.is_(None)).order_by(Reseller.created_at.desc())).all()
        )
        out: list[tuple[Reseller, int]] = []
        for r in resellers:
            count = int(
                self.db.scalar(
                    select(func.count(Customer.id)).where(Customer.reseller_id == r.id, Customer.deleted_at.is_(None))
                )
                or 0
            )
            out.append((r, count))
        return out

    def create_reseller(
        self,
        *,
        actor_user_id: UUID,
        full_name: str,
        organization_name: str,
        email: str,
        password: str,
        max_customers: int,
        max_disk_gb: int,
        max_bandwidth_gb: int,
        ip_client: str | None,
    ) -> Reseller:
        if self.users.get_by_email(email) is not None:
            raise ConflictError("User email already exists")
        reseller_role = self.rbac.get_role_by_slug("reseller")
        if reseller_role is None:
            raise RuntimeError("System role 'reseller' not seeded")

        user = self.users.create(email=email, full_name=full_name, password_hash=hash_password(password))
        org = self.orgs.create(
            name=organization_name,
            slug=self._unique_slug(organization_name),
            account_type="reseller",
            owner_user_id=user.id,
        )
        self.db.add(
            OrganizationMember(
                organization_id=org.id,
                user_id=user.id,
                role_id=reseller_role.id,
                is_default=True,
                joined_at=_utc_now(),
            )
        )
        reseller = Reseller(
            organization_id=org.id,
            max_customers=max_customers,
            max_disk_gb=max_disk_gb,
            max_bandwidth_gb=max_bandwidth_gb,
            status="active",
        )
        self.db.add(reseller)
        self.db.flush()
        self.audit.log(
            organization_id=org.id,
            actor_user_id=actor_user_id,
            action="reseller.created",
            resource_type="reseller",
            resource_id=str(reseller.id),
            ip_address=ip_client,
        )
        self.db.commit()
        self.db.refresh(reseller)
        return reseller

    def list_customers(self, *, organization_id: UUID, is_admin_or_platform: bool) -> list[Customer]:
        stmt = select(Customer).where(Customer.deleted_at.is_(None))
        if not is_admin_or_platform:
            reseller = self.db.scalar(select(Reseller).where(Reseller.organization_id == organization_id, Reseller.deleted_at.is_(None)))
            if reseller is not None:
                stmt = stmt.where((Customer.reseller_id == reseller.id) | (Customer.organization_id == organization_id))
            else:
                stmt = stmt.where(Customer.organization_id == organization_id)
        return list(self.db.scalars(stmt.order_by(Customer.created_at.desc())).all())

    def create_customer(
        self,
        *,
        actor_org_id: UUID,
        actor_user_id: UUID,
        full_name: str,
        company_name: str | None,
        contact_email: str,
        password: str,
        ip_client: str | None,
    ) -> Customer:
        if self.users.get_by_email(contact_email) is not None:
            raise ConflictError("A user with this email already exists")

        reseller = self.db.scalar(
            select(Reseller).where(Reseller.organization_id == actor_org_id, Reseller.deleted_at.is_(None))
        )
        if reseller is not None:
            allocated = int(
                self.db.scalar(
                    select(func.count(Customer.id)).where(
                        Customer.reseller_id == reseller.id,
                        Customer.deleted_at.is_(None),
                    )
                )
                or 0
            )
            if allocated >= reseller.max_customers:
                raise AppException("Reseller customer allocation limit reached", status_code=403, code="reseller_quota_exceeded")

        cust_role = self.rbac.get_role_by_slug("customer")
        assert cust_role is not None
        user = self.users.create(email=contact_email, full_name=full_name, password_hash=hash_password(password))
        org_name = (company_name or f"{full_name} Hosting").strip()
        org = self.orgs.create(
            name=org_name,
            slug=self._unique_slug(org_name),
            account_type="customer",
            owner_user_id=user.id,
        )
        self.db.add(
            OrganizationMember(
                organization_id=org.id,
                user_id=user.id,
                role_id=cust_role.id,
                is_default=True,
                joined_at=_utc_now(),
            )
        )
        cust = Customer(
            organization_id=org.id,
            reseller_id=reseller.id if reseller else None,
            company_name=company_name,
            contact_email=contact_email.strip().lower(),
            status="active",
        )
        self.db.add(cust)
        self.db.flush()
        self.audit.log(
            organization_id=org.id,
            actor_user_id=actor_user_id,
            action="customer.created",
            resource_type="customer",
            resource_id=str(cust.id),
            ip_address=ip_client,
            metadata={"reseller_id": str(reseller.id) if reseller else None},
        )
        self.db.commit()
        self.db.refresh(cust)
        return cust

    def update_customer_status(
        self,
        *,
        customer_id: UUID,
        actor_org_id: UUID,
        is_admin_or_platform: bool,
        actor_user_id: UUID,
        status: str,
        ip_client: str | None,
    ) -> Customer:
        cust = self.db.scalar(select(Customer).where(Customer.id == customer_id, Customer.deleted_at.is_(None)))
        if cust is None:
            raise NotFoundError("Customer not found")
        if not is_admin_or_platform:
            reseller = self.db.scalar(select(Reseller).where(Reseller.organization_id == actor_org_id))
            if reseller is None or cust.reseller_id != reseller.id:
                raise AuthorizationError("Cross-organization customer modification is prohibited")

        cust.status = status
        org = self.db.scalar(select(Organization).where(Organization.id == cust.organization_id))
        if org is not None:
            org.status = status
        self.audit.log(
            organization_id=cust.organization_id,
            actor_user_id=actor_user_id,
            action="customer.status_updated",
            resource_type="customer",
            resource_id=str(cust.id),
            ip_address=ip_client,
            metadata={"status": status},
        )
        self.db.commit()
        self.db.refresh(cust)
        return cust

    # --- Support & Notifications ---
    def list_tickets(self, *, organization_id: UUID, is_staff_or_admin: bool) -> list[SupportTicket]:
        stmt = select(SupportTicket)
        if not is_staff_or_admin:
            stmt = stmt.where(SupportTicket.organization_id == organization_id)
        return list(self.db.scalars(stmt.order_by(SupportTicket.created_at.desc())).all())

    def create_ticket(
        self,
        *,
        organization_id: UUID,
        user_id: UUID,
        subject: str,
        description: str,
        priority: str,
        ip_client: str | None,
    ) -> SupportTicket:
        ticket = SupportTicket(
            organization_id=organization_id,
            created_by_user_id=user_id,
            subject=subject.strip(),
            description=description.strip(),
            priority=priority,
            status="open",
        )
        self.db.add(ticket)
        self.db.flush()
        self.audit.log(
            organization_id=organization_id,
            actor_user_id=user_id,
            action="support.ticket_created",
            resource_type="support_ticket",
            resource_id=str(ticket.id),
            ip_address=ip_client,
        )
        self.db.commit()
        self.db.refresh(ticket)
        return ticket

    def update_ticket_status(
        self,
        *,
        ticket_id: UUID,
        organization_id: UUID,
        is_staff_or_admin: bool,
        actor_user_id: UUID,
        status: str,
        ip_client: str | None,
    ) -> SupportTicket:
        ticket = self.db.scalar(select(SupportTicket).where(SupportTicket.id == ticket_id))
        if ticket is None:
            raise NotFoundError("Support ticket not found")
        if not is_staff_or_admin and ticket.organization_id != organization_id:
            raise AuthorizationError("Cross-organization ticket access is prohibited")
        ticket.status = status
        self.audit.log(
            organization_id=ticket.organization_id,
            actor_user_id=actor_user_id,
            action="support.ticket_updated",
            resource_type="support_ticket",
            resource_id=str(ticket.id),
            ip_address=ip_client,
            metadata={"status": status},
        )
        self.db.commit()
        self.db.refresh(ticket)
        return ticket

    def list_notifications(self, *, organization_id: UUID, user_id: UUID) -> list[Notification]:
        return list(
            self.db.scalars(
                select(Notification)
                .where(Notification.organization_id == organization_id, Notification.user_id == user_id)
                .order_by(Notification.created_at.desc())
            ).all()
        )

    # --- Billing & Subscriptions ---
    def list_plans(self) -> list[BillingPlan]:
        return list(self.db.scalars(select(BillingPlan).where(BillingPlan.is_active.is_(True)).order_by(BillingPlan.price_amount)).all())

    def create_plan(self, *, actor_user_id: UUID, data: dict, ip_client: str | None) -> BillingPlan:
        if self.db.scalar(select(BillingPlan).where(BillingPlan.code == data["code"])) is not None:
            raise ConflictError("Billing plan code already exists")
        plan = BillingPlan(**data)
        self.db.add(plan)
        self.db.flush()
        self.audit.log(
            organization_id=None,
            actor_user_id=actor_user_id,
            action="billing.plan_created",
            resource_type="billing_plan",
            resource_id=str(plan.id),
            ip_address=ip_client,
        )
        self.db.commit()
        self.db.refresh(plan)
        return plan

    def create_discount(self, *, code: str, percent_off: int, max_redemptions: int | None) -> DiscountCode:
        if self.db.scalar(select(DiscountCode).where(DiscountCode.code == code)) is not None:
            raise ConflictError("Discount code already exists")
        disc = DiscountCode(code=code, percent_off=percent_off, max_redemptions=max_redemptions, is_active=True)
        self.db.add(disc)
        self.db.commit()
        self.db.refresh(disc)
        return disc

    def subscribe(
        self,
        *,
        organization_id: UUID,
        actor_user_id: UUID,
        plan_code: str,
        discount_code: str | None,
        ip_client: str | None,
    ) -> tuple[Subscription, Invoice]:
        plan = self.db.scalar(select(BillingPlan).where(BillingPlan.code == plan_code, BillingPlan.is_active.is_(True)))
        if plan is None:
            raise NotFoundError("Billing plan not found")

        now = _utc_now()
        days = 14 if plan.billing_cycle == "trial" else 365 if plan.billing_cycle == "annual" else 30
        sub_status = "trialing" if plan.billing_cycle == "trial" else "active"

        subtotal = float(plan.price_amount)
        if discount_code:
            disc = self.db.scalar(
                select(DiscountCode).where(DiscountCode.code == discount_code.strip().upper(), DiscountCode.is_active.is_(True))
            )
            if disc is None:
                raise NotFoundError("Invalid discount code")
            if disc.max_redemptions is not None and disc.redemptions_count >= disc.max_redemptions:
                raise AppException("Discount code redemption limit reached", status_code=409, code="discount_exhausted")
            subtotal = round(subtotal * (1.0 - disc.percent_off / 100.0), 2)
            disc.redemptions_count += 1

        tax_amount = round(subtotal * (self.settings.DEFAULT_TAX_RATE_PERCENT / 100.0), 2)
        total_amount = round(subtotal + tax_amount, 2)

        sub = Subscription(
            organization_id=organization_id,
            plan_code=plan.code,
            billing_cycle=plan.billing_cycle,
            status=sub_status,
            current_period_start=now,
            current_period_end=now + timedelta(days=days),
        )
        self.db.add(sub)
        self.db.flush()

        inv = Invoice(
            organization_id=organization_id,
            subscription_id=sub.id,
            invoice_number=f"INV-{now.strftime('%Y%m')}-{secrets.token_hex(3).upper()}",
            currency=plan.currency,
            subtotal_amount=subtotal,
            tax_amount=tax_amount,
            total_amount=total_amount,
            status="paid" if total_amount == 0 else "open",
            due_at=now + timedelta(days=7),
        )
        self.db.add(inv)
        self.db.flush()

        self.audit.log(
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            action="billing.subscription_created",
            resource_type="subscription",
            resource_id=str(sub.id),
            ip_address=ip_client,
            metadata={"plan_code": plan.code, "invoice_number": inv.invoice_number},
        )
        self.db.commit()
        self.db.refresh(sub)
        self.db.refresh(inv)
        return sub, inv

    def list_subscriptions(self, *, organization_id: UUID, is_platform: bool) -> list[Subscription]:
        stmt = select(Subscription).where(Subscription.deleted_at.is_(None))
        if not is_platform:
            stmt = stmt.where(Subscription.organization_id == organization_id)
        return list(self.db.scalars(stmt.order_by(Subscription.created_at.desc())).all())

    def list_invoices(self, *, organization_id: UUID, is_platform: bool) -> list[Invoice]:
        stmt = select(Invoice)
        if not is_platform:
            stmt = stmt.where(Invoice.organization_id == organization_id)
        return list(self.db.scalars(stmt.order_by(Invoice.created_at.desc())).all())

    def list_payments(self, *, organization_id: UUID, is_platform: bool) -> list[Payment]:
        stmt = select(Payment)
        if not is_platform:
            stmt = stmt.where(Payment.organization_id == organization_id)
        return list(self.db.scalars(stmt.order_by(Payment.created_at.desc())).all())

    def record_refund(
        self,
        *,
        actor_user_id: UUID,
        payment_id: UUID,
        amount: float,
        reason: str,
        ip_client: str | None,
    ) -> Refund:
        payment = self.db.scalar(select(Payment).where(Payment.id == payment_id))
        if payment is None:
            raise NotFoundError("Payment not found")
        if amount > float(payment.amount):
            raise AppException("Refund amount cannot exceed original payment", status_code=422, code="invalid_refund")
        ref = Refund(
            organization_id=payment.organization_id,
            payment_id=payment.id,
            amount=amount,
            reason=reason.strip(),
            status="recorded",
        )
        self.db.add(ref)
        self.db.flush()
        self.audit.log(
            organization_id=payment.organization_id,
            actor_user_id=actor_user_id,
            action="billing.refund_recorded",
            resource_type="refund",
            resource_id=str(ref.id),
            ip_address=ip_client,
        )
        self.db.commit()
        self.db.refresh(ref)
        return ref

    def process_payment_webhook_event(self, *, event_type: str, invoice_id: str | None, provider_ref: str | None) -> dict[str, str]:
        if not invoice_id:
            return {"status": "ignored", "reason": "no_invoice_id"}
        try:
            inv_uuid = UUID(invoice_id)
        except ValueError:
            return {"status": "ignored", "reason": "invalid_invoice_id"}

        inv = self.db.scalar(select(Invoice).where(Invoice.id == inv_uuid))
        if inv is None:
            return {"status": "ignored", "reason": "invoice_not_found"}

        if event_type == "invoice.paid":
            inv.status = "paid"
            if provider_ref and self.db.scalar(select(Payment).where(Payment.provider_reference == provider_ref)) is None:
                self.db.add(
                    Payment(
                        organization_id=inv.organization_id,
                        invoice_id=inv.id,
                        provider="stripe",
                        provider_reference=provider_ref,
                        amount=inv.total_amount,
                        currency=inv.currency,
                        status="succeeded",
                    )
                )
        elif event_type == "invoice.payment_failed":
            inv.status = "past_due"
            if inv.subscription_id:
                sub = self.db.scalar(select(Subscription).where(Subscription.id == inv.subscription_id))
                if sub:
                    sub.status = "past_due"
        self.db.commit()
        return {"status": "processed", "event_type": event_type}
