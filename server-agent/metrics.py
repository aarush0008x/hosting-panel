"""System hardware and live resource metrics collection for Linux hosts (with safe cross-platform fallbacks)."""

import os
from pathlib import Path
import shutil
from typing import Any


def _read_proc_meminfo(path: Path = Path("/proc/meminfo")) -> tuple[int, int]:
    if not path.exists():
        return 0, 1024
    values: dict[str, int] = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        parts = v.strip().split()
        if parts and parts[0].isdigit():
            values[k.strip()] = int(parts[0])
    total_kb = values.get("MemTotal", 1048576)
    avail_kb = values.get("MemAvailable", values.get("MemFree", 0))
    total_mb = max(1, total_kb // 1024)
    used_mb = max(0, (total_kb - avail_kb) // 1024)
    return used_mb, total_mb


def _read_loadavg(path: Path = Path("/proc/loadavg")) -> float:
    if path.exists():
        parts = path.read_text(encoding="utf-8", errors="replace").split()
        if parts:
            try:
                return float(parts[0])
            except ValueError:
                return 0.0
    if hasattr(os, "getloadavg"):
        try:
            return float(os.getloadavg()[0])
        except OSError:
            return 0.0
    return 0.0


def _read_network_bytes(path: Path = Path("/proc/net/dev")) -> tuple[int, int]:
    if not path.exists():
        return 0, 0
    rx_total = 0
    tx_total = 0
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines()[2:]:
        if ":" not in line:
            continue
        iface, data = line.split(":", 1)
        if iface.strip() == "lo":
            continue
        cols = data.split()
        if len(cols) >= 9:
            rx_total += int(cols[0])
            tx_total += int(cols[8])
    return rx_total, tx_total


def collect_host_metrics(disk_path: str = "/") -> dict[str, Any]:
    ram_used_mb, ram_total_mb = _read_proc_meminfo()
    load_1m = _read_loadavg()
    rx_bytes, tx_bytes = _read_network_bytes()

    usage = shutil.disk_usage(Path(disk_path) if Path(disk_path).exists() else Path.cwd())
    disk_total_gb = round(usage.total / (1024**3), 2)
    disk_used_gb = round(usage.used / (1024**3), 2)

    cpu_count = os.cpu_count() or 1
    cpu_percent = min(100.0, round((load_1m / cpu_count) * 100.0, 2)) if load_1m > 0 else 0.0

    return {
        "cpu_percent": cpu_percent,
        "ram_used_mb": ram_used_mb,
        "ram_total_mb": ram_total_mb,
        "disk_used_gb": disk_used_gb,
        "disk_total_gb": max(0.1, disk_total_gb),
        "load_average_1m": round(load_1m, 2),
        "network_rx_bytes": rx_bytes,
        "network_tx_bytes": tx_bytes,
    }
