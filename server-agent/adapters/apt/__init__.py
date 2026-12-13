"""Package adapter for apt-based distributions (Ubuntu 24.04, Debian 12/13)."""

import shutil
import subprocess

from adapters.base import AdapterResult, PackageAdapter

APPROVED_APT_PACKAGES = frozenset(
    {"nginx", "mariadb-server", "certbot", "ufw", "postfix", "dovecot-core", "php8.3-fpm"}
)


class AptPackageAdapter(PackageAdapter):
    def _validate(self, package_name: str) -> AdapterResult | None:
        if package_name not in APPROVED_APT_PACKAGES:
            return AdapterResult(False, "apt.validate", "Package not in allowlist", {"package": package_name})
        return None

    def is_installed(self, package_name: str) -> AdapterResult:
        err = self._validate(package_name)
        if err:
            return err
        if not shutil.which("dpkg-query"):
            return AdapterResult(False, "apt.is_installed", "dpkg-query unavailable on host", {"package": package_name})
        proc = subprocess.run(
            ["dpkg-query", "-W", "-f=${Status}", package_name],
            capture_output=True,
            text=True,
            shell=False,
            timeout=15,
        )
        installed = proc.returncode == 0 and "install ok installed" in proc.stdout
        return AdapterResult(True, "apt.is_installed", "Checked", {"package": package_name, "installed": installed})

    def install_approved(self, package_name: str) -> AdapterResult:
        err = self._validate(package_name)
        if err:
            return err
        if not shutil.which("apt-get"):
            return AdapterResult(False, "apt.install", "apt-get unavailable on host", {"package": package_name})
        proc = subprocess.run(
            ["apt-get", "install", "-y", "--no-install-recommends", package_name],
            capture_output=True,
            text=True,
            shell=False,
            timeout=180,
        )
        return AdapterResult(
            proc.returncode == 0,
            "apt.install",
            "Installed" if proc.returncode == 0 else proc.stderr.strip()[:400],
            {"package": package_name},
        )

    def get_version(self, package_name: str) -> AdapterResult:
        err = self._validate(package_name)
        if err:
            return err
        if not shutil.which("dpkg-query"):
            return AdapterResult(False, "apt.version", "dpkg-query unavailable on host", {"package": package_name})
        proc = subprocess.run(
            ["dpkg-query", "-W", "-f=${Version}", package_name],
            capture_output=True,
            text=True,
            shell=False,
            timeout=15,
        )
        return AdapterResult(
            proc.returncode == 0,
            "apt.version",
            "Resolved" if proc.returncode == 0 else "Not installed",
            {"package": package_name, "version": proc.stdout.strip() or None},
        )
