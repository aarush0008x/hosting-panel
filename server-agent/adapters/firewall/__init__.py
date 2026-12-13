"""Firewall adapter supporting ufw (Debian/Ubuntu) and firewall-cmd (AlmaLinux/Rocky)."""

import shutil
import subprocess

from adapters.base import AdapterResult, FirewallAdapter


class LinuxFirewallAdapter(FirewallAdapter):
    def status(self) -> AdapterResult:
        if shutil.which("ufw"):
            proc = subprocess.run(["ufw", "status"], capture_output=True, text=True, shell=False, timeout=10)
            return AdapterResult(proc.returncode == 0, "firewall.ufw", proc.stdout.strip()[:400], {"backend": "ufw"})
        if shutil.which("firewall-cmd"):
            proc = subprocess.run(["firewall-cmd", "--state"], capture_output=True, text=True, shell=False, timeout=10)
            return AdapterResult(proc.returncode == 0, "firewall.firewalld", proc.stdout.strip()[:200], {"backend": "firewalld"})
        return AdapterResult(False, "firewall.status", "No supported firewall CLI (ufw/firewall-cmd) found", {})
