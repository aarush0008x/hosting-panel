"""Organization, member management, and custom RBAC services with strict tenant isolation."""

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from app.core.exceptions import AuthorizationError, ConflictError, NotFoundError
from app.core.security import generate_opaque_token, hash_password
from app.models.organization import Organization, OrganizationMember
from app.models.rbac import Permission, Role, RolePermission
from app.models.user import User
from app.repositories.phase1 import (
    AuditRepository,
    OrganizationRepository,
    RbacRepository,
    UserRepository,
)

RESTRICTED_PRIVILEGED_ROLES = frozenset({"platform_owner"})
RESTRICTED_PLATFORM_PERMISSIONS = frozenset({"platform:manage", "licensing:manage"})


class OrganizationService:
    def __init__(self, db: OrmSession) -> None:
        self.db = db
        self.orgs = OrganizationRepository(db)
        self.users = UserRepository(db)
        self.rbac = RbacRepository(db)
        self.audit = AuditRepository(db)

    def update_organization(
        self,
        *,
        organization: Organization,
        actor_user: User,
        name: str,
        ip_address: str | None,
    ) -> Organization:
        organization.name = name.strip()
        self.audit.log(
            organization_id=organization.id,
            actor_user_id=actor_user.id,
            action="organization.updated",
            resource_type="organization",
            resource_id=str(organization.id),
            ip_address=ip_address,
            metadata={"name": organization.name},
        )
        self.db.commit()
        self.db.refresh(organization)
        return organization

    def add_member(
        self,
        *,
        organization: Organization,
        actor_user: User,
        actor_permissions: set[str],
        email: str,
        full_name: str,
        password: str | None,
        role_slug: str,
        ip_address: str | None,
    ) -> OrganizationMember:
        if role_slug in RESTRICTED_PRIVILEGED_ROLES and "platform:manage" not in actor_permissions:
            raise AuthorizationError("Only platform owners may assign the platform_owner role")

        role = self.rbac.get_role_by_slug(role_slug, organization_id=organization.id)
        if role is None:
            raise NotFoundError(f"Role '{role_slug}' was not found")

        user = self.users.get_by_email(email)
        if user is None:
            initial_secret = password or generate_opaque_token(24)
            user = self.users.create(
                email=email,
                full_name=full_name,
                password_hash=hash_password(initial_secret),
                email_verified=False,
            )

        existing = self.orgs.get_membership(organization.id, user.id)
        if existing is not None:
            raise ConflictError("User is already a member of this organization", code="member_exists")

        member = OrganizationMember(
            organization_id=organization.id,
            user_id=user.id,
            role_id=role.id,
            is_default=False,
            joined_at=datetime.now(timezone.utc),
        )
        self.db.add(member)
        self.db.flush()

        self.audit.log(
            organization_id=organization.id,
            actor_user_id=actor_user.id,
            action="organization.member_added",
            resource_type="organization_member",
            resource_id=str(member.id),
            ip_address=ip_address,
            metadata={"target_email": user.email, "role_slug": role.slug},
        )
        self.db.commit()
        loaded = self.orgs.get_membership_by_id(organization.id, member.id)
        assert loaded is not None
        return loaded

    def update_member_role(
        self,
        *,
        organization: Organization,
        actor_user: User,
        actor_permissions: set[str],
        member_id: UUID,
        role_slug: str,
        ip_address: str | None,
    ) -> OrganizationMember:
        if role_slug in RESTRICTED_PRIVILEGED_ROLES and "platform:manage" not in actor_permissions:
            raise AuthorizationError("Only platform owners may assign the platform_owner role")

        member = self.orgs.get_membership_by_id(organization.id, member_id)
        if member is None:
            raise NotFoundError("Organization member not found")

        role = self.rbac.get_role_by_slug(role_slug, organization_id=organization.id)
        if role is None:
            raise NotFoundError(f"Role '{role_slug}' was not found")

        member.role_id = role.id
        self.audit.log(
            organization_id=organization.id,
            actor_user_id=actor_user.id,
            action="organization.member_role_updated",
            resource_type="organization_member",
            resource_id=str(member.id),
            ip_address=ip_address,
            metadata={"role_slug": role.slug},
        )
        self.db.commit()
        loaded = self.orgs.get_membership_by_id(organization.id, member.id)
        assert loaded is not None
        return loaded

    def remove_member(
        self,
        *,
        organization: Organization,
        actor_user: User,
        member_id: UUID,
        ip_address: str | None,
    ) -> None:
        member = self.orgs.get_membership_by_id(organization.id, member_id)
        if member is None:
            raise NotFoundError("Organization member not found")
        if member.user_id == organization.owner_user_id:
            raise ConflictError("Cannot remove the primary owner of the organization", code="cannot_remove_owner")

        self.db.delete(member)
        self.audit.log(
            organization_id=organization.id,
            actor_user_id=actor_user.id,
            action="organization.member_removed",
            resource_type="organization_member",
            resource_id=str(member_id),
            ip_address=ip_address,
        )
        self.db.commit()

    def create_custom_role(
        self,
        *,
        organization: Organization,
        actor_user: User,
        actor_permissions: set[str],
        slug: str,
        name: str,
        description: str,
        permission_codes: list[str],
        ip_address: str | None,
    ) -> Role:
        if "platform:manage" not in actor_permissions:
            forbidden = RESTRICTED_PLATFORM_PERMISSIONS.intersection(permission_codes)
            if forbidden:
                raise AuthorizationError("Cannot grant restricted platform permissions in an organization role")

        existing = self.db.scalar(
            select(Role).where(
                ((Role.organization_id == organization.id) | (Role.organization_id.is_(None))) & (Role.slug == slug)
            )
        )
        if existing is not None:
            raise ConflictError(f"Role slug '{slug}' already exists", code="role_exists")

        perms = list(self.db.scalars(select(Permission).where(Permission.code.in_(permission_codes))).all())
        found_codes = {p.code for p in perms}
        missing = set(permission_codes) - found_codes
        if missing:
            raise NotFoundError(f"Unknown permission code(s): {', '.join(sorted(missing))}")

        role = Role(
            organization_id=organization.id,
            slug=slug,
            name=name.strip(),
            description=description.strip(),
            is_system=False,
        )
        self.db.add(role)
        self.db.flush()

        for perm in perms:
            self.db.add(RolePermission(role_id=role.id, permission_id=perm.id))

        self.audit.log(
            organization_id=organization.id,
            actor_user_id=actor_user.id,
            action="rbac.role_created",
            resource_type="role",
            resource_id=str(role.id),
            ip_address=ip_address,
            metadata={"slug": role.slug, "permissions": sorted(found_codes)},
        )
        self.db.commit()
        return role
