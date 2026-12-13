"""Hosting packages, accounts, websites, domains, and jailed filesystem operations."""

from datetime import datetime, timezone
from pathlib import Path
import shutil
import stat
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session as OrmSession

from app.core.config import get_settings
from app.core.exceptions import AppException, AuthorizationError, ConflictError, NotFoundError
from app.models.hosting import Customer, Domain, HostingAccount, HostingPackage, Website
from app.models.organization import Organization
from app.repositories.phase1 import AuditRepository
from app.schemas.phase3 import FileEntryResponse


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def render_nginx_vhost(domain: str, document_root: str, php_version: str) -> str:
    return (
        f"server {{\n"
        f"    listen 80;\n"
        f"    server_name {domain};\n"
        f"    root {document_root};\n"
        f"    index index.php index.html;\n\n"
        f"    location / {{\n"
        f"        try_files $uri $uri/ /index.php?$query_string;\n"
        f"    }}\n\n"
        f"    location ~ \\.php$ {{\n"
        f"        include fastcgi_params;\n"
        f"        fastcgi_pass unix:/run/php/php{php_version}-fpm.sock;\n"
        f"        fastcgi_param SCRIPT_FILENAME $document_root$fastcgi_script_name;\n"
        f"    }}\n"
        f"}}\n"
    )


def resolve_jailed_path(jail_root: Path, relative_path: str, *, allow_root: bool = False) -> Path:
    if "\x00" in relative_path:
        raise AuthorizationError("Invalid null byte in path", code="invalid_path")
    cleaned = relative_path.strip().lstrip("/\\")
    if not cleaned:
        if allow_root:
            return jail_root.resolve()
        raise AuthorizationError("Target path cannot be empty", code="invalid_path")

    base = jail_root.resolve()
    candidate = (base / cleaned).resolve()
    try:
        candidate.relative_to(base)
    except ValueError as exc:
        raise AuthorizationError("Directory traversal outside website root is prohibited", code="path_traversal") from exc
    return candidate


class HostingService:
    def __init__(self, db: OrmSession) -> None:
        self.db = db
        self.settings = get_settings()
        self.audit = AuditRepository(db)

    def _website_jail(self, website: Website) -> Path:
        root = Path(self.settings.HOSTING_ROOT).resolve() / str(website.organization_id) / str(website.id) / "public_html"
        root.mkdir(parents=True, exist_ok=True)
        return root

    def _get_or_create_default_customer(self, org_id: UUID, fallback_email: str) -> Customer:
        cust = self.db.scalar(select(Customer).where(Customer.organization_id == org_id, Customer.deleted_at.is_(None)))
        if cust is not None:
            return cust
        org = self.db.scalar(select(Organization).where(Organization.id == org_id))
        cust = Customer(
            organization_id=org_id,
            company_name=org.name if org else "Default Organization",
            contact_email=fallback_email,
            status="active",
        )
        self.db.add(cust)
        self.db.flush()
        return cust

    # --- Packages ---
    def list_packages(self, *, organization_id: UUID, is_platform: bool) -> list[HostingPackage]:
        stmt = select(HostingPackage).where(HostingPackage.deleted_at.is_(None))
        if not is_platform:
            stmt = stmt.where(HostingPackage.organization_id == organization_id)
        return list(self.db.scalars(stmt.order_by(HostingPackage.created_at.desc())).all())

    def create_package(self, *, organization_id: UUID, actor_user_id: UUID, data: dict, ip_client: str | None) -> HostingPackage:
        dup = self.db.scalar(
            select(HostingPackage).where(
                HostingPackage.organization_id == organization_id,
                HostingPackage.name == data["name"].strip(),
                HostingPackage.deleted_at.is_(None),
            )
        )
        if dup is not None:
            raise ConflictError("A hosting package with this name already exists")
        pkg = HostingPackage(organization_id=organization_id, **data)
        self.db.add(pkg)
        self.db.flush()
        self.audit.log(
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            action="hosting.package_created",
            resource_type="hosting_package",
            resource_id=str(pkg.id),
            ip_address=ip_client,
        )
        self.db.commit()
        self.db.refresh(pkg)
        return pkg

    # --- Hosting Accounts ---
    def list_accounts(self, *, organization_id: UUID, is_platform: bool) -> list[HostingAccount]:
        stmt = select(HostingAccount).where(HostingAccount.deleted_at.is_(None))
        if not is_platform:
            stmt = stmt.where(HostingAccount.organization_id == organization_id)
        return list(self.db.scalars(stmt.order_by(HostingAccount.created_at.desc())).all())

    def create_account(
        self,
        *,
        organization_id: UUID,
        actor_user_id: UUID,
        actor_email: str,
        customer_id: UUID | None,
        package_id: UUID,
        server_id: UUID | None,
        system_username: str,
        ip_client: str | None,
    ) -> HostingAccount:
        if self.db.scalar(select(HostingAccount).where(HostingAccount.system_username == system_username)) is not None:
            raise ConflictError("System username is already in use")

        pkg = self.db.scalar(select(HostingPackage).where(HostingPackage.id == package_id, HostingPackage.deleted_at.is_(None)))
        if pkg is None or pkg.organization_id != organization_id:
            raise NotFoundError("Hosting package not found in organization")

        if customer_id is not None:
            cust = self.db.scalar(select(Customer).where(Customer.id == customer_id, Customer.deleted_at.is_(None)))
            if cust is None or cust.organization_id != organization_id:
                raise NotFoundError("Customer not found in organization")
        else:
            cust = self._get_or_create_default_customer(organization_id, actor_email)

        account = HostingAccount(
            organization_id=organization_id,
            customer_id=cust.id,
            package_id=pkg.id,
            server_id=server_id,
            system_username=system_username,
            status="active",
        )
        self.db.add(account)
        self.db.flush()
        self.audit.log(
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            action="hosting.account_created",
            resource_type="hosting_account",
            resource_id=str(account.id),
            ip_address=ip_client,
        )
        self.db.commit()
        self.db.refresh(account)
        return account

    def update_account_status(
        self,
        *,
        account_id: UUID,
        organization_id: UUID,
        is_platform: bool,
        actor_user_id: UUID,
        status: str,
        ip_client: str | None,
    ) -> HostingAccount:
        account = self.db.scalar(select(HostingAccount).where(HostingAccount.id == account_id, HostingAccount.deleted_at.is_(None)))
        if account is None:
            raise NotFoundError("Hosting account not found")
        if not is_platform and account.organization_id != organization_id:
            raise AuthorizationError("Access prohibited")
        account.status = status
        self.audit.log(
            organization_id=account.organization_id,
            actor_user_id=actor_user_id,
            action="hosting.account_status_updated",
            resource_type="hosting_account",
            resource_id=str(account.id),
            ip_address=ip_client,
            metadata={"status": status},
        )
        self.db.commit()
        self.db.refresh(account)
        return account

    # --- Websites & Domains ---
    def list_websites(self, *, organization_id: UUID, is_platform: bool) -> list[Website]:
        stmt = select(Website).where(Website.deleted_at.is_(None))
        if not is_platform:
            stmt = stmt.where(Website.organization_id == organization_id)
        return list(self.db.scalars(stmt.order_by(Website.created_at.desc())).all())

    def get_scoped_website(self, *, website_id: UUID, organization_id: UUID, is_platform: bool) -> Website:
        site = self.db.scalar(select(Website).where(Website.id == website_id, Website.deleted_at.is_(None)))
        if site is None:
            raise NotFoundError("Website not found")
        if not is_platform and site.organization_id != organization_id:
            raise AuthorizationError("Cross-organization website access is prohibited")
        return site

    def create_website(
        self,
        *,
        organization_id: UUID,
        actor_user_id: UUID,
        hosting_account_id: UUID,
        primary_domain: str,
        php_version: str,
        ip_client: str | None,
    ) -> Website:
        domain_lower = primary_domain.strip().lower()
        if self.db.scalar(select(Website).where(Website.primary_domain == domain_lower, Website.deleted_at.is_(None))) is not None:
            raise ConflictError("Website domain is already registered")
        if self.db.scalar(select(Domain).where(Domain.domain_name == domain_lower, Domain.deleted_at.is_(None))) is not None:
            raise ConflictError("Domain is already assigned")

        account = self.db.scalar(
            select(HostingAccount).where(HostingAccount.id == hosting_account_id, HostingAccount.deleted_at.is_(None))
        )
        if account is None or account.organization_id != organization_id:
            raise NotFoundError("Hosting account not found in organization")

        pkg = self.db.scalar(select(HostingPackage).where(HostingPackage.id == account.package_id))
        if pkg is not None:
            current_count = int(
                self.db.scalar(
                    select(func.count(Website.id)).where(
                        Website.hosting_account_id == account.id,
                        Website.deleted_at.is_(None),
                    )
                )
                or 0
            )
            if current_count >= pkg.max_websites:
                raise AppException("Hosting account has reached package website quota", status_code=403, code="quota_exceeded")

        site = Website(
            organization_id=organization_id,
            hosting_account_id=account.id,
            primary_domain=domain_lower,
            document_root=f"/var/www/{account.system_username}/{domain_lower}/public_html",
            php_version=php_version,
            status="active",
        )
        self.db.add(site)
        self.db.flush()

        # Provision sandboxed directory + default index.html
        jail = self._website_jail(site)
        index_file = jail / "index.html"
        if not index_file.exists():
            index_file.write_text(f"<h1>{domain_lower}</h1>\n<p>Provisioned by Hosting Panel.</p>\n", encoding="utf-8")

        self.db.add(
            Domain(
                organization_id=organization_id,
                website_id=site.id,
                domain_name=domain_lower,
                is_primary=True,
            )
        )
        self.audit.log(
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            action="hosting.website_created",
            resource_type="website",
            resource_id=str(site.id),
            ip_address=ip_client,
            metadata={"domain": domain_lower, "php_version": php_version},
        )
        self.db.commit()
        self.db.refresh(site)
        return site

    def update_website(
        self,
        *,
        website_id: UUID,
        organization_id: UUID,
        is_platform: bool,
        actor_user_id: UUID,
        php_version: str | None,
        status: str | None,
        ip_client: str | None,
    ) -> Website:
        site = self.get_scoped_website(website_id=website_id, organization_id=organization_id, is_platform=is_platform)
        if php_version is not None:
            site.php_version = php_version
        if status is not None:
            site.status = status
        self.audit.log(
            organization_id=site.organization_id,
            actor_user_id=actor_user_id,
            action="hosting.website_updated",
            resource_type="website",
            resource_id=str(site.id),
            ip_address=ip_client,
        )
        self.db.commit()
        self.db.refresh(site)
        return site

    def list_domains(self, *, organization_id: UUID, is_platform: bool) -> list[Domain]:
        stmt = select(Domain).where(Domain.deleted_at.is_(None))
        if not is_platform:
            stmt = stmt.where(Domain.organization_id == organization_id)
        return list(self.db.scalars(stmt.order_by(Domain.created_at.desc())).all())

    def create_domain(
        self,
        *,
        organization_id: UUID,
        actor_user_id: UUID,
        website_id: UUID | None,
        domain_name: str,
        is_primary: bool,
        ip_client: str | None,
    ) -> Domain:
        clean = domain_name.strip().lower()
        if self.db.scalar(select(Domain).where(Domain.domain_name == clean, Domain.deleted_at.is_(None))) is not None:
            raise ConflictError("Domain already exists")
        if website_id is not None:
            self.get_scoped_website(website_id=website_id, organization_id=organization_id, is_platform=False)
        dom = Domain(
            organization_id=organization_id,
            website_id=website_id,
            domain_name=clean,
            is_primary=is_primary,
        )
        self.db.add(dom)
        self.db.flush()
        self.audit.log(
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            action="domain.created",
            resource_type="domain",
            resource_id=str(dom.id),
            ip_address=ip_client,
            metadata={"domain": clean},
        )
        self.db.commit()
        self.db.refresh(dom)
        return dom

    # --- Sandboxed File Manager ---
    def list_files(
        self,
        *,
        website_id: UUID,
        organization_id: UUID,
        is_platform: bool,
        rel_path: str = "",
        query: str | None = None,
    ) -> list[FileEntryResponse]:
        site = self.get_scoped_website(website_id=website_id, organization_id=organization_id, is_platform=is_platform)
        jail = self._website_jail(site)
        target = resolve_jailed_path(jail, rel_path, allow_root=True)
        if not target.exists() or not target.is_dir():
            raise NotFoundError("Directory not found")

        entries: list[FileEntryResponse] = []
        iterator = target.rglob("*") if query else target.iterdir()
        search_lower = query.lower().strip() if query else None
        for entry in iterator:
            if search_lower and search_lower not in entry.name.lower():
                continue
            st = entry.stat()
            rel = entry.relative_to(jail).as_posix()
            entries.append(
                FileEntryResponse(
                    name=entry.name,
                    path=rel,
                    is_dir=entry.is_dir(),
                    size_bytes=st.st_size,
                    permissions=stat.filemode(st.st_mode),
                    modified_at=datetime.fromtimestamp(st.st_mtime, tz=timezone.utc),
                )
            )
        entries.sort(key=lambda e: (not e.is_dir, e.name.lower()))
        return entries

    def read_file(self, *, website_id: UUID, organization_id: UUID, is_platform: bool, rel_path: str) -> tuple[str, int]:
        site = self.get_scoped_website(website_id=website_id, organization_id=organization_id, is_platform=is_platform)
        jail = self._website_jail(site)
        target = resolve_jailed_path(jail, rel_path)
        if not target.exists() or not target.is_file():
            raise NotFoundError("File not found")
        data = target.read_text(encoding="utf-8", errors="replace")
        return data, target.stat().st_size

    def write_file_bytes(
        self,
        *,
        website_id: UUID,
        organization_id: UUID,
        is_platform: bool,
        actor_user_id: UUID,
        rel_path: str,
        raw_bytes: bytes,
        ip_client: str | None,
    ) -> FileEntryResponse:
        site = self.get_scoped_website(website_id=website_id, organization_id=organization_id, is_platform=is_platform)
        jail = self._website_jail(site)
        target = resolve_jailed_path(jail, rel_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw_bytes)
        st = target.stat()
        self.audit.log(
            organization_id=site.organization_id,
            actor_user_id=actor_user_id,
            action="files.written",
            resource_type="website",
            resource_id=str(site.id),
            ip_address=ip_client,
            metadata={"path": target.relative_to(jail).as_posix(), "bytes": len(raw_bytes)},
        )
        self.db.commit()
        return FileEntryResponse(
            name=target.name,
            path=target.relative_to(jail).as_posix(),
            is_dir=False,
            size_bytes=st.st_size,
            permissions=stat.filemode(st.st_mode),
            modified_at=datetime.fromtimestamp(st.st_mtime, tz=timezone.utc),
        )

    def create_directory(
        self,
        *,
        website_id: UUID,
        organization_id: UUID,
        is_platform: bool,
        rel_path: str,
    ) -> FileEntryResponse:
        site = self.get_scoped_website(website_id=website_id, organization_id=organization_id, is_platform=is_platform)
        jail = self._website_jail(site)
        target = resolve_jailed_path(jail, rel_path)
        target.mkdir(parents=True, exist_ok=True)
        st = target.stat()
        return FileEntryResponse(
            name=target.name,
            path=target.relative_to(jail).as_posix(),
            is_dir=True,
            size_bytes=st.st_size,
            permissions=stat.filemode(st.st_mode),
            modified_at=datetime.fromtimestamp(st.st_mtime, tz=timezone.utc),
        )

    def rename_path(
        self,
        *,
        website_id: UUID,
        organization_id: UUID,
        is_platform: bool,
        source_path: str,
        target_path: str,
    ) -> FileEntryResponse:
        site = self.get_scoped_website(website_id=website_id, organization_id=organization_id, is_platform=is_platform)
        jail = self._website_jail(site)
        src = resolve_jailed_path(jail, source_path)
        dst = resolve_jailed_path(jail, target_path)
        if not src.exists():
            raise NotFoundError("Source file or directory not found")
        dst.parent.mkdir(parents=True, exist_ok=True)
        src.rename(dst)
        st = dst.stat()
        return FileEntryResponse(
            name=dst.name,
            path=dst.relative_to(jail).as_posix(),
            is_dir=dst.is_dir(),
            size_bytes=st.st_size,
            permissions=stat.filemode(st.st_mode),
            modified_at=datetime.fromtimestamp(st.st_mtime, tz=timezone.utc),
        )

    def delete_path(
        self,
        *,
        website_id: UUID,
        organization_id: UUID,
        is_platform: bool,
        actor_user_id: UUID,
        rel_path: str,
        ip_client: str | None,
    ) -> None:
        site = self.get_scoped_website(website_id=website_id, organization_id=organization_id, is_platform=is_platform)
        jail = self._website_jail(site)
        target = resolve_jailed_path(jail, rel_path)
        if not target.exists():
            raise NotFoundError("Path not found")
        if target.is_dir():
            shutil.rmtree(target)
        else:
            target.unlink()
        self.audit.log(
            organization_id=site.organization_id,
            actor_user_id=actor_user_id,
            action="files.deleted",
            resource_type="website",
            resource_id=str(site.id),
            ip_address=ip_client,
            metadata={"path": rel_path},
        )
        self.db.commit()

    def get_download_path(
        self,
        *,
        website_id: UUID,
        organization_id: UUID,
        is_platform: bool,
        rel_path: str,
    ) -> Path:
        site = self.get_scoped_website(website_id=website_id, organization_id=organization_id, is_platform=is_platform)
        jail = self._website_jail(site)
        target = resolve_jailed_path(jail, rel_path)
        if not target.exists() or not target.is_file():
            raise NotFoundError("File not found")
        return target
