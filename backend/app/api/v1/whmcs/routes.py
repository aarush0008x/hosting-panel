"""WHMCS integration configuration, API token rotation, module download, and provisioning webhook."""

from pathlib import Path

from fastapi import APIRouter, Depends, Header, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session as OrmSession

from app.api.deps import AuthContext, get_client_ip, require_permission
from app.db.session import get_db
from app.schemas.extras import WhmcsConfigResponse, WhmcsConfigUpdateRequest, WhmcsProvisionRequest
from app.services.extras_service import ExtrasService

router = APIRouter(prefix="/whmcs", tags=["WHMCS Integration"])


@router.get("/config", response_model=WhmcsConfigResponse)
def get_whmcs_config(
    ctx: AuthContext = Depends(require_permission("resellers:manage", enforce_csrf=False)),
    db: OrmSession = Depends(get_db),
) -> WhmcsConfigResponse:
    row = ExtrasService(db).get_whmcs_config(organization_id=ctx.organization.id)
    if row is None:
        return WhmcsConfigResponse(configured=False, whmcs_url="", whmcs_identifier="", is_active=False)
    return WhmcsConfigResponse(
        configured=True,
        whmcs_url=row.whmcs_url,
        whmcs_identifier=row.whmcs_identifier,
        api_token_prefix=row.api_token_prefix,
        is_active=row.is_active,
    )


@router.post("/config", response_model=WhmcsConfigResponse)
def save_whmcs_config(
    payload: WhmcsConfigUpdateRequest,
    request: Request,
    rotate_token: bool = False,
    ctx: AuthContext = Depends(require_permission("resellers:manage")),
    db: OrmSession = Depends(get_db),
) -> WhmcsConfigResponse:
    row, new_token = ExtrasService(db).upsert_whmcs_config(
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        whmcs_url=payload.whmcs_url,
        whmcs_identifier=payload.whmcs_identifier,
        rotate_token=rotate_token,
        ip_client=get_client_ip(request),
    )
    return WhmcsConfigResponse(
        configured=True,
        whmcs_url=row.whmcs_url,
        whmcs_identifier=row.whmcs_identifier,
        api_token_prefix=row.api_token_prefix,
        is_active=row.is_active,
        new_api_token=new_token,
    )


@router.post("/provision")
def whmcs_provision(
    payload: WhmcsProvisionRequest,
    request: Request,
    x_whmcs_token: str | None = Header(default=None),
    db: OrmSession = Depends(get_db),
) -> dict:
    return ExtrasService(db).execute_whmcs_provision(
        api_token=x_whmcs_token,
        payload=payload,
        ip_client=get_client_ip(request),
    )


@router.get("/module-download", response_class=PlainTextResponse)
def download_whmcs_module(
    _ctx: AuthContext = Depends(require_permission("resellers:manage", enforce_csrf=False)),
) -> PlainTextResponse:
    module_path = Path(__file__).resolve().parents[5] / "integrations" / "whmcs" / "modules" / "servers" / "hostingpanel" / "hostingpanel.php"
    return PlainTextResponse(
        content=module_path.read_text(encoding="utf-8"),
        headers={"Content-Disposition": 'attachment; filename="hostingpanel.php"'},
    )
