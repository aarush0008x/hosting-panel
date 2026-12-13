"""Pydantic schemas for SSL certificates, Email hosting, and Backups."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class SslIssueRequest(BaseModel):
    domain_id: UUID
    issuer: Literal["letsencrypt", "letsencrypt_staging", "custom"] = "letsencrypt"


class SslInspectRequest(BaseModel):
    pem_certificate: str = Field(min_length=50, max_length=32768)


class SslInspectResponse(BaseModel):
    subject: str
    issuer: str
    serial_number: str
    not_valid_before: datetime
    not_valid_after: datetime
    san_domains: list[str]


class SslCertificateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    domain_id: UUID
    domain_name: str = ""
    issuer: str
    status: str
    expires_at: datetime | None
    acme_configured: bool = False
    created_at: datetime


class EmailAccountCreate(BaseModel):
    domain_id: UUID
    local_part: str = Field(min_length=1, max_length=64, pattern=r"^[a-zA-Z0-9._-]+$")
    password: str = Field(min_length=10, max_length=128)
    quota_mb: int = Field(default=1024, ge=50, le=102400)


class EmailAccountResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    domain_id: UUID
    address: str
    quota_mb: int
    status: str
    created_at: datetime


class EmailForwarderCreate(BaseModel):
    domain_id: UUID
    source_local_part: str = Field(min_length=1, max_length=64, pattern=r"^[a-zA-Z0-9._-]+$")
    destination_address: EmailStr


class EmailForwarderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    domain_id: UUID
    source_address: str
    destination_address: str
    created_at: datetime


class EmailDnsVerificationResponse(BaseModel):
    domain_name: str
    zone_present: bool
    has_mx: bool
    has_spf: bool
    has_dkim: bool
    has_dmarc: bool
    recommendations: list[str]


class BackupCreateRequest(BaseModel):
    hosting_account_id: UUID
    backup_type: Literal["full", "files_only"] = "full"


class BackupResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    hosting_account_id: UUID
    backup_type: str
    status: str
    storage_uri: str | None
    checksum_sha256: str | None
    size_bytes: int
    created_at: datetime


class BackupScheduleCreate(BaseModel):
    hosting_account_id: UUID
    frequency: Literal["daily", "weekly", "monthly"] = "daily"
    retention_count: int = Field(default=7, ge=1, le=90)


class BackupScheduleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    hosting_account_id: UUID
    frequency: str
    retention_count: int
    enabled: bool
    last_run_at: datetime | None
    created_at: datetime
