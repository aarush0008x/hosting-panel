"""MariaDB adapter checking local client/service readiness without shell execution."""

import shutil
import subprocess

from adapters.base import AdapterResult, DatabaseEngineAdapter


class MariaDBAdapter(DatabaseEngineAdapter):
    def ping(self) -> AdapterResult:
        binary = shutil.which("mariadb-admin") or shutil.which("mysqladmin")
        if not binary:
            return AdapterResult(False, "mariadb.ping", "mariadb-admin/mysqladmin not installed on host", {})
        proc = subprocess.run([binary, "ping"], capture_output=True, text=True, shell=False, timeout=10)
        return AdapterResult(
            proc.returncode == 0,
            "mariadb.ping",
            proc.stdout.strip() or proc.stderr.strip(),
            {},
        )
