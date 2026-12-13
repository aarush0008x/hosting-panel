"""Server inventory, agent enrollment, replay-protected heartbeats, and allowlisted job dispatch."""

from datetime import datetime, timedelta, timezone
import threading
import time
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from app.core.config import get_settings
from app.core.exceptions import AuthenticationError, AuthorizationError, ConflictError, NotFoundError
from app.core.security import generate_opaque_token, hash_token
from app.models.infrastructure import BackgroundJob, Server, ServerAgent, ServerCapability, ServerMetric
from app.repositories.phase1 import AuditRepository
from app.schemas.phase2 import AgentEnrollRequest, AgentHeartbeatRequest, CapabilityInput

_NONCE_LOCK = threading.Lock()
_SEEN_NONCES: dict[str, float] = {}


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def check_and_record_replay(agent_key: str, timestamp_str: str | None, nonce: str | None, window_seconds: int) -> None:
    if not timestamp_str or not nonce or len(nonce) < 8:
        raise AuthenticationError("Missing agent replay-protection headers", code="replay_headers_required")
    try:
        ts = int(timestamp_str)
    except ValueError as exc:
        raise AuthenticationError("Invalid agent timestamp header", code="invalid_timestamp") from exc

    now = int(time.time())
    if abs(now - ts) > window_seconds:
        raise AuthenticationError("Agent request timestamp outside allowed window", code="timestamp_expired")

    cache_key = f"{agent_key}:{nonce}"
    with _NONCE_LOCK:
        cutoff = time.time() - window_seconds
        expired = [k for k, seen_at in _SEEN_NONCES.items() if seen_at < cutoff]
        for k in expired:
            _SEEN_NONCES.pop(k, None)
        if cache_key in _SEEN_NONCES:
            raise AuthenticationError("Replay nonce already used", code="replay_detected")
        _SEEN_NONCES[cache_key] = time.time()


class ServerService:
    def __init__(self, db: OrmSession) -> None:
        self.db = db
        self.settings = get_settings()
        self.audit = AuditRepository(db)

    def _get_scoped_server(self, server_id: UUID, *, organization_id: UUID, is_platform: bool) -> Server:
        server = self.db.scalar(select(Server).where(Server.id == server_id, Server.deleted_at.is_(None)))
        if server is None:
            raise NotFoundError("Server not found")
        if not is_platform and server.organization_id != organization_id:
            raise AuthorizationError("Access to this server is prohibited")
        return server

    def list_servers(self, *, organization_id: UUID, is_platform: bool) -> list[Server]:
        stmt = select(Server).where(Server.deleted_at.is_(None))
        if not is_platform:
            stmt = stmt.where(Server.organization_id == organization_id)
        return list(self.db.scalars(stmt.order_by(Server.created_at.desc())).all())

    def register_server(
        self,
        *,
        organization_id: UUID,
        actor_user_id: UUID,
        hostname: str,
        ip_address: str,
        region: str,
        ip_client: str | None,
    ) -> tuple[Server, str, datetime]:
        normalized_host = hostname.strip().lower()
        existing = self.db.scalar(select(Server).where(Server.hostname == normalized_host, Server.deleted_at.is_(None)))
        if existing is not None:
            raise ConflictError(f"Server '{normalized_host}' is already registered", code="hostname_exists")

        raw_token = generate_opaque_token(32)
        expires_at = _utc_now() + timedelta(minutes=self.settings.AGENT_ENROLLMENT_TTL_MINUTES)

        server = Server(
            organization_id=organization_id,
            hostname=normalized_host,
            ip_address=ip_address.strip(),
            region=region.strip(),
            status="pending_enrollment",
        )
        self.db.add(server)
        self.db.flush()

        agent = ServerAgent(
            server_id=server.id,
            enrollment_token_hash=hash_token(raw_token),
            enrollment_expires_at=expires_at,
        )
        self.db.add(agent)
        self.audit.log(
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            action="server.registered",
            resource_type="server",
            resource_id=str(server.id),
            ip_address=ip_client,
            metadata={"hostname": normalized_host, "region": region},
        )
        self.db.commit()
        self.db.refresh(server)
        return server, raw_token, expires_at

    def rotate_enrollment_token(
        self,
        *,
        server_id: UUID,
        organization_id: UUID,
        is_platform: bool,
        actor_user_id: UUID,
        ip_client: str | None,
    ) -> tuple[Server, str, datetime]:
        server = self._get_scoped_server(server_id, organization_id=organization_id, is_platform=is_platform)
        agent = self.db.scalar(select(ServerAgent).where(ServerAgent.server_id == server.id))
        if agent is None:
            agent = ServerAgent(server_id=server.id)
            self.db.add(agent)

        raw_token = generate_opaque_token(32)
        expires_at = _utc_now() + timedelta(minutes=self.settings.AGENT_ENROLLMENT_TTL_MINUTES)
        agent.enrollment_token_hash = hash_token(raw_token)
        agent.enrollment_expires_at = expires_at
        agent.credential_fingerprint = None
        agent.revoked_at = None
        server.status = "pending_enrollment"

        self.audit.log(
            organization_id=server.organization_id,
            actor_user_id=actor_user_id,
            action="server.enrollment_rotated",
            resource_type="server",
            resource_id=str(server.id),
            ip_address=ip_client,
        )
        self.db.commit()
        return server, raw_token, expires_at

    def revoke_agent(
        self,
        *,
        server_id: UUID,
        organization_id: UUID,
        is_platform: bool,
        actor_user_id: UUID,
        ip_client: str | None,
    ) -> Server:
        server = self._get_scoped_server(server_id, organization_id=organization_id, is_platform=is_platform)
        agent = self.db.scalar(select(ServerAgent).where(ServerAgent.server_id == server.id))
        if agent is not None:
            agent.revoked_at = _utc_now()
            agent.credential_fingerprint = None
            agent.enrollment_token_hash = None
        server.status = "revoked"
        self.audit.log(
            organization_id=server.organization_id,
            actor_user_id=actor_user_id,
            action="server.agent_revoked",
            resource_type="server",
            resource_id=str(server.id),
            ip_address=ip_client,
        )
        self.db.commit()
        self.db.refresh(server)
        return server

    def update_server(
        self,
        *,
        server_id: UUID,
        organization_id: UUID,
        is_platform: bool,
        actor_user_id: UUID,
        ip_address: str | None,
        region: str | None,
        maintenance_mode: bool | None,
        ip_client: str | None,
    ) -> Server:
        server = self._get_scoped_server(server_id, organization_id=organization_id, is_platform=is_platform)
        if ip_address is not None:
            server.ip_address = ip_address.strip()
        if region is not None:
            server.region = region.strip()
        if maintenance_mode is not None:
            server.maintenance_mode = maintenance_mode
        self.audit.log(
            organization_id=server.organization_id,
            actor_user_id=actor_user_id,
            action="server.updated",
            resource_type="server",
            resource_id=str(server.id),
            ip_address=ip_client,
            metadata={"maintenance_mode": server.maintenance_mode},
        )
        self.db.commit()
        self.db.refresh(server)
        return server

    def delete_server(
        self,
        *,
        server_id: UUID,
        organization_id: UUID,
        is_platform: bool,
        actor_user_id: UUID,
        ip_client: str | None,
    ) -> None:
        server = self._get_scoped_server(server_id, organization_id=organization_id, is_platform=is_platform)
        server.deleted_at = _utc_now()
        self.audit.log(
            organization_id=server.organization_id,
            actor_user_id=actor_user_id,
            action="server.deleted",
            resource_type="server",
            resource_id=str(server.id),
            ip_address=ip_client,
        )
        self.db.commit()

    def get_server_details(self, *, server_id: UUID, organization_id: UUID, is_platform: bool):
        server = self._get_scoped_server(server_id, organization_id=organization_id, is_platform=is_platform)
        agent = self.db.scalar(select(ServerAgent).where(ServerAgent.server_id == server.id))
        capabilities = list(
            self.db.scalars(
                select(ServerCapability).where(ServerCapability.server_id == server.id).order_by(ServerCapability.capability_key)
            ).all()
        )
        latest_metric = self.db.scalar(
            select(ServerMetric)
            .where(ServerMetric.server_id == server.id)
            .order_by(ServerMetric.recorded_at.desc())
            .limit(1)
        )
        recent_jobs = list(
            self.db.scalars(
                select(BackgroundJob)
                .where(BackgroundJob.server_id == server.id)
                .order_by(BackgroundJob.created_at.desc())
                .limit(20)
            ).all()
        )
        return server, agent, capabilities, latest_metric, recent_jobs

    def list_metrics(self, *, server_id: UUID, organization_id: UUID, is_platform: bool, limit: int = 50) -> list[ServerMetric]:
        server = self._get_scoped_server(server_id, organization_id=organization_id, is_platform=is_platform)
        return list(
            self.db.scalars(
                select(ServerMetric)
                .where(ServerMetric.server_id == server.id)
                .order_by(ServerMetric.recorded_at.desc())
                .limit(limit)
            ).all()
        )

    def create_job(
        self,
        *,
        server_id: UUID,
        organization_id: UUID,
        is_platform: bool,
        actor_user_id: UUID,
        job_type: str,
        payload: dict,
        ip_client: str | None,
    ) -> BackgroundJob:
        server = self._get_scoped_server(server_id, organization_id=organization_id, is_platform=is_platform)
        job = BackgroundJob(
            organization_id=server.organization_id,
            server_id=server.id,
            job_type=job_type,
            status="queued",
            payload_json=payload,
        )
        self.db.add(job)
        self.db.flush()
        self.audit.log(
            organization_id=server.organization_id,
            actor_user_id=actor_user_id,
            action="server.job_queued",
            resource_type="background_job",
            resource_id=str(job.id),
            ip_address=ip_client,
            metadata={"job_type": job_type, "server_id": str(server.id)},
        )
        self.db.commit()
        self.db.refresh(job)
        return job

    # --- Agent RPC handlers ---

    def _upsert_capabilities(self, server_id: UUID, caps: list[CapabilityInput]) -> None:
        if not caps:
            return
        existing = {
            c.capability_key: c
            for c in self.db.scalars(select(ServerCapability).where(ServerCapability.server_id == server_id)).all()
        }
        for item in caps:
            row = existing.get(item.capability_key)
            if row is None:
                self.db.add(
                    ServerCapability(
                        server_id=server_id,
                        capability_key=item.capability_key,
                        supported=item.supported,
                        version=item.version,
                        details_json=item.details,
                    )
                )
            else:
                row.supported = item.supported
                row.version = item.version
                row.details_json = item.details

    def enroll_agent(self, payload: AgentEnrollRequest, ip_client: str | None) -> tuple[UUID, str]:
        now = _utc_now()
        token_digest = hash_token(payload.enrollment_token)
        agent = self.db.scalar(select(ServerAgent).where(ServerAgent.enrollment_token_hash == token_digest))
        if agent is None or agent.revoked_at is not None:
            raise AuthenticationError("Invalid enrollment token", code="invalid_enrollment_token")
        if agent.enrollment_expires_at is None or _ensure_utc(agent.enrollment_expires_at) <= now:
            raise AuthenticationError("Enrollment token has expired", code="enrollment_expired")

        server = self.db.scalar(select(Server).where(Server.id == agent.server_id, Server.deleted_at.is_(None)))
        if server is None:
            raise NotFoundError("Server not found")

        new_credential = generate_opaque_token(48)
        agent.credential_fingerprint = hash_token(new_credential)
        agent.enrollment_token_hash = None
        agent.enrollment_expires_at = None
        agent.agent_version = payload.agent_version
        agent.last_heartbeat_at = now

        server.os_name = payload.os_name
        server.os_version = payload.os_version
        server.kernel_version = payload.kernel_version
        server.architecture = payload.architecture
        server.status = "online"

        self._upsert_capabilities(server.id, payload.capabilities)
        self.audit.log(
            organization_id=server.organization_id,
            actor_user_id=None,
            action="agent.enrolled",
            resource_type="server",
            resource_id=str(server.id),
            ip_address=ip_client,
            metadata={"os": f"{payload.os_name} {payload.os_version}", "arch": payload.architecture},
        )
        self.db.commit()
        return server.id, new_credential

    def authenticate_agent(self, bearer_token: str | None, timestamp_str: str | None, nonce: str | None) -> tuple[Server, ServerAgent]:
        if not bearer_token or not bearer_token.startswith("Bearer "):
            raise AuthenticationError("Missing agent bearer credential", code="missing_agent_credential")
        raw_cred = bearer_token.split(" ", 1)[1].strip()
        agent = self.db.scalar(select(ServerAgent).where(ServerAgent.credential_fingerprint == hash_token(raw_cred)))
        if agent is None or agent.revoked_at is not None:
            raise AuthenticationError("Invalid or revoked agent credential", code="invalid_agent_credential")

        check_and_record_replay(str(agent.server_id), timestamp_str, nonce, self.settings.AGENT_REPLAY_WINDOW_SECONDS)
        server = self.db.scalar(select(Server).where(Server.id == agent.server_id, Server.deleted_at.is_(None)))
        if server is None:
            raise AuthenticationError("Associated server is inactive", code="server_deleted")
        return server, agent

    def record_heartbeat(
        self,
        *,
        server: Server,
        agent: ServerAgent,
        payload: AgentHeartbeatRequest,
    ) -> list[BackgroundJob]:
        now = _utc_now()
        agent.agent_version = payload.agent_version
        agent.last_heartbeat_at = now
        server.status = "maintenance" if server.maintenance_mode else "online"

        self.db.add(
            ServerMetric(
                server_id=server.id,
                cpu_percent=payload.metrics.cpu_percent,
                ram_used_mb=payload.metrics.ram_used_mb,
                ram_total_mb=payload.metrics.ram_total_mb,
                disk_used_gb=payload.metrics.disk_used_gb,
                disk_total_gb=payload.metrics.disk_total_gb,
                load_average_1m=payload.metrics.load_average_1m,
                network_rx_bytes=payload.metrics.network_rx_bytes,
                network_tx_bytes=payload.metrics.network_tx_bytes,
                recorded_at=now,
            )
        )
        self._upsert_capabilities(server.id, payload.capabilities)

        queued_jobs = list(
            self.db.scalars(
                select(BackgroundJob)
                .where(BackgroundJob.server_id == server.id, BackgroundJob.status == "queued")
                .order_by(BackgroundJob.created_at.asc())
                .limit(10)
            ).all()
        )
        for job in queued_jobs:
            job.status = "running"
            job.started_at = now

        self.db.commit()
        return queued_jobs

    def complete_job(
        self,
        *,
        server: Server,
        job_id: UUID,
        status: str,
        result: dict | None,
        error_message: str | None,
    ) -> BackgroundJob:
        job = self.db.scalar(
            select(BackgroundJob).where(BackgroundJob.id == job_id, BackgroundJob.server_id == server.id)
        )
        if job is None:
            raise NotFoundError("Background job not found for this server")
        job.status = status
        job.result_json = result
        job.error_message = error_message
        job.finished_at = _utc_now()
        self.audit.log(
            organization_id=server.organization_id,
            actor_user_id=None,
            action=f"agent.job_{status}",
            resource_type="background_job",
            resource_id=str(job.id),
            status="success" if status == "completed" else "failure",
            metadata={"job_type": job.job_type},
        )
        self.db.commit()
        self.db.refresh(job)
        return job
