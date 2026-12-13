"""Pydantic schemas for server management, enrollment, telemetry, and allowlisted agent jobs."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


ALLOWED_JOB_TYPES = (
    "collect_metrics",
    "check_services",
    "validate_nginx",
    "reload_nginx",
    "check_ssl",
    "sync_dns",
    "provision_vhost",
    "create_backup",
)


class ServerCreateRequest(BaseModel):
    hostname: str = Field(min_length=3, max_length=255, pattern=r"^[a-zA-Z0-9.-]+$")
    ip_address: str = Field(min_length=3, max_length=64)
    region: str = Field(default="default", min_length=2, max_length=64)


class ServerUpdateRequest(BaseModel):
    ip_address: str | None = Field(default=None, min_length=3, max_length=64)
    region: str | None = Field(default=None, min_length=2, max_length=64)
    maintenance_mode: bool | None = None


class ServerJobCreateRequest(BaseModel):
    job_type: Literal[
        "collect_metrics",
        "check_services",
        "validate_nginx",
        "reload_nginx",
        "check_ssl",
        "sync_dns",
        "provision_vhost",
        "create_backup",
    ]
    payload: dict[str, Any] = Field(default_factory=dict)


class CapabilityInput(BaseModel):
    capability_key: str = Field(min_length=2, max_length=80)
    supported: bool
    version: str | None = Field(default=None, max_length=64)
    details: dict[str, Any] = Field(default_factory=dict)


class MetricsInput(BaseModel):
    cpu_percent: float = Field(ge=0.0, le=100.0)
    ram_used_mb: int = Field(ge=0)
    ram_total_mb: int = Field(gt=0)
    disk_used_gb: float = Field(ge=0.0)
    disk_total_gb: float = Field(gt=0.0)
    load_average_1m: float = Field(default=0.0, ge=0.0)
    network_rx_bytes: int = Field(default=0, ge=0)
    network_tx_bytes: int = Field(default=0, ge=0)


class AgentEnrollRequest(BaseModel):
    enrollment_token: str = Field(min_length=16, max_length=256)
    hostname: str = Field(min_length=3, max_length=255)
    agent_version: str = Field(default="0.2.0", max_length=32)
    os_name: str = Field(min_length=2, max_length=64)
    os_version: str = Field(min_length=1, max_length=32)
    kernel_version: str = Field(min_length=1, max_length=128)
    architecture: str = Field(min_length=2, max_length=32)
    capabilities: list[CapabilityInput] = Field(default_factory=list)


class AgentHeartbeatRequest(BaseModel):
    agent_version: str = Field(default="0.2.0", max_length=32)
    metrics: MetricsInput
    capabilities: list[CapabilityInput] = Field(default_factory=list)


class AgentJobResultRequest(BaseModel):
    status: Literal["completed", "failed"]
    result: dict[str, Any] | None = None
    error_message: str | None = Field(default=None, max_length=2000)


class ServerCapabilityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    capability_key: str
    supported: bool
    version: str | None
    details_json: dict[str, Any]
    updated_at: datetime


class ServerMetricResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    cpu_percent: float
    ram_used_mb: int
    ram_total_mb: int
    disk_used_gb: float
    disk_total_gb: float
    load_average_1m: float
    network_rx_bytes: int
    network_tx_bytes: int
    recorded_at: datetime


class BackgroundJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    server_id: UUID | None
    job_type: str
    status: str
    payload_json: dict[str, Any]
    result_json: dict[str, Any] | None
    error_message: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class ServerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    hostname: str
    ip_address: str
    region: str
    os_name: str | None
    os_version: str | None
    kernel_version: str | None
    architecture: str | None
    status: str
    maintenance_mode: bool
    created_at: datetime
    updated_at: datetime


class ServerRegistrationResponse(BaseModel):
    server: ServerResponse
    enrollment_token: str
    enrollment_expires_at: datetime


class ServerDetailResponse(BaseModel):
    server: ServerResponse
    agent_version: str | None
    last_heartbeat_at: datetime | None
    agent_revoked_at: datetime | None
    capabilities: list[ServerCapabilityResponse]
    latest_metric: ServerMetricResponse | None
    recent_jobs: list[BackgroundJobResponse]


class AgentEnrollResponse(BaseModel):
    server_id: UUID
    agent_credential: str
    heartbeat_interval_seconds: int


class AgentHeartbeatResponse(BaseModel):
    status: str
    pending_jobs: list[BackgroundJobResponse]
