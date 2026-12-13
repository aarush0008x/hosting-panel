"""Export all ORM models so Alembic autogenerate and metadata discovery see every table."""

from app.models.audit import AuditLog
from app.models.base import Base
from app.models.commercial import (
    BillingPlan,
    DiscountCode,
    Invoice,
    License,
    LicenseActivation,
    Payment,
    Refund,
    Subscription,
    SupportTicket,
)
from app.models.hosting import (
    Backup,
    BackupSchedule,
    Customer,
    Database,
    DatabaseUser,
    DnsRecord,
    DnsZone,
    Domain,
    EmailAccount,
    EmailForwarder,
    HostingAccount,
    HostingPackage,
    Reseller,
    SslCertificate,
    Website,
)
from app.models.infrastructure import (
    BackgroundJob,
    Notification,
    Server,
    ServerAgent,
    ServerCapability,
    ServerMetric,
)
from app.models.organization import Organization, OrganizationMember
from app.models.rbac import Permission, Role, RolePermission
from app.models.session import Session
from app.models.user import AuthToken, User

__all__ = [
    "AuditLog",
    "AuthToken",
    "BackgroundJob",
    "Backup",
    "BackupSchedule",
    "Base",
    "BillingPlan",
    "Customer",
    "Database",
    "DatabaseUser",
    "DiscountCode",
    "DnsRecord",
    "DnsZone",
    "Domain",
    "EmailAccount",
    "EmailForwarder",
    "HostingAccount",
    "HostingPackage",
    "Invoice",
    "License",
    "LicenseActivation",
    "Notification",
    "Organization",
    "OrganizationMember",
    "Payment",
    "Permission",
    "Refund",
    "Reseller",
    "Role",
    "RolePermission",
    "Server",
    "ServerAgent",
    "ServerCapability",
    "ServerMetric",
    "Session",
    "SslCertificate",
    "Subscription",
    "SupportTicket",
    "User",
    "Website",
]
