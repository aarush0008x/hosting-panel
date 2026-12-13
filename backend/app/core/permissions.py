"""Canonical RBAC roles and granular permission definitions."""

from dataclasses import dataclass


@dataclass(frozen=True)
class PermissionSpec:
    code: str
    name: str
    category: str
    description: str


@dataclass(frozen=True)
class RoleSpec:
    slug: str
    name: str
    description: str
    is_system: bool
    permissions: tuple[str, ...]


PERMISSIONS: tuple[PermissionSpec, ...] = (
    PermissionSpec("platform:manage", "Manage Platform", "platform", "Full platform settings and administration"),
    PermissionSpec("org:read", "Read Organization", "organizations", "View organization profile and settings"),
    PermissionSpec("org:update", "Update Organization", "organizations", "Modify organization details"),
    PermissionSpec("org:members:manage", "Manage Organization Members", "organizations", "Invite, update, and remove organization members"),
    PermissionSpec("users:read", "Read Users", "users", "View user accounts within organization"),
    PermissionSpec("users:manage", "Manage Users", "users", "Create, suspend, and update users"),
    PermissionSpec("roles:read", "Read Roles", "rbac", "View roles and permissions"),
    PermissionSpec("roles:manage", "Manage Roles", "rbac", "Create and edit custom roles and assignments"),
    PermissionSpec("audit:read", "Read Audit Logs", "audit", "Inspect security and administrative audit logs"),
    PermissionSpec("servers:read", "Read Servers", "servers", "View server inventory and telemetry"),
    PermissionSpec("servers:manage", "Manage Servers", "servers", "Register, enroll, and manage servers"),
    PermissionSpec("hosting:read", "Read Hosting", "hosting", "View hosting accounts and websites"),
    PermissionSpec("hosting:manage", "Manage Hosting", "hosting", "Create and configure websites and hosting accounts"),
    PermissionSpec("domains:manage", "Manage Domains", "domains", "Add and configure domains and subdomains"),
    PermissionSpec("dns:manage", "Manage DNS", "dns", "Manage DNS zones and records"),
    PermissionSpec("ssl:manage", "Manage SSL", "ssl", "Issue and renew SSL certificates"),
    PermissionSpec("databases:manage", "Manage Databases", "databases", "Create and manage databases and users"),
    PermissionSpec("email:manage", "Manage Email", "email", "Manage mailboxes, forwarders, and quotas"),
    PermissionSpec("files:manage", "Manage Files", "files", "Browse and manage website files"),
    PermissionSpec("backups:manage", "Manage Backups", "backups", "Create and restore backups"),
    PermissionSpec("customers:manage", "Manage Customers", "customers", "Create, suspend, and manage customer accounts"),
    PermissionSpec("resellers:manage", "Manage Resellers", "resellers", "Manage reseller accounts and allocations"),
    PermissionSpec("billing:read", "Read Billing", "billing", "View plans, subscriptions, and invoices"),
    PermissionSpec("billing:manage", "Manage Billing", "billing", "Manage products, billing, refunds, and taxes"),
    PermissionSpec("licensing:manage", "Manage Licensing", "licensing", "Issue, validate, and revoke commercial licenses"),
    PermissionSpec("support:manage", "Manage Support", "support", "Manage support tickets"),
)

ALL_PERMISSION_CODES: tuple[str, ...] = tuple(p.code for p in PERMISSIONS)

SYSTEM_ROLES: tuple[RoleSpec, ...] = (
    RoleSpec(
        slug="platform_owner",
        name="Platform Owner",
        description="Complete platform control across servers, administrators, billing, and licensing.",
        is_system=True,
        permissions=ALL_PERMISSION_CODES,
    ),
    RoleSpec(
        slug="administrator",
        name="Administrator",
        description="Manages assigned servers, customers, hosting packages, support tickets, and infrastructure.",
        is_system=True,
        permissions=(
            "org:read",
            "org:update",
            "org:members:manage",
            "users:read",
            "users:manage",
            "roles:read",
            "audit:read",
            "servers:read",
            "servers:manage",
            "hosting:read",
            "hosting:manage",
            "domains:manage",
            "dns:manage",
            "ssl:manage",
            "databases:manage",
            "email:manage",
            "files:manage",
            "backups:manage",
            "customers:manage",
            "resellers:manage",
            "billing:read",
            "support:manage",
        ),
    ),
    RoleSpec(
        slug="staff",
        name="Staff",
        description="Configurable support and operations staff without automatic billing or licensing access.",
        is_system=True,
        permissions=(
            "org:read",
            "users:read",
            "roles:read",
            "audit:read",
            "servers:read",
            "hosting:read",
            "support:manage",
        ),
    ),
    RoleSpec(
        slug="reseller",
        name="Reseller",
        description="Manages assigned customers, hosting packages within quota, resource usage, and reseller billing.",
        is_system=True,
        permissions=(
            "org:read",
            "org:members:manage",
            "users:read",
            "roles:read",
            "audit:read",
            "hosting:read",
            "hosting:manage",
            "domains:manage",
            "dns:manage",
            "ssl:manage",
            "databases:manage",
            "email:manage",
            "files:manage",
            "backups:manage",
            "customers:manage",
            "billing:read",
            "support:manage",
        ),
    ),
    RoleSpec(
        slug="customer",
        name="Customer",
        description="Manages their own websites, domains, files, databases, email, SSL, backups, and billing view.",
        is_system=True,
        permissions=(
            "org:read",
            "roles:read",
            "audit:read",
            "hosting:read",
            "hosting:manage",
            "domains:manage",
            "dns:manage",
            "ssl:manage",
            "databases:manage",
            "email:manage",
            "files:manage",
            "backups:manage",
            "billing:read",
            "support:manage",
        ),
    ),
)
