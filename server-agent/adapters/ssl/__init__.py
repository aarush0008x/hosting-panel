"""ACME / Certbot SSL adapter."""

import shutil
import subprocess

from adapters.base import AdapterResult, SSLAdapter


class ACMEAdapter(SSLAdapter):
    def check_certbot(self) -> AdapterResult:
        if not shutil.which("certbot"):
            return AdapterResult(False, "ssl.check_certbot", "certbot not installed on host", {"installed": False})
        proc = subprocess.run(["certbot", "--version"], capture_output=True, text=True, shell=False, timeout=10)
        return AdapterResult(
            proc.returncode == 0,
            "ssl.check_certbot",
            proc.stdout.strip() or proc.stderr.strip(),
            {"installed": proc.returncode == 0},
        )
