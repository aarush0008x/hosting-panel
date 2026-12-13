"""Export all ORM models so Alembic autogenerate and metadata discovery see every table."""

from app.models.audit import AuditLog
from app.models.base import Base
from app.models.commercial import Invoice, License, Payment, Subscription, SupportTicket
from app.models.hosting import (
    Backup,
    Customer,
    Database,
    DatabaseUser,
    DnsRecord,
    DnsZone,
    Domain,
    EmailAccount,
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
    "Base",
    "Customer",
    "Database",
    "DatabaseUser",
    "DnsRecord",
    "DnsZone",
    "Domain",
    "EmailAccount",
    "HostingAccount",
    "HostingPackage",
    "Invoice",
    "License",
    "Notification",
    "Organization",
    "OrganizationMember",
    "Payment",
    "Permission",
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
