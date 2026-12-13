"""Pydantic schemas for PHP INI Editor, Cron Jobs, App/WHMCS Installer, and WHMCS Integration."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


MEMORY_REGEX = r"^(?:[1-9][0-9]{1,3})[MG]$"
CRON_REGEX = r"^([*0-9,/-]+\s+){4}[*0-9,/-]+$"
SAFE_SCRIPT_REGEX = r"^[a-zA-Z0-9_./-]{1,200}$"


class PhpIniDirectives(BaseModel):
    memory_limit: str = Field(default="256M", pattern=MEMORY_REGEX)
    upload_max_filesize: str = Field(default="64M", pattern=MEMORY_REGEX)
    post_max_size: str = Field(default="64M", pattern=MEMORY_REGEX)
    max_execution_time: int = Field(default=60, ge=10, le=600)
    max_input_time: int = Field(default=60, ge=10, le=600)
    max_input_vars: int = Field(default=3000, ge=100, le=20000)
    display_errors: Literal["Off", "On"] = "Off"
    date_timezone: str = Field(default="UTC", min_length=3, max_length=64, pattern=r"^[A-Za-z0-9_/+.-]+$")
    session_gc_maxlifetime: int = Field(default=1440, ge=60, le=86400)


class PhpIniUpdateRequest(BaseModel):
    php_version: Literal["8.1", "8.2", "8.3", "8.4"] = "8.3"
    directives: PhpIniDirectives


class PhpIniResponse(BaseModel):
    website_id: UUID
    primary_domain: str
    php_version: str
    directives: PhpIniDirectives
    user_ini_preview: str
    fpm_pool_preview: str
    updated_at: datetime | None = None


class CronJobCreateRequest(BaseModel):
    website_id: UUID
    schedule_expr: str = Field(min_length=9, max_length=64, pattern=CRON_REGEX)
    script_path: str = Field(min_length=1, max_length=200, pattern=SAFE_SCRIPT_REGEX)

    @field_validator("script_path")
    @classmethod
    def check_no_traversal(cls, value: str) -> str:
        if ".." in value or value.startswith("/"):
            raise ValueError("Script path must be relative to public_html without '..'")
        return value


class CronJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    website_id: UUID
    schedule_expr: str
    script_path: str
    enabled: bool
    created_at: datetime


class AppInstallRequest(BaseModel):
    website_id: UUID
    app_slug: Literal["php_starter", "whmcs_preflight"]
    install_path: str = Field(default="", max_length=120, pattern=r"^[a-zA-Z0-9_/-]*$")


class InstalledAppResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    website_id: UUID
    app_slug: str
    version: str
    install_path: str
    status: str
    created_at: datetime


class WhmcsConfigUpdateRequest(BaseModel):
    whmcs_url: str = Field(default="", max_length=255)
    whmcs_identifier: str = Field(default="", max_length=128)


class WhmcsConfigResponse(BaseModel):
    configured: bool
    whmcs_url: str
    whmcs_identifier: str
    api_token_prefix: str | None = None
    is_active: bool = False
    new_api_token: str | None = None


class WhmcsProvisionRequest(BaseModel):
    action: Literal["test_connection", "create_account", "suspend_account", "unsuspend_account", "terminate_account"]
    system_username: str | None = Field(default=None, min_length=3, max_length=32, pattern=r"^[a-z][a-z0-9_]{2,31}$")
    domain: str | None = Field(default=None, min_length=3, max_length=253)
    package_name: str | None = Field(default=None, max_length=120)
    customer_email: str | None = Field(default=None, max_length=255)
