"""systemd service adapter placeholder — Phase 2."""
from adapters.base import AdapterResult, ServiceAdapter

APPROVED_SERVICES = frozenset({"nginx", "mariadb", "postfix", "dovecot", "php8.3-fpm", "ufw", "firewalld"})


class SystemdServiceAdapter(ServiceAdapter):
    def status(self, service_name: str) -> AdapterResult:
        if service_name not in APPROVED_SERVICES:
            return AdapterResult(False, "systemd.status", "Service not in allowlist", {"service": service_name})
        return AdapterResult(False, "systemd.status", "Phase 2 execution not yet enabled", {"service": service_name})

    def control(self, service_name: str, action: str) -> AdapterResult:
        if service_name not in APPROVED_SERVICES or action not in {"start", "stop", "restart", "reload"}:
            return AdapterResult(False, "systemd.control", "Operation not allowed", {"service": service_name, "action": action})
        return AdapterResult(False, "systemd.control", "Phase 2 execution not yet enabled", {"service": service_name, "action": action})
