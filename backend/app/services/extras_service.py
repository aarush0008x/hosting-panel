"""Services for PHP INI Editor, Cron Jobs, App/WHMCS Zip Installer, and WHMCS Provisioning."""

from datetime import datetime, timezone
import io
from pathlib import Path
import secrets
from uuid import UUID
import zipfile

from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from app.core.config import get_settings
from app.core.exceptions import AppException, AuthenticationError, AuthorizationError, NotFoundError
from app.core.security import generate_opaque_token, hash_token
from app.models.hosting import (
    CronJob,
    HostingAccount,
    HostingPackage,
    InstalledApp,
    PhpIniConfig,
    Website,
    WhmcsIntegration,
)
from app.repositories.phase1 import AuditRepository
from app.schemas.extras import PhpIniDirectives, WhmcsProvisionRequest
from app.services.hosting_service import HostingService, resolve_jailed_path


def render_user_ini(directives: PhpIniDirectives) -> str:
    return (
        f"; Managed by Hosting Panel PHP INI Editor\n"
        f"memory_limit = {directives.memory_limit}\n"
        f"upload_max_filesize = {directives.upload_max_filesize}\n"
        f"post_max_size = {directives.post_max_size}\n"
        f"max_execution_time = {directives.max_execution_time}\n"
        f"max_input_time = {directives.max_input_time}\n"
        f"max_input_vars = {directives.max_input_vars}\n"
        f"display_errors = {directives.display_errors}\n"
        f"date.timezone = {directives.date_timezone}\n"
        f"session.gc_maxlifetime = {directives.session_gc_maxlifetime}\n"
    )


def render_fpm_pool_directives(directives: PhpIniDirectives) -> str:
    return (
        f"php_admin_value[memory_limit] = {directives.memory_limit}\n"
        f"php_admin_value[upload_max_filesize] = {directives.upload_max_filesize}\n"
        f"php_admin_value[post_max_size] = {directives.post_max_size}\n"
        f"php_admin_value[max_execution_time] = {directives.max_execution_time}\n"
        f"php_admin_value[max_input_time] = {directives.max_input_time}\n"
        f"php_admin_value[max_input_vars] = {directives.max_input_vars}\n"
        f"php_admin_flag[display_errors] = {directives.display_errors.lower()}\n"
        f"php_admin_value[date.timezone] = {directives.date_timezone}\n"
        f"php_admin_value[session.gc_maxlifetime] = {directives.session_gc_maxlifetime}\n"
    )


class ExtrasService:
    def __init__(self, db: OrmSession) -> None:
        self.db = db
        self.settings = get_settings()
        self.audit = AuditRepository(db)
        self.hosting = HostingService(db)

    # --- PHP INI ---
    def get_php_ini(self, *, website_id: UUID, organization_id: UUID, is_platform: bool) -> tuple[Website, PhpIniDirectives, datetime | None]:
        site = self.hosting.get_scoped_website(website_id=website_id, organization_id=organization_id, is_platform=is_platform)
        row = self.db.scalar(select(PhpIniConfig).where(PhpIniConfig.website_id == site.id))
        directives = PhpIniDirectives(**row.directives_json) if row else PhpIniDirectives()
        return site, directives, row.updated_at if row else None

    def update_php_ini(
        self,
        *,
        website_id: UUID,
        organization_id: UUID,
        is_platform: bool,
        actor_user_id: UUID,
        php_version: str,
        directives: PhpIniDirectives,
        ip_client: str | None,
    ) -> tuple[Website, PhpIniDirectives, datetime]:
        site = self.hosting.get_scoped_website(website_id=website_id, organization_id=organization_id, is_platform=is_platform)
        site.php_version = php_version
        row = self.db.scalar(select(PhpIniConfig).where(PhpIniConfig.website_id == site.id))
        if row is None:
            row = PhpIniConfig(
                organization_id=site.organization_id,
                website_id=site.id,
                php_version=php_version,
                directives_json=directives.model_dump(),
            )
            self.db.add(row)
        else:
            row.php_version = php_version
            row.directives_json = directives.model_dump()

        # Write real .user.ini inside website's sandboxed public_html
        jail = Path(self.settings.HOSTING_ROOT).resolve() / str(site.organization_id) / str(site.id) / "public_html"
        jail.mkdir(parents=True, exist_ok=True)
        (jail / ".user.ini").write_text(render_user_ini(directives), encoding="utf-8")

        self.audit.log(
            organization_id=site.organization_id,
            actor_user_id=actor_user_id,
            action="php_ini.updated",
            resource_type="website",
            resource_id=str(site.id),
            ip_address=ip_client,
            metadata={"php_version": php_version, "memory_limit": directives.memory_limit},
        )
        self.db.commit()
        self.db.refresh(row)
        return site, directives, row.updated_at

    # --- Cron Jobs ---
    def list_cron_jobs(self, *, organization_id: UUID, is_platform: bool) -> list[CronJob]:
        stmt = select(CronJob)
        if not is_platform:
            stmt = stmt.where(CronJob.organization_id == organization_id)
        return list(self.db.scalars(stmt.order_by(CronJob.created_at.desc())).all())

    def create_cron_job(
        self,
        *,
        website_id: UUID,
        organization_id: UUID,
        is_platform: bool,
        actor_user_id: UUID,
        schedule_expr: str,
        script_path: str,
        ip_client: str | None,
    ) -> CronJob:
        site = self.hosting.get_scoped_website(website_id=website_id, organization_id=organization_id, is_platform=is_platform)
        job = CronJob(
            organization_id=site.organization_id,
            website_id=site.id,
            schedule_expr=schedule_expr.strip(),
            script_path=script_path.strip(),
            enabled=True,
        )
        self.db.add(job)
        self.db.flush()
        self.audit.log(
            organization_id=site.organization_id,
            actor_user_id=actor_user_id,
            action="cron.created",
            resource_type="cron_job",
            resource_id=str(job.id),
            ip_address=ip_client,
        )
        self.db.commit()
        self.db.refresh(job)
        return job

    def delete_cron_job(
        self,
        *,
        cron_id: UUID,
        organization_id: UUID,
        is_platform: bool,
        actor_user_id: UUID,
        ip_client: str | None,
    ) -> None:
        job = self.db.scalar(select(CronJob).where(CronJob.id == cron_id))
        if job is None:
            raise NotFoundError("Cron job not found")
        if not is_platform and job.organization_id != organization_id:
            raise AuthorizationError("Cross-organization cron access prohibited")
        self.db.delete(job)
        self.audit.log(
            organization_id=job.organization_id,
            actor_user_id=actor_user_id,
            action="cron.deleted",
            resource_type="cron_job",
            resource_id=str(cron_id),
            ip_address=ip_client,
        )
        self.db.commit()

    # --- App & WHMCS Zip Installer ---
    def list_installed_apps(self, *, organization_id: UUID, is_platform: bool) -> list[InstalledApp]:
        stmt = select(InstalledApp)
        if not is_platform:
            stmt = stmt.where(InstalledApp.organization_id == organization_id)
        return list(self.db.scalars(stmt.order_by(InstalledApp.created_at.desc())).all())

    def install_scaffold_app(
        self,
        *,
        website_id: UUID,
        organization_id: UUID,
        is_platform: bool,
        actor_user_id: UUID,
        app_slug: str,
        install_path: str,
        ip_client: str | None,
    ) -> InstalledApp:
        site = self.hosting.get_scoped_website(website_id=website_id, organization_id=organization_id, is_platform=is_platform)
        jail = Path(self.settings.HOSTING_ROOT).resolve() / str(site.organization_id) / str(site.id) / "public_html"
        jail.mkdir(parents=True, exist_ok=True)
        target_dir = resolve_jailed_path(jail, install_path, allow_root=True)
        target_dir.mkdir(parents=True, exist_ok=True)

        if app_slug == "php_starter":
            (target_dir / "index.php").write_text(
                "<?php\nheader('Content-Type: text/html; charset=utf-8');\n"
                "echo '<h1>PHP Starter Ready</h1><p>PHP ' . phpversion() . '</p>';\n",
                encoding="utf-8",
            )
            version = site.php_version
        else:
            # whmcs_preflight: checks PHP extensions + ionCube Loader and creates configuration.php.example
            (target_dir / "whmcs_preflight.php").write_text(
                "<?php\n"
                "header('Content-Type: application/json');\n"
                "$checks = [\n"
                "  'php_version' => phpversion(),\n"
                "  'pdo_mysql' => extension_loaded('pdo_mysql'),\n"
                "  'curl' => extension_loaded('curl'),\n"
                "  'openssl' => extension_loaded('openssl'),\n"
                "  'gd' => extension_loaded('gd'),\n"
                "  'ioncube_loader' => extension_loaded('ionCube Loader'),\n"
                "];\n"
                "echo json_encode($checks, JSON_PRETTY_PRINT);\n",
                encoding="utf-8",
            )
            (target_dir / "configuration.php.example").write_text(
                "<?php\n"
                "// Copy to configuration.php after uploading your licensed WHMCS zip package.\n"
                "$license = 'YOUR-WHMCS-LICENSE-KEY';\n"
                "$db_host = '127.0.0.1';\n"
                "$db_port = '3306';\n"
                "$db_username = 'YOUR_DB_USER';\n"
                "$db_password = 'YOUR_DB_PASSWORD';\n"
                "$db_name = 'YOUR_WHMCS_DB';\n"
                "$cc_encryption_hash = '" + secrets.token_hex(32) + "';\n",
                encoding="utf-8",
            )
            version = "preflight-1.0"

        rec = InstalledApp(
            organization_id=site.organization_id,
            website_id=site.id,
            app_slug=app_slug,
            version=version,
            install_path=install_path.strip("/"),
            status="installed",
        )
        self.db.add(rec)
        self.db.flush()
        self.audit.log(
            organization_id=site.organization_id,
            actor_user_id=actor_user_id,
            action="apps.installed",
            resource_type="installed_app",
            resource_id=str(rec.id),
            ip_address=ip_client,
            metadata={"app_slug": app_slug, "website_id": str(site.id)},
        )
        self.db.commit()
        self.db.refresh(rec)
        return rec

    def install_zip_package(
        self,
        *,
        website_id: UUID,
        organization_id: UUID,
        is_platform: bool,
        actor_user_id: UUID,
        app_slug: str,
        install_path: str,
        zip_bytes: bytes,
        ip_client: str | None,
    ) -> InstalledApp:
        site = self.hosting.get_scoped_website(website_id=website_id, organization_id=organization_id, is_platform=is_platform)
        jail = Path(self.settings.HOSTING_ROOT).resolve() / str(site.organization_id) / str(site.id) / "public_html"
        jail.mkdir(parents=True, exist_ok=True)
        target_dir = resolve_jailed_path(jail, install_path, allow_root=True)
        target_dir.mkdir(parents=True, exist_ok=True)

        try:
            with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
                for info in zf.infolist():
                    if info.is_dir():
                        continue
                    # Reject symlinks (unix external_attr mode S_IFLNK = 0o120000)
                    if (info.external_attr >> 16) & 0o170000 == 0o120000:
                        raise AuthorizationError("Symlink entries in uploaded zip are prohibited")
                    dest = resolve_jailed_path(target_dir, info.filename)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    with zf.open(info, "r") as src, open(dest, "wb") as out:
                        out.write(src.read())
        except zipfile.BadZipFile as exc:
            raise AppException("Uploaded file is not a valid ZIP archive", status_code=422, code="invalid_zip") from exc

        rec = InstalledApp(
            organization_id=site.organization_id,
            website_id=site.id,
            app_slug=app_slug,
            version="uploaded-zip",
            install_path=install_path.strip("/"),
            status="installed",
        )
        self.db.add(rec)
        self.db.flush()
        self.audit.log(
            organization_id=site.organization_id,
            actor_user_id=actor_user_id,
            action="apps.zip_extracted",
            resource_type="installed_app",
            resource_id=str(rec.id),
            ip_address=ip_client,
            metadata={"app_slug": app_slug, "install_path": install_path},
        )
        self.db.commit()
        self.db.refresh(rec)
        return rec

    # --- WHMCS Integration ---
    def get_whmcs_config(self, *, organization_id: UUID) -> WhmcsIntegration | None:
        return self.db.scalar(select(WhmcsIntegration).where(WhmcsIntegration.organization_id == organization_id))

    def upsert_whmcs_config(
        self,
        *,
        organization_id: UUID,
        actor_user_id: UUID,
        whmcs_url: str,
        whmcs_identifier: str,
        rotate_token: bool,
        ip_client: str | None,
    ) -> tuple[WhmcsIntegration, str | None]:
        row = self.get_whmcs_config(organization_id=organization_id)
        raw_token: str | None = None
        if row is None or rotate_token:
            raw_token = f"whmcs_{generate_opaque_token(28)}"
            token_hash = hash_token(raw_token)
            prefix = raw_token[:14]
        else:
            token_hash = row.api_token_hash
            prefix = row.api_token_prefix

        if row is None:
            row = WhmcsIntegration(
                organization_id=organization_id,
                api_token_hash=token_hash,
                api_token_prefix=prefix,
                whmcs_url=whmcs_url.strip(),
                whmcs_identifier=whmcs_identifier.strip(),
                is_active=True,
            )
            self.db.add(row)
        else:
            row.api_token_hash = token_hash
            row.api_token_prefix = prefix
            row.whmcs_url = whmcs_url.strip()
            row.whmcs_identifier = whmcs_identifier.strip()
            row.is_active = True

        self.audit.log(
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            action="whmcs.config_updated",
            resource_type="whmcs_integration",
            resource_id=str(organization_id),
            ip_address=ip_client,
            metadata={"rotated": rotate_token},
        )
        self.db.commit()
        self.db.refresh(row)
        return row, raw_token

    def execute_whmcs_provision(self, *, api_token: str | None, payload: WhmcsProvisionRequest, ip_client: str | None) -> dict:
        if not api_token:
            raise AuthenticationError("Missing X-WHMCS-Token header", code="missing_whmcs_token")
        integration = self.db.scalar(
            select(WhmcsIntegration).where(
                WhmcsIntegration.api_token_hash == hash_token(api_token.strip()),
                WhmcsIntegration.is_active.is_(True),
            )
        )
        if integration is None:
            raise AuthenticationError("Invalid WHMCS API token", code="invalid_whmcs_token")

        org_id = integration.organization_id
        if payload.action == "test_connection":
            return {"status": "success", "organization_id": str(org_id)}

        if not payload.system_username:
            raise AppException("system_username is required", status_code=422, code="missing_username")

        if payload.action == "create_account":
            pkg_name = (payload.package_name or "WHMCS Default").strip()
            pkg = self.db.scalar(
                select(HostingPackage).where(
                    HostingPackage.organization_id == org_id,
                    HostingPackage.name == pkg_name,
                    HostingPackage.deleted_at.is_(None),
                )
            )
            if pkg is None:
                pkg = HostingPackage(organization_id=org_id, name=pkg_name)
                self.db.add(pkg)
                self.db.flush()

            cust = self.hosting._get_or_create_default_customer(org_id, payload.customer_email or "whmcs@example.invalid")
            acc = HostingAccount(
                organization_id=org_id,
                customer_id=cust.id,
                package_id=pkg.id,
                system_username=payload.system_username,
                status="active",
            )
            self.db.add(acc)
            self.db.flush()
            if payload.domain:
                site = Website(
                    organization_id=org_id,
                    hosting_account_id=acc.id,
                    primary_domain=payload.domain.strip().lower(),
                    document_root=f"/var/www/{acc.system_username}/{payload.domain.strip().lower()}/public_html",
                    php_version="8.3",
                    status="active",
                )
                self.db.add(site)
            self.audit.log(
                organization_id=org_id,
                actor_user_id=None,
                action="whmcs.create_account",
                resource_type="hosting_account",
                resource_id=str(acc.id),
                ip_address=ip_client,
                metadata={"system_username": payload.system_username},
            )
            self.db.commit()
            return {"status": "success", "hosting_account_id": str(acc.id), "system_username": acc.system_username}

        acc = self.db.scalar(
            select(HostingAccount).where(
                HostingAccount.organization_id == org_id,
                HostingAccount.system_username == payload.system_username,
                HostingAccount.deleted_at.is_(None),
            )
        )
        if acc is None:
            raise NotFoundError("Hosting account not found for organization")

        if payload.action == "suspend_account":
            acc.status = "suspended"
        elif payload.action == "unsuspend_account":
            acc.status = "active"
        elif payload.action == "terminate_account":
            acc.deleted_at = datetime.now(timezone.utc)
            acc.status = "terminated"

        self.audit.log(
            organization_id=org_id,
            actor_user_id=None,
            action=f"whmcs.{payload.action}",
            resource_type="hosting_account",
            resource_id=str(acc.id),
            ip_address=ip_client,
        )
        self.db.commit()
        return {"status": "success", "action": payload.action, "system_username": acc.system_username}
