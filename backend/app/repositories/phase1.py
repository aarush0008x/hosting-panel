"""Repository layer for users, organizations, RBAC, sessions, and audit logs."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session as OrmSession, joinedload

from app.models.audit import AuditLog
from app.models.organization import Organization, OrganizationMember
from app.models.rbac import Permission, Role, RolePermission
from app.models.session import Session
from app.models.user import AuthToken, User


class UserRepository:
    def __init__(self, db: OrmSession) -> None:
        self.db = db

    def get_by_id(self, user_id: UUID) -> User | None:
        return self.db.scalar(select(User).where(User.id == user_id, User.deleted_at.is_(None)))

    def get_by_email(self, email: str) -> User | None:
        normalized = email.strip().lower()
        return self.db.scalar(select(User).where(User.email == normalized, User.deleted_at.is_(None)))

    def create(self, *, email: str, full_name: str, password_hash: str, email_verified: bool = False) -> User:
        user = User(
            email=email.strip().lower(),
            full_name=full_name.strip(),
            password_hash=password_hash,
            email_verified=email_verified,
        )
        self.db.add(user)
        self.db.flush()
        return user


class OrganizationRepository:
    def __init__(self, db: OrmSession) -> None:
        self.db = db

    def get_by_id(self, org_id: UUID) -> Organization | None:
        return self.db.scalar(
            select(Organization).where(Organization.id == org_id, Organization.deleted_at.is_(None))
        )

    def get_by_slug(self, slug: str) -> Organization | None:
        return self.db.scalar(
            select(Organization).where(Organization.slug == slug, Organization.deleted_at.is_(None))
        )

    def create(self, *, name: str, slug: str, account_type: str, owner_user_id: UUID | None) -> Organization:
        org = Organization(
            name=name.strip(),
            slug=slug,
            account_type=account_type,
            owner_user_id=owner_user_id,
        )
        self.db.add(org)
        self.db.flush()
        return org

    def list_user_memberships(self, user_id: UUID) -> list[OrganizationMember]:
        stmt = (
            select(OrganizationMember)
            .options(
                joinedload(OrganizationMember.organization),
                joinedload(OrganizationMember.role)
                .joinedload(Role.role_permissions)
                .joinedload(RolePermission.permission),
            )
            .join(Organization, Organization.id == OrganizationMember.organization_id)
            .where(OrganizationMember.user_id == user_id, Organization.deleted_at.is_(None))
            .order_by(OrganizationMember.is_default.desc(), OrganizationMember.created_at.asc())
        )
        return list(self.db.scalars(stmt).unique().all())

    def get_membership(self, organization_id: UUID, user_id: UUID) -> OrganizationMember | None:
        stmt = (
            select(OrganizationMember)
            .options(
                joinedload(OrganizationMember.organization),
                joinedload(OrganizationMember.role)
                .joinedload(Role.role_permissions)
                .joinedload(RolePermission.permission),
            )
            .where(
                OrganizationMember.organization_id == organization_id,
                OrganizationMember.user_id == user_id,
            )
        )
        return self.db.scalars(stmt).unique().first()

    def get_membership_by_id(self, organization_id: UUID, member_id: UUID) -> OrganizationMember | None:
        stmt = (
            select(OrganizationMember)
            .options(joinedload(OrganizationMember.user), joinedload(OrganizationMember.role))
            .where(
                OrganizationMember.id == member_id,
                OrganizationMember.organization_id == organization_id,
            )
        )
        return self.db.scalars(stmt).unique().first()

    def list_org_members(self, organization_id: UUID) -> list[OrganizationMember]:
        stmt = (
            select(OrganizationMember)
            .options(joinedload(OrganizationMember.user), joinedload(OrganizationMember.role))
            .join(User, User.id == OrganizationMember.user_id)
            .where(
                OrganizationMember.organization_id == organization_id,
                User.deleted_at.is_(None),
            )
            .order_by(OrganizationMember.created_at.asc())
        )
        return list(self.db.scalars(stmt).unique().all())


class RbacRepository:
    def __init__(self, db: OrmSession) -> None:
        self.db = db

    def get_role_by_slug(self, slug: str, organization_id: UUID | None = None) -> Role | None:
        if organization_id is not None:
            org_role = self.db.scalar(
                select(Role).where(Role.organization_id == organization_id, Role.slug == slug)
            )
            if org_role is not None:
                return org_role
        return self.db.scalar(select(Role).where(Role.organization_id.is_(None), Role.slug == slug))

    def list_roles_for_org(self, organization_id: UUID) -> list[Role]:
        stmt = (
            select(Role)
            .options(joinedload(Role.role_permissions).joinedload(RolePermission.permission))
            .where((Role.organization_id.is_(None)) | (Role.organization_id == organization_id))
            .order_by(Role.is_system.desc(), Role.name.asc())
        )
        return list(self.db.scalars(stmt).unique().all())

    def list_permissions(self) -> list[Permission]:
        return list(self.db.scalars(select(Permission).order_by(Permission.category.asc(), Permission.code.asc())).all())


class SessionRepository:
    def __init__(self, db: OrmSession) -> None:
        self.db = db

    def get_by_id(self, session_id: UUID) -> Session | None:
        return self.db.scalar(select(Session).where(Session.id == session_id))

    def get_by_refresh_hash(self, refresh_hash: str) -> Session | None:
        return self.db.scalar(select(Session).where(Session.refresh_token_hash == refresh_hash))

    def list_user_sessions(self, user_id: UUID) -> list[Session]:
        stmt = select(Session).where(Session.user_id == user_id).order_by(Session.created_at.desc())
        return list(self.db.scalars(stmt).all())

    def revoke_all_for_user(self, user_id: UUID, *, revoked_at: datetime, except_session_id: UUID | None = None) -> None:
        sessions = self.list_user_sessions(user_id)
        for sess in sessions:
            if sess.revoked_at is None and sess.id != except_session_id:
                sess.revoked_at = revoked_at


class AuthTokenRepository:
    def __init__(self, db: OrmSession) -> None:
        self.db = db

    def get_valid_by_hash(self, token_hash: str, purpose: str, now: datetime) -> AuthToken | None:
        return self.db.scalar(
            select(AuthToken).where(
                AuthToken.token_hash == token_hash,
                AuthToken.purpose == purpose,
                AuthToken.used_at.is_(None),
                AuthToken.expires_at > now,
            )
        )


class AuditRepository:
    def __init__(self, db: OrmSession) -> None:
        self.db = db

    def log(
        self,
        *,
        organization_id: UUID | None,
        actor_user_id: UUID | None,
        action: str,
        resource_type: str,
        resource_id: str | None = None,
        status: str = "success",
        ip_address: str | None = None,
        user_agent: str | None = None,
        metadata: dict | None = None,
    ) -> AuditLog:
        entry = AuditLog(
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            status=status,
            ip_address=ip_address,
            user_agent=user_agent[:512] if user_agent else None,
            metadata_json=metadata or {},
        )
        self.db.add(entry)
        return entry

    def list_logs(
        self,
        *,
        organization_id: UUID | None,
        action: str | None = None,
        resource_type: str | None = None,
        limit: int = 25,
        offset: int = 0,
    ) -> tuple[list[AuditLog], int]:
        conditions = []
        if organization_id is not None:
            conditions.append(AuditLog.organization_id == organization_id)
        if action:
            conditions.append(AuditLog.action == action)
        if resource_type:
            conditions.append(AuditLog.resource_type == resource_type)

        count_stmt = select(func.count(AuditLog.id))
        items_stmt = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).offset(offset)
        if conditions:
            count_stmt = count_stmt.where(*conditions)
            items_stmt = items_stmt.where(*conditions)

        total = int(self.db.scalar(count_stmt) or 0)
        items = list(self.db.scalars(items_stmt).all())
        return items, total
