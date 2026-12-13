"""Nginx configuration validator and reload adapter."""

import shutil
import subprocess

from adapters.base import AdapterResult, WebServerAdapter


class NginxAdapter(WebServerAdapter):
    def validate_config(self) -> AdapterResult:
        if not shutil.which("nginx"):
            return AdapterResult(False, "nginx.validate", "nginx binary not installed on host", {})
        proc = subprocess.run(["nginx", "-t"], capture_output=True, text=True, shell=False, timeout=15)
        return AdapterResult(
            proc.returncode == 0,
            "nginx.validate",
            (proc.stderr or proc.stdout).strip()[:400],
            {},
        )

    def reload(self) -> AdapterResult:
        validation = self.validate_config()
        if not validation.ok:
            return validation
        if not shutil.which("systemctl"):
            return AdapterResult(False, "nginx.reload", "systemctl unavailable on host", {})
        proc = subprocess.run(["systemctl", "reload", "nginx"], capture_output=True, text=True, shell=False, timeout=15)
        return AdapterResult(
            proc.returncode == 0,
            "nginx.reload",
            "Reloaded" if proc.returncode == 0 else proc.stderr.strip()[:300],
            {},
        )
