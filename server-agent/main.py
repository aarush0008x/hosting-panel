"""Phase 2 Server Agent scaffold — strict allowlisted operation executor."""

from fastapi import FastAPI

from distro import detect_host_identity

app = FastAPI(
    title="Server Management Agent",
    version="0.1.0",
    description="Authenticated, allowlisted Linux server agent (Phase 2 enrollment in progress).",
)


@app.get("/health")
def agent_health() -> dict[str, object]:
    identity = detect_host_identity()
    return {
        "status": "ready",
        "phase": "skeleton",
        "distro": identity.distro_id,
        "version": identity.version_id,
        "architecture": identity.architecture,
        "package_manager": identity.package_manager,
        "supported_target": identity.is_supported_target,
    }
