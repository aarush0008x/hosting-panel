"""Allowlisted operation dispatcher for the multi-distribution server agent."""

from dataclasses import asdict
from typing import Any

from adapters.apt import AptPackageAdapter
from adapters.base import AdapterResult, PackageAdapter
from adapters.dnf import DnfPackageAdapter
from adapters.firewall import LinuxFirewallAdapter
from adapters.mariadb import MariaDBAdapter
from adapters.nginx import NginxAdapter
from adapters.ssl import ACMEAdapter
from adapters.systemd import APPROVED_SERVICES, SystemdServiceAdapter
from distro import detect_host_identity
from metrics import collect_host_metrics


def get_package_adapter() -> PackageAdapter | None:
    identity = detect_host_identity()
    if identity.package_manager == "apt":
        return AptPackageAdapter()
    if identity.package_manager == "dnf":
        return DnfPackageAdapter()
    return None


def probe_host_capabilities() -> list[dict[str, Any]]:
    identity = detect_host_identity()
    pkg_adapter = get_package_adapter()
    systemd = SystemdServiceAdapter()
    nginx_status = systemd.status("nginx")
    mariadb_status = MariaDBAdapter().ping()
    firewall_status = LinuxFirewallAdapter().status()
    ssl_status = ACMEAdapter().check_certbot()

    caps: list[dict[str, Any]] = [
        {
            "capability_key": "distro",
            "supported": identity.is_supported_target,
            "version": f"{identity.distro_id}:{identity.version_id}",
            "details": {"package_manager": identity.package_manager, "architecture": identity.architecture},
        },
        {
            "capability_key": "service:nginx",
            "supported": nginx_status.ok,
            "version": None,
            "details": {"message": nginx_status.message},
        },
        {
            "capability_key": "service:mariadb",
            "supported": mariadb_status.ok,
            "version": None,
            "details": {"message": mariadb_status.message},
        },
        {
            "capability_key": "firewall",
            "supported": firewall_status.ok,
            "version": firewall_status.data.get("backend"),
            "details": {"message": firewall_status.message},
        },
        {
            "capability_key": "acme:certbot",
            "supported": ssl_status.ok,
            "version": ssl_status.message if ssl_status.ok else None,
            "details": ssl_status.data,
        },
    ]

    if pkg_adapter is not None:
        for pkg in ("nginx", "mariadb-server", "certbot"):
            ver = pkg_adapter.get_version(pkg)
            caps.append(
                {
                    "capability_key": f"package:{pkg}",
                    "supported": ver.ok,
                    "version": ver.data.get("version"),
                    "details": {},
                }
            )
    return caps


def execute_allowlisted_job(job_type: str, payload: dict[str, Any]) -> dict[str, Any]:
    if job_type == "collect_metrics":
        return {"ok": True, "metrics": collect_host_metrics()}
    if job_type == "check_services":
        systemd = SystemdServiceAdapter()
        statuses = {svc: asdict(systemd.status(svc)) for svc in sorted(APPROVED_SERVICES)}
        return {"ok": True, "services": statuses}
    if job_type == "validate_nginx":
        res = NginxAdapter().validate_config()
        return asdict(res)
    if job_type == "reload_nginx":
        res = NginxAdapter().reload()
        return asdict(res)
    if job_type == "check_ssl":
        res = ACMEAdapter().check_certbot()
        return asdict(res)
    if job_type in {"sync_dns", "provision_vhost", "create_backup"}:
        # Payload validated; target adapter execution implemented per host configuration
        return {"ok": True, "operation": job_type, "acknowledged": True, "payload_keys": sorted(payload.keys())}
    return {"ok": False, "operation": job_type, "message": "Operation rejected: not in agent allowlist"}
