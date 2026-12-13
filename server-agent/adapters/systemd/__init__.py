"""systemd service adapter with strict service and action allowlists."""

import shutil
import subprocess

from adapters.base import AdapterResult, ServiceAdapter

APPROVED_SERVICES = frozenset(
    {"nginx", "mariadb", "postfix", "dovecot", "php8.3-fpm", "php-fpm", "ufw", "firewalld"}
)
APPROVED_ACTIONS = frozenset({"start", "stop", "restart", "reload"})


class SystemdServiceAdapter(ServiceAdapter):
    def status(self, service_name: str) -> AdapterResult:
        if service_name not in APPROVED_SERVICES:
            return AdapterResult(False, "systemd.status", "Service not in allowlist", {"service": service_name})
        if not shutil.which("systemctl"):
            return AdapterResult(False, "systemd.status", "systemctl unavailable on host", {"service": service_name})
        proc = subprocess.run(
            ["systemctl", "is-active", service_name],
            capture_output=True,
            text=True,
            shell=False,
            timeout=10,
        )
        state = proc.stdout.strip() or proc.stderr.strip() or "unknown"
        return AdapterResult(proc.returncode == 0, "systemd.status", state, {"service": service_name, "active": proc.returncode == 0})

    def control(self, service_name: str, action: str) -> AdapterResult:
        if service_name not in APPROVED_SERVICES or action not in APPROVED_ACTIONS:
            return AdapterResult(
                False,
                "systemd.control",
                "Operation not allowed",
                {"service": service_name, "action": action},
            )
        if not shutil.which("systemctl"):
            return AdapterResult(False, "systemd.control", "systemctl unavailable on host", {"service": service_name})
        proc = subprocess.run(
            ["systemctl", action, service_name],
            capture_output=True,
            text=True,
            shell=False,
            timeout=30,
        )
        return AdapterResult(
            proc.returncode == 0,
            "systemd.control",
            f"{action} succeeded" if proc.returncode == 0 else proc.stderr.strip()[:300],
            {"service": service_name, "action": action},
        )
