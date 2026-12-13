"""Asymmetric Ed25519 commercial licensing issuance, validation, activation, and revocation."""

import base64
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import secrets
from uuid import UUID

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from sqlalchemy import func, select
from sqlalchemy.orm import Session as OrmSession

from app.core.config import get_settings
from app.core.exceptions import AppException, NotFoundError
from app.models.commercial import License, LicenseActivation
from app.models.organization import Organization
from app.repositories.phase1 import AuditRepository
from app.schemas.phase6_7 import LicenseValidationResponse


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def _canonical_license_payload(
    *,
    license_key_id: str,
    organization_id: UUID,
    tier: str,
    max_servers: int,
    entitlements: dict,
    expires_at: datetime,
) -> bytes:
    payload = {
        "license_key_id": license_key_id,
        "organization_id": str(organization_id),
        "tier": tier,
        "max_servers": max_servers,
        "entitlements": entitlements,
        "expires_at": _ensure_utc(expires_at).isoformat(),
    }
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


class LicensingService:
    def __init__(self, db: OrmSession) -> None:
        self.db = db
        self.settings = get_settings()
        self.audit = AuditRepository(db)

    def _ensure_keypair(self) -> tuple[Path, Path]:
        priv_path = Path(self.settings.LICENSE_PRIVATE_KEY_PATH)
        pub_path = Path(self.settings.LICENSE_PUBLIC_KEY_PATH)
        priv_path.parent.mkdir(parents=True, exist_ok=True)
        pub_path.parent.mkdir(parents=True, exist_ok=True)

        if not priv_path.exists():
            private_key = Ed25519PrivateKey.generate()
            priv_pem = private_key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.NoEncryption(),
            )
            priv_path.write_bytes(priv_pem)
            pub_pem = private_key.public_key().public_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PublicFormat.SubjectPublicKeyInfo,
            )
            pub_path.write_bytes(pub_pem)
        elif not pub_path.exists():
            private_key = serialization.load_pem_private_key(priv_path.read_bytes(), password=None)
            pub_pem = private_key.public_key().public_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PublicFormat.SubjectPublicKeyInfo,
            )
            pub_path.write_bytes(pub_pem)
        return priv_path, pub_path

    def get_public_key_pem(self) -> str:
        _, pub_path = self._ensure_keypair()
        return pub_path.read_text(encoding="utf-8")

    def _sign(self, message: bytes) -> str:
        priv_path, _ = self._ensure_keypair()
        key = serialization.load_pem_private_key(priv_path.read_bytes(), password=None)
        assert isinstance(key, Ed25519PrivateKey)
        sig = key.sign(message)
        return base64.urlsafe_b64encode(sig).decode("ascii")

    def verify_signature(self, lic: License) -> bool:
        _, pub_path = self._ensure_keypair()
        pub_key = serialization.load_pem_public_key(pub_path.read_bytes())
        assert isinstance(pub_key, Ed25519PublicKey)
        msg = _canonical_license_payload(
            license_key_id=lic.license_key_id,
            organization_id=lic.organization_id,
            tier=lic.tier,
            max_servers=lic.max_servers,
            entitlements=lic.entitlements_json,
            expires_at=lic.expires_at,
        )
        try:
            pub_key.verify(base64.urlsafe_b64decode(lic.signature.encode("ascii")), msg)
            return True
        except (InvalidSignature, ValueError):
            return False

    def list_licenses(self) -> list[License]:
        return list(self.db.scalars(select(License).order_by(License.created_at.desc())).all())

    def issue_license(
        self,
        *,
        actor_user_id: UUID,
        organization_id: UUID,
        tier: str,
        max_servers: int,
        valid_days: int,
        entitlements: dict,
        ip_client: str | None,
    ) -> License:
        org = self.db.scalar(select(Organization).where(Organization.id == organization_id, Organization.deleted_at.is_(None)))
        if org is None:
            raise NotFoundError("Target organization not found")

        expires_at = _utc_now() + timedelta(days=valid_days)
        key_id = f"LIC-{secrets.token_hex(6).upper()}"
        msg = _canonical_license_payload(
            license_key_id=key_id,
            organization_id=org.id,
            tier=tier,
            max_servers=max_servers,
            entitlements=entitlements,
            expires_at=expires_at,
        )
        sig = self._sign(msg)
        lic = License(
            organization_id=org.id,
            license_key_id=key_id,
            tier=tier,
            max_servers=max_servers,
            entitlements_json=entitlements,
            signature=sig,
            is_revoked=False,
            expires_at=expires_at,
        )
        self.db.add(lic)
        self.db.flush()
        self.audit.log(
            organization_id=org.id,
            actor_user_id=actor_user_id,
            action="license.issued",
            resource_type="license",
            resource_id=str(lic.id),
            ip_address=ip_client,
            metadata={"license_key_id": key_id, "tier": tier, "max_servers": max_servers},
        )
        self.db.commit()
        self.db.refresh(lic)
        return lic

    def revoke_license(self, *, license_id: UUID, actor_user_id: UUID, ip_client: str | None) -> License:
        lic = self.db.scalar(select(License).where(License.id == license_id))
        if lic is None:
            raise NotFoundError("License not found")
        lic.is_revoked = True
        self.audit.log(
            organization_id=lic.organization_id,
            actor_user_id=actor_user_id,
            action="license.revoked",
            resource_type="license",
            resource_id=str(lic.id),
            ip_address=ip_client,
            metadata={"license_key_id": lic.license_key_id},
        )
        self.db.commit()
        self.db.refresh(lic)
        return lic

    def validate_license(self, *, license_key_id: str) -> LicenseValidationResponse:
        lic = self.db.scalar(select(License).where(License.license_key_id == license_key_id.strip()))
        if lic is None:
            raise NotFoundError("License key not found")

        sig_ok = self.verify_signature(lic)
        now = _utc_now()
        exp = _ensure_utc(lic.expires_at)
        grace_until = exp + timedelta(hours=self.settings.LICENSE_GRACE_PERIOD_HOURS)
        in_grace = exp <= now < grace_until and not lic.is_revoked and sig_ok

        if not sig_ok:
            valid, reason = False, "Cryptographic signature invalid"
        elif lic.is_revoked:
            valid, reason = False, "License has been revoked"
        elif now < exp:
            valid, reason = True, "License active"
        elif in_grace:
            valid, reason = True, "License expired; operating inside grace period"
        else:
            valid, reason = False, "License expired beyond grace period"

        return LicenseValidationResponse(
            valid=valid,
            signature_verified=sig_ok,
            license_key_id=lic.license_key_id,
            tier=lic.tier,
            max_servers=lic.max_servers,
            is_revoked=lic.is_revoked,
            in_grace_period=in_grace,
            grace_until=grace_until,
            expires_at=exp,
            reason=reason,
        )

    def activate_license(
        self,
        *,
        license_key_id: str,
        server_fingerprint: str,
        hostname: str,
        ip_client: str | None,
    ) -> LicenseActivation:
        validation = self.validate_license(license_key_id=license_key_id)
        if not validation.valid:
            raise AppException(validation.reason, status_code=403, code="license_invalid")

        lic = self.db.scalar(select(License).where(License.license_key_id == license_key_id.strip()))
        assert lic is not None
        now = _utc_now()

        existing = self.db.scalar(
            select(LicenseActivation).where(
                LicenseActivation.license_id == lic.id,
                LicenseActivation.server_fingerprint == server_fingerprint,
            )
        )
        if existing is not None:
            existing.hostname = hostname
            existing.last_validated_at = now
            existing.status = "active"
            self.db.commit()
            self.db.refresh(existing)
            return existing

        active_count = int(
            self.db.scalar(
                select(func.count(LicenseActivation.id)).where(
                    LicenseActivation.license_id == lic.id,
                    LicenseActivation.status == "active",
                )
            )
            or 0
        )
        if active_count >= lic.max_servers:
            raise AppException("License server activation limit reached", status_code=403, code="server_limit_reached")

        act = LicenseActivation(
            license_id=lic.id,
            server_fingerprint=server_fingerprint,
            hostname=hostname,
            status="active",
            last_validated_at=now,
        )
        self.db.add(act)
        self.audit.log(
            organization_id=lic.organization_id,
            actor_user_id=None,
            action="license.activated",
            resource_type="license",
            resource_id=str(lic.id),
            ip_address=ip_client,
            metadata={"hostname": hostname, "fingerprint": server_fingerprint},
        )
        self.db.commit()
        self.db.refresh(act)
        return act

    def list_activations(self, *, license_id: UUID) -> list[LicenseActivation]:
        return list(
            self.db.scalars(
                select(LicenseActivation)
                .where(LicenseActivation.license_id == license_id)
                .order_by(LicenseActivation.last_validated_at.desc())
            ).all()
        )
