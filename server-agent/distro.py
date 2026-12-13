"""OS distribution and capability detection for supported Linux targets."""

from dataclasses import dataclass
from pathlib import Path
import platform


SUPPORTED_DISTROS = {
    "ubuntu": {"24.04"},
    "debian": {"12", "13"},
    "almalinux": {"9", "10"},
    "rocky": {"9", "10"},
}


@dataclass(frozen=True)
class HostIdentity:
    os_family: str
    distro_id: str
    version_id: str
    major_version: str
    architecture: str
    kernel: str
    package_manager: str
    is_supported_target: bool


def parse_os_release(content: str) -> dict[str, str]:
    parsed: dict[str, str] = {}
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        parsed[key.strip()] = value.strip().strip('"').strip("'")
    return parsed


def detect_host_identity(os_release_path: Path = Path("/etc/os-release")) -> HostIdentity:
    arch = platform.machine()
    kernel = platform.release()
    if not os_release_path.exists():
        return HostIdentity(
            os_family=platform.system().lower(),
            distro_id=platform.system().lower(),
            version_id=platform.release(),
            major_version="",
            architecture=arch,
            kernel=kernel,
            package_manager="none",
            is_supported_target=False,
        )

    info = parse_os_release(os_release_path.read_text(encoding="utf-8", errors="replace"))
    distro_id = info.get("ID", "unknown").lower()
    version_id = info.get("VERSION_ID", "")
    major_version = version_id.split(".", 1)[0] if version_id else ""
    package_manager = "apt" if distro_id in {"ubuntu", "debian"} else "dnf" if distro_id in {"almalinux", "rocky"} else "unknown"
    supported_versions = SUPPORTED_DISTROS.get(distro_id, set())
    is_supported = version_id in supported_versions or major_version in supported_versions

    return HostIdentity(
        os_family="linux",
        distro_id=distro_id,
        version_id=version_id,
        major_version=major_version,
        architecture=arch,
        kernel=kernel,
        package_manager=package_manager,
        is_supported_target=is_supported,
    )
