"""Authentication, session lifecycle, verification, password reset, and MFA service."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import re
import secrets
from uuid import UUID

from sqlalchemy.orm import Session as OrmSession

from app.core.config import get_settings
from app.core.exceptions import AuthenticationError, ConflictError, NotFoundError
from app.core.logging import get_logger
from app.core.security import (
    build_totp_uri,
    create_access_token,
    decrypt_secret,
    encrypt_secret,
    generate_csrf_token,
    generate_opaque_token,
    generate_totp_secret,
    hash_password,
    hash_token,
    password_needs_rehash,
    verify_password,
    verify_totp_code,
)
from app.models.organization import OrganizationMember
from app.models.session import Session
from app.models.user import AuthToken, User
from app.repositories.phase1 import (
    AuditRepository,
    AuthTokenRepository,
    OrganizationRepository,
    RbacRepository,
    SessionRepository,
    UserRepository,
)

logger = get_logger(__name__)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _slugify(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", value.lower().strip()).strip("-")
    return cleaned[:48] or "org"


@dataclass(frozen=True)
class AuthTokensBundle:
    user: User
    membership: OrganizationMember
    session: Session
    access_token: str
    refresh_token: str
    csrf_token: str
    verification_token_preview: str | None = None


class AuthService:
    def __init__(self, db: OrmSession) -> None:
        self.db = db
        self.settings = get_settings()
        self.users = UserRepository(db)
        self.orgs = OrganizationRepository(db)
        self.rbac = RbacRepository(db)
        self.sessions = SessionRepository(db)
        self.tokens = AuthTokenRepository(db)
        self.audit = AuditRepository(db)

    def _build_unique_slug(self, base_name: str) -> str:
        candidate = _slugify(base_name)
        if self.orgs.get_by_slug(candidate) is None:
            return candidate
        for _ in range(5):
            suffixed = f"{candidate}-{secrets.token_hex(3)}"
            if self.orgs.get_by_slug(suffixed) is None:
                return suffixed
        return f"org-{secrets.token_hex(6)}"

    def _create_session_bundle(
        self,
        *,
        user: User,
        membership: OrganizationMember,
        ip_address: str | None,
        user_agent: str | None,
        verification_preview: str | None = None,
    ) -> AuthTokensBundle:
        raw_refresh = generate_opaque_token(48)
        csrf_token = generate_csrf_token()
        now = _utc_now()
        sess = Session(
            user_id=user.id,
            organization_id=membership.organization_id,
            refresh_token_hash=hash_token(raw_refresh),
            ip_address=ip_address,
            user_agent=user_agent[:512] if user_agent else None,
            expires_at=now + timedelta(days=self.settings.REFRESH_TOKEN_EXPIRE_DAYS),
            last_used_at=now,
        )
        self.db.add(sess)
        self.db.flush()

        access_token = create_access_token(
            user_id=user.id,
            organization_id=membership.organization_id,
            session_id=sess.id,
            role_slug=membership.role.slug,
        )
        return AuthTokensBundle(
            user=user,
            membership=membership,
            session=sess,
            access_token=access_token,
            refresh_token=raw_refresh,
            csrf_token=csrf_token,
            verification_token_preview=verification_preview,
        )

    def register(
        self,
        *,
        email: str,
        full_name: str,
        password: str,
        organization_name: str | None,
        ip_address: str | None,
        user_agent: str | None,
    ) -> AuthTokensBundle:
        if self.users.get_by_email(email) is not None:
            raise ConflictError("An account with this email already exists", code="email_exists")

        customer_role = self.rbac.get_role_by_slug("customer")
        if customer_role is None:
            raise RuntimeError("System RBAC roles are not seeded")

        user = self.users.create(
            email=email,
            full_name=full_name,
            password_hash=hash_password(password),
            email_verified=False,
        )
        org_title = (organization_name or f"{full_name.strip()} Organization").strip()
        org = self.orgs.create(
            name=org_title,
            slug=self._build_unique_slug(org_title),
            account_type="customer",
            owner_user_id=user.id,
        )
        membership = OrganizationMember(
            organization_id=org.id,
            user_id=user.id,
            role_id=customer_role.id,
            is_default=True,
            joined_at=_utc_now(),
        )
        self.db.add(membership)
        self.db.flush()

        raw_verify = generate_opaque_token(32)
        self.db.add(
            AuthToken(
                user_id=user.id,
                purpose="email_verification",
                token_hash=hash_token(raw_verify),
                expires_at=_utc_now() + timedelta(hours=24),
            )
        )

        # Reload membership with role & permissions
        loaded_membership = self.orgs.get_membership(org.id, user.id)
        assert loaded_membership is not None

        preview = raw_verify if self.settings.APP_ENV in ("development", "test") else None
        bundle = self._create_session_bundle(
            user=user,
            membership=loaded_membership,
            ip_address=ip_address,
            user_agent=user_agent,
            verification_preview=preview,
        )
        self.audit.log(
            organization_id=org.id,
            actor_user_id=user.id,
            action="auth.register",
            resource_type="user",
            resource_id=str(user.id),
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={"organization_slug": org.slug},
        )
        self.db.commit()
        logger.info("user_registered", user_id=str(user.id), organization_id=str(org.id))
        return bundle

    def login(
        self,
        *,
        email: str,
        password: str,
        totp_code: str | None,
        ip_address: str | None,
        user_agent: str | None,
    ) -> AuthTokensBundle:
        user = self.users.get_by_email(email)
        now = _utc_now()

        if user is None:
            self.audit.log(
                organization_id=None,
                actor_user_id=None,
                action="auth.login_failed",
                resource_type="user",
                status="failure",
                ip_address=ip_address,
                user_agent=user_agent,
                metadata={"reason": "unknown_account"},
            )
            self.db.commit()
            raise AuthenticationError("Invalid email or password", code="invalid_credentials")

        if user.locked_until is not None and _ensure_utc(user.locked_until) > now:
            self.audit.log(
                organization_id=None,
                actor_user_id=user.id,
                action="auth.login_locked",
                resource_type="user",
                resource_id=str(user.id),
                status="failure",
                ip_address=ip_address,
                user_agent=user_agent,
            )
            self.db.commit()
            raise AuthenticationError(
                "Account temporarily locked due to repeated failed login attempts",
                code="account_locked",
            )

        if not verify_password(password, user.password_hash):
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= self.settings.LOGIN_MAX_ATTEMPTS:
                user.locked_until = now + timedelta(minutes=self.settings.LOGIN_LOCKOUT_MINUTES)
            self.audit.log(
                organization_id=None,
                actor_user_id=user.id,
                action="auth.login_failed",
                resource_type="user",
                resource_id=str(user.id),
                status="failure",
                ip_address=ip_address,
                user_agent=user_agent,
                metadata={"failed_attempts": user.failed_login_attempts},
            )
            self.db.commit()
            raise AuthenticationError("Invalid email or password", code="invalid_credentials")

        if not user.is_active:
            raise AuthenticationError("Account is disabled", code="account_disabled")

        if user.mfa_enabled:
            if not totp_code:
                raise AuthenticationError("Multi-factor authentication code required", code="mfa_required")
            secret = decrypt_secret(user.mfa_secret_encrypted or "")
            if not secret or not verify_totp_code(secret, totp_code):
                user.failed_login_attempts += 1
                self.audit.log(
                    organization_id=None,
                    actor_user_id=user.id,
                    action="auth.mfa_failed",
                    resource_type="user",
                    resource_id=str(user.id),
                    status="failure",
                    ip_address=ip_address,
                    user_agent=user_agent,
                )
                self.db.commit()
                raise AuthenticationError("Invalid MFA verification code", code="invalid_mfa_code")

        if password_needs_rehash(user.password_hash):
            user.password_hash = hash_password(password)

        user.failed_login_attempts = 0
        user.locked_until = None
        user.last_login_at = now
        user.last_login_ip = ip_address

        memberships = self.orgs.list_user_memberships(user.id)
        if not memberships:
            raise AuthenticationError("No active organization membership found", code="no_organization")

        membership = memberships[0]
        bundle = self._create_session_bundle(
            user=user,
            membership=membership,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        self.audit.log(
            organization_id=membership.organization_id,
            actor_user_id=user.id,
            action="auth.login",
            resource_type="session",
            resource_id=str(bundle.session.id),
            ip_address=ip_address,
            user_agent=user_agent,
        )
        self.db.commit()
        logger.info("user_logged_in", user_id=str(user.id), organization_id=str(membership.organization_id))
        return bundle

    def refresh_session(
        self,
        *,
        raw_refresh_token: str,
        ip_address: str | None,
        user_agent: str | None,
    ) -> AuthTokensBundle:
        now = _utc_now()
        sess = self.sessions.get_by_refresh_hash(hash_token(raw_refresh_token))
        if sess is None:
            raise AuthenticationError("Invalid refresh session", code="invalid_session")

        if sess.revoked_at is not None:
            # Refresh token reuse detected -> revoke all sessions for safety
            self.sessions.revoke_all_for_user(sess.user_id, revoked_at=now)
            self.audit.log(
                organization_id=sess.organization_id,
                actor_user_id=sess.user_id,
                action="auth.refresh_reuse_detected",
                resource_type="session",
                resource_id=str(sess.id),
                status="failure",
                ip_address=ip_address,
                user_agent=user_agent,
            )
            self.db.commit()
            raise AuthenticationError("Session has been revoked", code="session_revoked")

        if _ensure_utc(sess.expires_at) <= now:
            sess.revoked_at = now
            self.db.commit()
            raise AuthenticationError("Session expired. Please log in again.", code="session_expired")

        user = self.users.get_by_id(sess.user_id)
        if user is None or not user.is_active:
            raise AuthenticationError("Account is unavailable", code="account_disabled")

        membership = self.orgs.get_membership(sess.organization_id, user.id)
        if membership is None:
            raise AuthenticationError("Organization membership is no longer active", code="no_organization")

        new_raw_refresh = generate_opaque_token(48)
        new_csrf = generate_csrf_token()
        sess.refresh_token_hash = hash_token(new_raw_refresh)
        sess.last_used_at = now
        sess.expires_at = now + timedelta(days=self.settings.REFRESH_TOKEN_EXPIRE_DAYS)

        access_token = create_access_token(
            user_id=user.id,
            organization_id=membership.organization_id,
            session_id=sess.id,
            role_slug=membership.role.slug,
        )
        self.db.commit()
        return AuthTokensBundle(
            user=user,
            membership=membership,
            session=sess,
            access_token=access_token,
            refresh_token=new_raw_refresh,
            csrf_token=new_csrf,
        )

    def logout(self, *, session: Session, user: User, ip_address: str | None, user_agent: str | None) -> None:
        if session.revoked_at is None:
            session.revoked_at = _utc_now()
        self.audit.log(
            organization_id=session.organization_id,
            actor_user_id=user.id,
            action="auth.logout",
            resource_type="session",
            resource_id=str(session.id),
            ip_address=ip_address,
            user_agent=user_agent,
        )
        self.db.commit()

    def switch_organization(
        self,
        *,
        user: User,
        session: Session,
        target_org_id: UUID,
        ip_address: str | None,
        user_agent: str | None,
    ) -> tuple[OrganizationMember, str]:
        membership = self.orgs.get_membership(target_org_id, user.id)
        if membership is None or membership.organization.deleted_at is not None:
            raise AuthenticationError("You are not a member of the target organization", code="org_access_denied")

        session.organization_id = target_org_id
        session.last_used_at = _utc_now()
        access_token = create_access_token(
            user_id=user.id,
            organization_id=target_org_id,
            session_id=session.id,
            role_slug=membership.role.slug,
        )
        self.audit.log(
            organization_id=target_org_id,
            actor_user_id=user.id,
            action="auth.switch_organization",
            resource_type="organization",
            resource_id=str(target_org_id),
            ip_address=ip_address,
            user_agent=user_agent,
        )
        self.db.commit()
        return membership, access_token

    def verify_email(self, *, raw_token: str, ip_address: str | None) -> User:
        now = _utc_now()
        token_record = self.tokens.get_valid_by_hash(hash_token(raw_token), "email_verification", now)
        if token_record is None:
            raise AuthenticationError("Invalid or expired verification token", code="invalid_token")

        user = self.users.get_by_id(token_record.user_id)
        if user is None:
            raise NotFoundError("User not found")

        token_record.used_at = now
        user.email_verified = True
        user.email_verified_at = now
        self.audit.log(
            organization_id=None,
            actor_user_id=user.id,
            action="auth.email_verified",
            resource_type="user",
            resource_id=str(user.id),
            ip_address=ip_address,
        )
        self.db.commit()
        return user

    def request_password_reset(self, *, email: str, ip_address: str | None) -> str | None:
        user = self.users.get_by_email(email)
        if user is None:
            return None

        raw_token = generate_opaque_token(32)
        self.db.add(
            AuthToken(
                user_id=user.id,
                purpose="password_reset",
                token_hash=hash_token(raw_token),
                expires_at=_utc_now() + timedelta(hours=1),
            )
        )
        self.audit.log(
            organization_id=None,
            actor_user_id=user.id,
            action="auth.password_reset_requested",
            resource_type="user",
            resource_id=str(user.id),
            ip_address=ip_address,
        )
        self.db.commit()
        return raw_token if self.settings.APP_ENV in ("development", "test") else None

    def confirm_password_reset(self, *, raw_token: str, new_password: str, ip_address: str | None) -> None:
        now = _utc_now()
        token_record = self.tokens.get_valid_by_hash(hash_token(raw_token), "password_reset", now)
        if token_record is None:
            raise AuthenticationError("Invalid or expired password reset token", code="invalid_token")

        user = self.users.get_by_id(token_record.user_id)
        if user is None:
            raise NotFoundError("User not found")

        token_record.used_at = now
        user.password_hash = hash_password(new_password)
        user.failed_login_attempts = 0
        user.locked_until = None
        self.sessions.revoke_all_for_user(user.id, revoked_at=now)
        self.audit.log(
            organization_id=None,
            actor_user_id=user.id,
            action="auth.password_reset_confirmed",
            resource_type="user",
            resource_id=str(user.id),
            ip_address=ip_address,
        )
        self.db.commit()

    def setup_mfa(self, *, user: User) -> tuple[str, str]:
        secret = generate_totp_secret()
        user.mfa_secret_encrypted = encrypt_secret(secret)
        self.db.commit()
        return secret, build_totp_uri(secret, user.email)

    def enable_mfa(self, *, user: User, organization_id: UUID, totp_code: str, ip_address: str | None) -> None:
        secret = decrypt_secret(user.mfa_secret_encrypted or "")
        if not secret or not verify_totp_code(secret, totp_code):
            raise AuthenticationError("Invalid TOTP verification code", code="invalid_mfa_code")
        user.mfa_enabled = True
        self.audit.log(
            organization_id=organization_id,
            actor_user_id=user.id,
            action="auth.mfa_enabled",
            resource_type="user",
            resource_id=str(user.id),
            ip_address=ip_address,
        )
        self.db.commit()

    def disable_mfa(
        self,
        *,
        user: User,
        organization_id: UUID,
        password: str,
        totp_code: str,
        ip_address: str | None,
    ) -> None:
        if not verify_password(password, user.password_hash):
            raise AuthenticationError("Invalid password", code="invalid_credentials")
        secret = decrypt_secret(user.mfa_secret_encrypted or "")
        if not secret or not verify_totp_code(secret, totp_code):
            raise AuthenticationError("Invalid TOTP verification code", code="invalid_mfa_code")
        user.mfa_enabled = False
        user.mfa_secret_encrypted = None
        self.audit.log(
            organization_id=organization_id,
            actor_user_id=user.id,
            action="auth.mfa_disabled",
            resource_type="user",
            resource_id=str(user.id),
            ip_address=ip_address,
        )
        self.db.commit()
