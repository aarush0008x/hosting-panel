"""Firewall adapter placeholder (ufw / firewalld / nftables) — Phase 2."""
from adapters.base import AdapterResult, FirewallAdapter


class LinuxFirewallAdapter(FirewallAdapter):
    def status(self) -> AdapterResult:
        return AdapterResult(False, "firewall.status", "Phase 2 execution not yet enabled", {})
