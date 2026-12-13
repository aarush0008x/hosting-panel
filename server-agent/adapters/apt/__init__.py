"""Package adapter placeholder for apt-based distributions (Ubuntu/Debian) — Phase 2."""
from adapters.base import AdapterResult, PackageAdapter

APPROVED_APT_PACKAGES = frozenset({"nginx", "mariadb-server", "certbot", "ufw", "postfix", "dovecot-core"})


class AptPackageAdapter(PackageAdapter):
    def is_installed(self, package_name: str) -> AdapterResult:
        if package_name not in APPROVED_APT_PACKAGES:
            return AdapterResult(False, "apt.is_installed", "Package not in allowlist", {"package": package_name})
        return AdapterResult(False, "apt.is_installed", "Phase 2 execution not yet enabled", {"package": package_name})

    def install_approved(self, package_name: str) -> AdapterResult:
        if package_name not in APPROVED_APT_PACKAGES:
            return AdapterResult(False, "apt.install", "Package not in allowlist", {"package": package_name})
        return AdapterResult(False, "apt.install", "Phase 2 execution not yet enabled", {"package": package_name})

    def get_version(self, package_name: str) -> AdapterResult:
        return AdapterResult(False, "apt.version", "Phase 2 execution not yet enabled", {"package": package_name})
