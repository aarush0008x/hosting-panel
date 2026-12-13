"""Server Agent enrollment, replay-protected heartbeat, and job completion endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request
from sqlalchemy.orm import Session as OrmSession

from app.api.deps import get_client_ip
from app.db.session import get_db
from app.schemas.phase2 import (
    AgentEnrollRequest,
    AgentEnrollResponse,
    AgentHeartbeatRequest,
    AgentHeartbeatResponse,
    AgentJobResultRequest,
    BackgroundJobResponse,
)
from app.services.server_service import ServerService

router = APIRouter(prefix="/agents", tags=["Server Agents"])


@router.post("/enroll", response_model=AgentEnrollResponse)
def enroll_agent(
    payload: AgentEnrollRequest,
    request: Request,
    db: OrmSession = Depends(get_db),
) -> AgentEnrollResponse:
    server_id, credential = ServerService(db).enroll_agent(payload, get_client_ip(request))
    return AgentEnrollResponse(
        server_id=server_id,
        agent_credential=credential,
        heartbeat_interval_seconds=30,
    )


@router.post("/heartbeat", response_model=AgentHeartbeatResponse)
def agent_heartbeat(
    payload: AgentHeartbeatRequest,
    authorization: str | None = Header(default=None),
    x_agent_timestamp: str | None = Header(default=None),
    x_agent_nonce: str | None = Header(default=None),
    db: OrmSession = Depends(get_db),
) -> AgentHeartbeatResponse:
    svc = ServerService(db)
    server, agent = svc.authenticate_agent(authorization, x_agent_timestamp, x_agent_nonce)
    jobs = svc.record_heartbeat(server=server, agent=agent, payload=payload)
    return AgentHeartbeatResponse(
        status="accepted",
        pending_jobs=[BackgroundJobResponse.model_validate(j) for j in jobs],
    )


@router.post("/jobs/{job_id}/result", response_model=BackgroundJobResponse)
def submit_job_result(
    job_id: UUID,
    payload: AgentJobResultRequest,
    authorization: str | None = Header(default=None),
    x_agent_timestamp: str | None = Header(default=None),
    x_agent_nonce: str | None = Header(default=None),
    db: OrmSession = Depends(get_db),
) -> BackgroundJobResponse:
    svc = ServerService(db)
    server, _agent = svc.authenticate_agent(authorization, x_agent_timestamp, x_agent_nonce)
    job = svc.complete_job(
        server=server,
        job_id=job_id,
        status=payload.status,
        result=payload.result,
        error_message=payload.error_message,
    )
    return BackgroundJobResponse.model_validate(job)
