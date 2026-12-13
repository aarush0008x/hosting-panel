"""Server Agent service, enrollment client, and replay-protected heartbeat runner."""

import argparse
import os
import secrets
import socket
import time

from fastapi import FastAPI
import httpx

from distro import detect_host_identity
from executor import execute_allowlisted_job, probe_host_capabilities
from metrics import collect_host_metrics

app = FastAPI(
    title="Server Management Agent",
    version="0.2.0",
    description="Authenticated, allowlisted Linux server agent.",
)


@app.get("/health")
def agent_health() -> dict[str, object]:
    identity = detect_host_identity()
    return {
        "status": "ready",
        "distro": identity.distro_id,
        "version": identity.version_id,
        "architecture": identity.architecture,
        "package_manager": identity.package_manager,
        "supported_target": identity.is_supported_target,
        "metrics": collect_host_metrics(),
    }


def _agent_headers(credential: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {credential}",
        "X-Agent-Timestamp": str(int(time.time())),
        "X-Agent-Nonce": secrets.token_hex(16),
    }


def enroll_with_control_plane(control_plane_url: str, enrollment_token: str) -> dict:
    identity = detect_host_identity()
    payload = {
        "enrollment_token": enrollment_token,
        "hostname": socket.gethostname(),
        "agent_version": "0.2.0",
        "os_name": identity.distro_id,
        "os_version": identity.version_id or "unknown",
        "kernel_version": identity.kernel or "unknown",
        "architecture": identity.architecture or "unknown",
        "capabilities": probe_host_capabilities(),
    }
    with httpx.Client(timeout=20.0) as client:
        resp = client.post(f"{control_plane_url.rstrip('/')}/api/v1/agents/enroll", json=payload)
        resp.raise_for_status()
        return resp.json()


def send_heartbeat(control_plane_url: str, credential: str) -> None:
    payload = {
        "agent_version": "0.2.0",
        "metrics": collect_host_metrics(),
        "capabilities": probe_host_capabilities(),
    }
    base = control_plane_url.rstrip("/")
    with httpx.Client(timeout=20.0) as client:
        resp = client.post(f"{base}/api/v1/agents/heartbeat", json=payload, headers=_agent_headers(credential))
        resp.raise_for_status()
        for job in resp.json().get("pending_jobs", []):
            result = execute_allowlisted_job(job["job_type"], job.get("payload_json", {}))
            status = "completed" if result.get("ok") else "failed"
            client.post(
                f"{base}/api/v1/agents/jobs/{job['id']}/result",
                json={"status": status, "result": result, "error_message": None if status == "completed" else result.get("message")},
                headers=_agent_headers(credential),
            )


def main() -> int:
    parser = argparse.ArgumentParser(description="Control Plane Server Agent")
    parser.add_argument("--control-plane-url", default=os.environ.get("CONTROL_PLANE_URL", "http://127.0.0.1:8000"))
    parser.add_argument("--enroll-token", default=os.environ.get("AGENT_ENROLL_TOKEN", ""))
    parser.add_argument("--credential", default=os.environ.get("AGENT_CREDENTIAL", ""))
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()

    credential = args.credential
    if args.enroll_token and not credential:
        enrolled = enroll_with_control_plane(args.control_plane_url, args.enroll_token)
        credential = enrolled["agent_credential"]
        print(f"Enrolled server_id={enrolled['server_id']}")

    if not credential:
        print("Provide --enroll-token or --credential / AGENT_CREDENTIAL")
        return 1

    while True:
        send_heartbeat(args.control_plane_url, credential)
        if args.once:
            break
        time.sleep(30)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
