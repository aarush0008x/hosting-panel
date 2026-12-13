"""Asymmetric Ed25519 commercial licensing endpoints (private key never exposed)."""

from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session as OrmSession

from app.api.deps import AuthContext, get_client_ip, require_permission
from app.db.session import get_db
from app.schemas.phase6_7 import (
    LicenseActivateRequest,
    LicenseActivationResponse,
    LicenseIssueRequest,
    LicensePublicKeyResponse,
    LicenseResponse,
    LicenseValidateRequest,
    LicenseValidationResponse,
)
from app.services.licensing_service import LicensingService

router = APIRouter(prefix="/licenses", tags=["Licensing"])


@router.get("/public-key", response_model=LicensePublicKeyResponse)
def get_public_verification_key(db: OrmSession = Depends(get_db)) -> LicensePublicKeyResponse:
    """Public verification key only; private signing key never leaves the licensing server."""
    pem = LicensingService(db).get_public_key_pem()
    return LicensePublicKeyResponse(algorithm="Ed25519", public_key_pem=pem)


@router.get("", response_model=list[LicenseResponse])
def list_licenses(
    _ctx: AuthContext = Depends(require_permission("licensing:manage", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> list[LicenseResponse]:
    return [LicenseResponse.model_validate(lic) for lic in LicensingService(db).list_licenses()]


@router.post("", response_model=LicenseResponse, status_code=201)
def issue_license(
    payload: LicenseIssueRequest,
    request: Request,
    ctx: AuthContext = Depends(require_permission("licensing:manage")),
    db: OrmSession = Depends(get_db),
) -> LicenseResponse:
    lic = LicensingService(db).issue_license(
        actor_user_id=ctx.user.id,
        organization_id=payload.organization_id,
        tier=payload.tier,
        max_servers=payload.max_servers,
        valid_days=payload.valid_days,
        entitlements=payload.entitlements,
        ip_client=get_client_ip(request),
    )
    return LicenseResponse.model_validate(lic)


@router.post("/{license_id}/revoke", response_model=LicenseResponse)
def revoke_license(
    license_id: UUID,
    request: Request,
    ctx: AuthContext = Depends(require_permission("licensing:manage")),
    db: OrmSession = Depends(get_db),
) -> LicenseResponse:
    lic = LicensingService(db).revoke_license(
        license_id=license_id,
        actor_user_id=ctx.user.id,
        ip_client=get_client_ip(request),
    )
    return LicenseResponse.model_validate(lic)


@router.post("/validate", response_model=LicenseValidationResponse)
def validate_license(
    payload: LicenseValidateRequest,
    db: OrmSession = Depends(get_db),
) -> LicenseValidationResponse:
    return LicensingService(db).validate_license(license_key_id=payload.license_key_id)


@router.post("/activate", response_model=LicenseActivationResponse)
def activate_license(
    payload: LicenseActivateRequest,
    request: Request,
    db: OrmSession = Depends(get_db),
) -> LicenseActivationResponse:
    act = LicensingService(db).activate_license(
        license_key_id=payload.license_key_id,
        server_fingerprint=payload.server_fingerprint,
        hostname=payload.hostname,
        ip_client=get_client_ip(request),
    )
    return LicenseActivationResponse.model_validate(act)


@router.get("/{license_id}/activations", response_model=list[LicenseActivationResponse])
def list_activations(
    license_id: UUID,
    _ctx: AuthContext = Depends(require_permission("licensing:manage", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> list[LicenseActivationResponse]:
    rows = LicensingService(db).list_activations(license_id=license_id)
    return [LicenseActivationResponse.model_validate(r) for r in rows]
