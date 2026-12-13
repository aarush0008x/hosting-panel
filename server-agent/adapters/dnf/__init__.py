"""Package adapter placeholder for dnf-based distributions (AlmaLinux/Rocky) — Phase 2."""
from adapters.base import AdapterResult, PackageAdapter

APPROVED_DNF_PACKAGES = frozenset({"nginx", "mariadb-server", "certbot", "firewalld", "postfix", "dovecot"})


class DnfPackageAdapter(PackageAdapter):
    def is_installed(self, package_name: str) -> AdapterResult:
        if package_name not in APPROVED_DNF_PACKAGES:
            return AdapterResult(False, "dnf.is_installed", "Package not in allowlist", {"package": package_name})
        return AdapterResult(False, "dnf.is_installed", "Phase 2 execution not yet enabled", {"package": package_name})

    def install_approved(self, package_name: str) -> AdapterResult:
        if package_name not in APPROVED_DNF_PACKAGES:
            return AdapterResult(False, "dnf.install", "Package not in allowlist", {"package": package_name})
        return AdapterResult(False, "dnf.install", "Phase 2 execution not yet enabled", {"package": package_name})

    def get_version(self, package_name: str) -> AdapterResult:
        return AdapterResult(False, "dnf.version", "Phase 2 execution not yet enabled", {"package": package_name})
