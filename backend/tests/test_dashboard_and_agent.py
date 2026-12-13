"""Dashboard, platform config, and server-agent distro detection tests."""

from pathlib import Path
import sys

from fastapi.testclient import TestClient

AGENT_DIR = Path(__file__).resolve().parents[2] / "server-agent"
if str(AGENT_DIR) not in sys.path:
    sys.path.insert(0, str(AGENT_DIR))

from adapters.apt import AptPackageAdapter  # noqa: E402
from adapters.dnf import DnfPackageAdapter  # noqa: E402
from distro import detect_host_identity  # noqa: E402


def test_public_config_and_protected_dashboard(client: TestClient) -> None:
    cfg = client.get("/api/v1/platform/config")
    assert cfg.status_code == 200
    assert cfg.json()["product_name"]

    # Unauthenticated dashboard fails
    unauth = client.get("/api/v1/dashboard/overview")
    assert unauth.status_code == 401

    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "dash@example.com",
            "full_name": "Dash User",
            "password": "StrongPass!2026",
            "organization_name": "Dash Hosting",
        },
    )
    assert reg.status_code == 201

    dash = client.get("/api/v1/dashboard/overview")
    assert dash.status_code == 200
    data = dash.json()
    assert data["organization_name"] == "Dash Hosting"
    assert data["metrics"]["organization_members"] == 1
    assert data["system_health"]["database"] == "healthy"
    assert len(data["recent_audit_events"]) >= 1


def test_server_agent_distro_detection_and_allowlists(tmp_path: Path) -> None:
    ubuntu_release = tmp_path / "ubuntu-os-release"
    ubuntu_release.write_text('ID=ubuntu\nVERSION_ID="24.04"\n', encoding="utf-8")
    ubuntu = detect_host_identity(ubuntu_release)
    assert ubuntu.distro_id == "ubuntu"
    assert ubuntu.package_manager == "apt"
    assert ubuntu.is_supported_target is True

    alma_release = tmp_path / "alma-os-release"
    alma_release.write_text('ID="almalinux"\nVERSION_ID="9.4"\n', encoding="utf-8")
    alma = detect_host_identity(alma_release)
    assert alma.distro_id == "almalinux"
    assert alma.package_manager == "dnf"
    assert alma.is_supported_target is True

    apt_res = AptPackageAdapter().install_approved("arbitrary-unapproved-pkg")
    assert apt_res.ok is False
    assert "allowlist" in apt_res.message.lower()

    dnf_res = DnfPackageAdapter().install_approved("arbitrary-unapproved-pkg")
    assert dnf_res.ok is False
    assert "allowlist" in dnf_res.message.lower()
