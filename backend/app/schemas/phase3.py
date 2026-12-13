"""Pydantic schemas for hosting packages, accounts, websites, domains, and sandboxed files."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


DOMAIN_REGEX = r"^(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,63}$"


class HostingPackageCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    disk_quota_mb: int = Field(default=10240, ge=100)
    bandwidth_quota_mb: int = Field(default=102400, ge=100)
    max_websites: int = Field(default=5, ge=1)
    max_databases: int = Field(default=5, ge=0)
    max_email_accounts: int = Field(default=10, ge=0)


class HostingPackageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    name: str
    disk_quota_mb: int
    bandwidth_quota_mb: int
    max_websites: int
    max_databases: int
    max_email_accounts: int
    created_at: datetime


class HostingAccountCreate(BaseModel):
    customer_id: UUID | None = None
    package_id: UUID
    server_id: UUID | None = None
    system_username: str = Field(min_length=3, max_length=32, pattern=r"^[a-z][a-z0-9_]{2,31}$")


class HostingAccountStatusUpdate(BaseModel):
    status: Literal["active", "suspended"]


class HostingAccountResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    customer_id: UUID
    package_id: UUID
    server_id: UUID | None
    system_username: str
    status: str
    created_at: datetime


class WebsiteCreate(BaseModel):
    hosting_account_id: UUID
    primary_domain: str = Field(min_length=3, max_length=253, pattern=DOMAIN_REGEX)
    php_version: Literal["8.1", "8.2", "8.3", "8.4"] = "8.3"


class WebsiteUpdate(BaseModel):
    php_version: Literal["8.1", "8.2", "8.3", "8.4"] | None = None
    status: Literal["active", "disabled"] | None = None


class WebsiteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    hosting_account_id: UUID
    primary_domain: str
    document_root: str
    php_version: str
    status: str
    created_at: datetime
    nginx_vhost_preview: str = ""


class DomainCreate(BaseModel):
    website_id: UUID | None = None
    domain_name: str = Field(min_length=3, max_length=253, pattern=DOMAIN_REGEX)
    is_primary: bool = False


class DomainResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    website_id: UUID | None
    domain_name: str
    is_primary: bool
    created_at: datetime


class FileEntryResponse(BaseModel):
    name: str
    path: str
    is_dir: bool
    size_bytes: int
    permissions: str
    modified_at: datetime


class FileReadResponse(BaseModel):
    path: str
    content: str
    size_bytes: int


class FileWriteRequest(BaseModel):
    path: str = Field(min_length=1, max_length=500)
    content: str = Field(max_length=2_000_000)


class FileMkdirRequest(BaseModel):
    path: str = Field(min_length=1, max_length=500)


class FileRenameRequest(BaseModel):
    source_path: str = Field(min_length=1, max_length=500)
    target_path: str = Field(min_length=1, max_length=500)
