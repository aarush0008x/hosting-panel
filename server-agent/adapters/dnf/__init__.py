"""Package adapter for dnf-based distributions (AlmaLinux 9/10, Rocky Linux 9/10)."""

import shutil
import subprocess

from adapters.base import AdapterResult, PackageAdapter

APPROVED_DNF_PACKAGES = frozenset(
    {"nginx", "mariadb-server", "certbot", "firewalld", "postfix", "dovecot", "php-fpm"}
)


class DnfPackageAdapter(PackageAdapter):
    def _validate(self, package_name: str) -> AdapterResult | None:
        if package_name not in APPROVED_DNF_PACKAGES:
            return AdapterResult(False, "dnf.validate", "Package not in allowlist", {"package": package_name})
        return None

    def is_installed(self, package_name: str) -> AdapterResult:
        err = self._validate(package_name)
        if err:
            return err
        if not shutil.which("rpm"):
            return AdapterResult(False, "dnf.is_installed", "rpm unavailable on host", {"package": package_name})
        proc = subprocess.run(
            ["rpm", "-q", package_name],
            capture_output=True,
            text=True,
            shell=False,
            timeout=15,
        )
        return AdapterResult(
            True,
            "dnf.is_installed",
            "Checked",
            {"package": package_name, "installed": proc.returncode == 0},
        )

    def install_approved(self, package_name: str) -> AdapterResult:
        err = self._validate(package_name)
        if err:
            return err
        if not shutil.which("dnf"):
            return AdapterResult(False, "dnf.install", "dnf unavailable on host", {"package": package_name})
        proc = subprocess.run(
            ["dnf", "install", "-y", package_name],
            capture_output=True,
            text=True,
            shell=False,
            timeout=180,
        )
        return AdapterResult(
            proc.returncode == 0,
            "dnf.install",
            "Installed" if proc.returncode == 0 else proc.stderr.strip()[:400],
            {"package": package_name},
        )

    def get_version(self, package_name: str) -> AdapterResult:
        err = self._validate(package_name)
        if err:
            return err
        if not shutil.which("rpm"):
            return AdapterResult(False, "dnf.version", "rpm unavailable on host", {"package": package_name})
        proc = subprocess.run(
            ["rpm", "-q", "--qf", "%{VERSION}-%{RELEASE}", package_name],
            capture_output=True,
            text=True,
            shell=False,
            timeout=15,
        )
        return AdapterResult(
            proc.returncode == 0,
            "dnf.version",
            "Resolved" if proc.returncode == 0 else "Not installed",
            {"package": package_name, "version": proc.stdout.strip() if proc.returncode == 0 else None},
        )
