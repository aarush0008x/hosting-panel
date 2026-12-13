"""SSL certificate management, Email hosting, and Tar-slip-safe Backup services."""

from datetime import datetime, timedelta, timezone
import hashlib
from pathlib import Path
import tarfile
from uuid import UUID

from cryptography import x509
from sqlalchemy import func, select
from sqlalchemy.orm import Session as OrmSession

from app.core.config import get_settings
from app.core.exceptions import AppException, AuthorizationError, ConflictError, NotFoundError
from app.core.security import hash_password
from app.models.hosting import (
    Backup,
    BackupSchedule,
    DnsRecord,
    DnsZone,
    Domain,
    EmailAccount,
    EmailForwarder,
    HostingAccount,
    HostingPackage,
    SslCertificate,
    Website,
)
from app.repositories.phase1 import AuditRepository
from app.schemas.phase5 import EmailDnsVerificationResponse, SslInspectResponse


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def inspect_pem_certificate(pem_text: str) -> SslInspectResponse:
    try:
        cert = x509.load_pem_x509_certificate(pem_text.encode("utf-8"))
    except ValueError as exc:
        raise AppException("Invalid PEM X.509 certificate", status_code=422, code="invalid_certificate") from exc

    san_domains: list[str] = []
    try:
        san = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        san_domains = [str(name) for name in san.get_values_for_type(x509.DNSName)]
    except x509.ExtensionNotFound:
        pass

    return SslInspectResponse(
        subject=cert.subject.rfc4514_string(),
        issuer=cert.issuer.rfc4514_string(),
        serial_number=hex(cert.serial_number),
        not_valid_before=cert.not_valid_before_utc,
        not_valid_after=cert.not_valid_after_utc,
        san_domains=san_domains,
    )


class SslEmailBackupService:
    def __init__(self, db: OrmSession) -> None:
        self.db = db
        self.settings = get_settings()
        self.audit = AuditRepository(db)

    def _get_scoped_domain(self, domain_id: UUID, *, organization_id: UUID, is_platform: bool) -> Domain:
        dom = self.db.scalar(select(Domain).where(Domain.id == domain_id, Domain.deleted_at.is_(None)))
        if dom is None:
            raise NotFoundError("Domain not found")
        if not is_platform and dom.organization_id != organization_id:
            raise AuthorizationError("Cross-organization domain access is prohibited")
        return dom

    # --- SSL ---
    def list_certificates(self, *, organization_id: UUID, is_platform: bool) -> list[tuple[SslCertificate, str]]:
        stmt = (
            select(SslCertificate, Domain.domain_name)
            .join(Domain, Domain.id == SslCertificate.domain_id)
            .where(SslCertificate.deleted_at.is_(None))
        )
        if not is_platform:
            stmt = stmt.where(SslCertificate.organization_id == organization_id)
        rows = self.db.execute(stmt.order_by(SslCertificate.created_at.desc())).all()
        return [(row[0], row[1]) for row in rows]

    def issue_certificate(
        self,
        *,
        organization_id: UUID,
        is_platform: bool,
        actor_user_id: UUID,
        domain_id: UUID,
        issuer: str,
        ip_client: str | None,
    ) -> tuple[SslCertificate, str]:
        dom = self._get_scoped_domain(domain_id, organization_id=organization_id, is_platform=is_platform)
        acme_ready = bool(self.settings.ACME_EMAIL and self.settings.ACME_WEBROOT)
        status_val = "acme_queued" if acme_ready else "acme_unconfigured"
        cert = SslCertificate(
            organization_id=dom.organization_id,
            domain_id=dom.id,
            issuer=issuer,
            status=status_val,
            expires_at=_utc_now() + timedelta(days=90) if acme_ready else None,
        )
        self.db.add(cert)
        self.db.flush()
        self.audit.log(
            organization_id=dom.organization_id,
            actor_user_id=actor_user_id,
            action="ssl.requested",
            resource_type="ssl_certificate",
            resource_id=str(cert.id),
            ip_address=ip_client,
            metadata={"domain": dom.domain_name, "status": status_val},
        )
        self.db.commit()
        self.db.refresh(cert)
        return cert, dom.domain_name

    def renew_certificate(
        self,
        *,
        cert_id: UUID,
        organization_id: UUID,
        is_platform: bool,
        actor_user_id: UUID,
        ip_client: str | None,
    ) -> tuple[SslCertificate, str]:
        cert = self.db.scalar(select(SslCertificate).where(SslCertificate.id == cert_id, SslCertificate.deleted_at.is_(None)))
        if cert is None:
            raise NotFoundError("Certificate not found")
        if not is_platform and cert.organization_id != organization_id:
            raise AuthorizationError("Cross-organization SSL access is prohibited")
        dom = self.db.scalar(select(Domain).where(Domain.id == cert.domain_id))
        acme_ready = bool(self.settings.ACME_EMAIL and self.settings.ACME_WEBROOT)
        cert.status = "acme_queued" if acme_ready else "acme_unconfigured"
        if acme_ready:
            cert.expires_at = _utc_now() + timedelta(days=90)
        self.audit.log(
            organization_id=cert.organization_id,
            actor_user_id=actor_user_id,
            action="ssl.renewal_requested",
            resource_type="ssl_certificate",
            resource_id=str(cert.id),
            ip_address=ip_client,
        )
        self.db.commit()
        self.db.refresh(cert)
        return cert, dom.domain_name if dom else ""

    # --- Email ---
    def list_mailboxes(self, *, organization_id: UUID, is_platform: bool) -> list[EmailAccount]:
        stmt = select(EmailAccount).where(EmailAccount.deleted_at.is_(None))
        if not is_platform:
            stmt = stmt.where(EmailAccount.organization_id == organization_id)
        return list(self.db.scalars(stmt.order_by(EmailAccount.created_at.desc())).all())

    def create_mailbox(
        self,
        *,
        organization_id: UUID,
        is_platform: bool,
        actor_user_id: UUID,
        domain_id: UUID,
        local_part: str,
        password: str,
        quota_mb: int,
        ip_client: str | None,
    ) -> EmailAccount:
        dom = self._get_scoped_domain(domain_id, organization_id=organization_id, is_platform=is_platform)
        address = f"{local_part.strip().lower()}@{dom.domain_name}"
        if self.db.scalar(select(EmailAccount).where(EmailAccount.address == address, EmailAccount.deleted_at.is_(None))) is not None:
            raise ConflictError("Email address already exists")

        # Enforce website/account email quota when linked
        if dom.website_id:
            site = self.db.scalar(select(Website).where(Website.id == dom.website_id))
            if site:
                acc = self.db.scalar(select(HostingAccount).where(HostingAccount.id == site.hosting_account_id))
                if acc:
                    pkg = self.db.scalar(select(HostingPackage).where(HostingPackage.id == acc.package_id))
                    if pkg and pkg.max_email_accounts > 0:
                        used = int(
                            self.db.scalar(
                                select(func.count(EmailAccount.id)).where(
                                    EmailAccount.organization_id == dom.organization_id,
                                    EmailAccount.deleted_at.is_(None),
                                )
                            )
                            or 0
                        )
                        if used >= pkg.max_email_accounts:
                            raise AppException("Mailbox quota exceeded for package", status_code=403, code="quota_exceeded")

        mailbox = EmailAccount(
            organization_id=dom.organization_id,
            domain_id=dom.id,
            address=address,
            password_hash=hash_password(password),
            quota_mb=quota_mb,
            status="active",
        )
        self.db.add(mailbox)
        self.db.flush()
        self.audit.log(
            organization_id=dom.organization_id,
            actor_user_id=actor_user_id,
            action="email.mailbox_created",
            resource_type="email_account",
            resource_id=str(mailbox.id),
            ip_address=ip_client,
            metadata={"address": address},
        )
        self.db.commit()
        self.db.refresh(mailbox)
        return mailbox

    def list_forwarders(self, *, organization_id: UUID, is_platform: bool) -> list[EmailForwarder]:
        stmt = select(EmailForwarder)
        if not is_platform:
            stmt = stmt.where(EmailForwarder.organization_id == organization_id)
        return list(self.db.scalars(stmt.order_by(EmailForwarder.created_at.desc())).all())

    def create_forwarder(
        self,
        *,
        organization_id: UUID,
        is_platform: bool,
        actor_user_id: UUID,
        domain_id: UUID,
        source_local_part: str,
        destination_address: str,
        ip_client: str | None,
    ) -> EmailForwarder:
        dom = self._get_scoped_domain(domain_id, organization_id=organization_id, is_platform=is_platform)
        src = f"{source_local_part.strip().lower()}@{dom.domain_name}"
        dest = destination_address.strip().lower()
        existing = self.db.scalar(
            select(EmailForwarder).where(
                EmailForwarder.organization_id == dom.organization_id,
                EmailForwarder.source_address == src,
                EmailForwarder.destination_address == dest,
            )
        )
        if existing is not None:
            raise ConflictError("Forwarder already exists")
        fwd = EmailForwarder(
            organization_id=dom.organization_id,
            domain_id=dom.id,
            source_address=src,
            destination_address=dest,
        )
        self.db.add(fwd)
        self.db.flush()
        self.audit.log(
            organization_id=dom.organization_id,
            actor_user_id=actor_user_id,
            action="email.forwarder_created",
            resource_type="email_forwarder",
            resource_id=str(fwd.id),
            ip_address=ip_client,
        )
        self.db.commit()
        self.db.refresh(fwd)
        return fwd

    def verify_email_dns(
        self, *, domain_id: UUID, organization_id: UUID, is_platform: bool
    ) -> EmailDnsVerificationResponse:
        dom = self._get_scoped_domain(domain_id, organization_id=organization_id, is_platform=is_platform)
        zone = self.db.scalar(
            select(DnsZone).where(
                DnsZone.zone_name == dom.domain_name,
                DnsZone.organization_id == dom.organization_id,
                DnsZone.deleted_at.is_(None),
            )
        )
        if zone is None:
            return EmailDnsVerificationResponse(
                domain_name=dom.domain_name,
                zone_present=False,
                has_mx=False,
                has_spf=False,
                has_dkim=False,
                has_dmarc=False,
                recommendations=[
                    f"Create a DNS zone for {dom.domain_name}",
                    "Add MX, SPF (v=spf1), DKIM (_domainkey TXT), and DMARC (_dmarc TXT) records for deliverability.",
                ],
            )
        records = list(self.db.scalars(select(DnsRecord).where(DnsRecord.zone_id == zone.id)).all())
        has_mx = any(r.record_type == "MX" for r in records)
        has_spf = any(r.record_type == "TXT" and "v=spf1" in r.content.lower() for r in records)
        has_dkim = any(r.record_type == "TXT" and "_domainkey" in r.name.lower() for r in records)
        has_dmarc = any(r.record_type == "TXT" and "_dmarc" in r.name.lower() and "v=dmarc1" in r.content.lower() for r in records)
        recs: list[str] = []
        if not has_mx:
            recs.append("Add an MX record pointing to your mail exchanger.")
        if not has_spf:
            recs.append("Add a TXT SPF record (e.g. v=spf1 mx -all) to prevent spoofing.")
        if not has_dkim:
            recs.append("Publish a DKIM public key TXT record under selector._domainkey.")
        if not has_dmarc:
            recs.append("Add a _dmarc TXT record (e.g. v=DMARC1; p=quarantine;) for abuse reporting.")
        return EmailDnsVerificationResponse(
            domain_name=dom.domain_name,
            zone_present=True,
            has_mx=has_mx,
            has_spf=has_spf,
            has_dkim=has_dkim,
            has_dmarc=has_dmarc,
            recommendations=recs,
        )

    # --- Backups ---
    def list_backups(self, *, organization_id: UUID, is_platform: bool) -> list[Backup]:
        stmt = select(Backup).where(Backup.deleted_at.is_(None))
        if not is_platform:
            stmt = stmt.where(Backup.organization_id == organization_id)
        return list(self.db.scalars(stmt.order_by(Backup.created_at.desc())).all())

    def create_backup(
        self,
        *,
        organization_id: UUID,
        is_platform: bool,
        actor_user_id: UUID,
        hosting_account_id: UUID,
        backup_type: str,
        ip_client: str | None,
    ) -> Backup:
        account = self.db.scalar(
            select(HostingAccount).where(HostingAccount.id == hosting_account_id, HostingAccount.deleted_at.is_(None))
        )
        if account is None:
            raise NotFoundError("Hosting account not found")
        if not is_platform and account.organization_id != organization_id:
            raise AuthorizationError("Cross-organization backup access is prohibited")

        websites = list(
            self.db.scalars(
                select(Website).where(Website.hosting_account_id == account.id, Website.deleted_at.is_(None))
            ).all()
        )
        backup_dir = Path(self.settings.BACKUP_ROOT).resolve() / str(account.organization_id)
        backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        archive_path = backup_dir / f"{account.system_username}-{stamp}.tar.gz"

        with tarfile.open(archive_path, "w:gz") as tf:
            for site in websites:
                site_dir = Path(self.settings.HOSTING_ROOT).resolve() / str(site.organization_id) / str(site.id)
                if site_dir.exists():
                    tf.add(site_dir, arcname=str(site.id))

        digest = hashlib.sha256(archive_path.read_bytes()).hexdigest()
        size_bytes = archive_path.stat().st_size

        row = Backup(
            organization_id=account.organization_id,
            hosting_account_id=account.id,
            backup_type=backup_type,
            status="completed",
            storage_uri=str(archive_path),
            checksum_sha256=digest,
            size_bytes=size_bytes,
        )
        self.db.add(row)
        self.db.flush()
        self.audit.log(
            organization_id=account.organization_id,
            actor_user_id=actor_user_id,
            action="backup.created",
            resource_type="backup",
            resource_id=str(row.id),
            ip_address=ip_client,
            metadata={"size_bytes": size_bytes, "sha256": digest},
        )
        self.db.commit()
        self.db.refresh(row)
        return row

    def restore_backup(
        self,
        *,
        backup_id: UUID,
        organization_id: UUID,
        is_platform: bool,
        actor_user_id: UUID,
        ip_client: str | None,
    ) -> Backup:
        row = self.db.scalar(select(Backup).where(Backup.id == backup_id, Backup.deleted_at.is_(None)))
        if row is None:
            raise NotFoundError("Backup not found")
        if not is_platform and row.organization_id != organization_id:
            raise AuthorizationError("Cross-organization restore is prohibited")
        if not row.storage_uri or not Path(row.storage_uri).exists():
            raise NotFoundError("Backup archive file missing from storage")

        archive_path = Path(row.storage_uri)
        actual_sha = hashlib.sha256(archive_path.read_bytes()).hexdigest()
        if row.checksum_sha256 and actual_sha != row.checksum_sha256:
            raise AppException("Backup integrity checksum mismatch", status_code=409, code="checksum_mismatch")

        target_root = (Path(self.settings.HOSTING_ROOT).resolve() / str(row.organization_id)).resolve()
        target_root.mkdir(parents=True, exist_ok=True)
        with tarfile.open(archive_path, "r:gz") as tf:
            for member in tf.getmembers():
                if member.issym() or member.islnk():
                    raise AuthorizationError("Symlink entries in backup archive are prohibited")
                member_path = (target_root / member.name).resolve()
                try:
                    member_path.relative_to(target_root)
                except ValueError as exc:
                    raise AuthorizationError("Unsafe archive path detected during restore") from exc
            tf.extractall(target_root, filter="data")

        self.audit.log(
            organization_id=row.organization_id,
            actor_user_id=actor_user_id,
            action="backup.restored",
            resource_type="backup",
            resource_id=str(row.id),
            ip_address=ip_client,
        )
        self.db.commit()
        return row

    def list_schedules(self, *, organization_id: UUID, is_platform: bool) -> list[BackupSchedule]:
        stmt = select(BackupSchedule)
        if not is_platform:
            stmt = stmt.where(BackupSchedule.organization_id == organization_id)
        return list(self.db.scalars(stmt.order_by(BackupSchedule.created_at.desc())).all())

    def create_schedule(
        self,
        *,
        organization_id: UUID,
        is_platform: bool,
        actor_user_id: UUID,
        hosting_account_id: UUID,
        frequency: str,
        retention_count: int,
        ip_client: str | None,
    ) -> BackupSchedule:
        account = self.db.scalar(
            select(HostingAccount).where(HostingAccount.id == hosting_account_id, HostingAccount.deleted_at.is_(None))
        )
        if account is None:
            raise NotFoundError("Hosting account not found")
        if not is_platform and account.organization_id != organization_id:
            raise AuthorizationError("Cross-organization backup schedule access is prohibited")
        sched = BackupSchedule(
            organization_id=account.organization_id,
            hosting_account_id=account.id,
            frequency=frequency,
            retention_count=retention_count,
            enabled=True,
        )
        self.db.add(sched)
        self.db.flush()
        self.audit.log(
            organization_id=account.organization_id,
            actor_user_id=actor_user_id,
            action="backup.schedule_created",
            resource_type="backup_schedule",
            resource_id=str(sched.id),
            ip_address=ip_client,
        )
        self.db.commit()
        self.db.refresh(sched)
        return sched
