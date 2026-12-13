"""Pydantic schemas and strict validation for Databases and DNS Zones/Records."""

from datetime import datetime
import ipaddress
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


IDENTIFIER_REGEX = r"^[a-zA-Z][a-zA-Z0-9_]{1,62}$"
ZONE_REGEX = r"^(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,63}$"


class DatabaseCreate(BaseModel):
    hosting_account_id: UUID
    name: str = Field(pattern=IDENTIFIER_REGEX)
    engine: Literal["mariadb", "postgresql"] = "mariadb"


class DatabaseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    hosting_account_id: UUID
    name: str
    engine: str
    created_at: datetime
    connection_host: str = ""
    connection_port: int = 3306
    provisioning_mode: str = "control_plane_recorded"


class DatabaseUserCreate(BaseModel):
    database_id: UUID
    username: str = Field(pattern=IDENTIFIER_REGEX)
    password: str = Field(min_length=10, max_length=128)
    privileges: Literal["ALL", "READ_ONLY", "READ_WRITE"] = "ALL"


class DatabaseUserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    database_id: UUID
    username: str
    privileges: str
    created_at: datetime


class DnsZoneCreate(BaseModel):
    zone_name: str = Field(min_length=3, max_length=253, pattern=ZONE_REGEX)


class DnsZoneResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    zone_name: str
    serial: int
    created_at: datetime


class DnsRecordCreate(BaseModel):
    record_type: Literal["A", "AAAA", "CNAME", "MX", "TXT", "NS", "SRV"]
    name: str = Field(min_length=1, max_length=255)
    content: str = Field(min_length=1, max_length=2000)
    ttl: int = Field(default=3600, ge=60, le=86400)
    priority: int | None = Field(default=None, ge=0, le=65535)

    @model_validator(mode="after")
    def validate_record_payload(self) -> "DnsRecordCreate":
        rtype = self.record_type
        content = self.content.strip()
        if rtype == "A":
            try:
                ipaddress.IPv4Address(content)
            except ValueError as exc:
                raise ValueError("Invalid IPv4 address for A record") from exc
        elif rtype == "AAAA":
            try:
                ipaddress.IPv6Address(content)
            except ValueError as exc:
                raise ValueError("Invalid IPv6 address for AAAA record") from exc
        elif rtype in ("MX", "SRV") and self.priority is None:
            raise ValueError(f"priority is required for {rtype} records")
        elif rtype in ("CNAME", "NS", "MX") and " " in content:
            raise ValueError(f"{rtype} target must be a valid hostname without spaces")
        return self


class DnsRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    zone_id: UUID
    record_type: str
    name: str
    content: str
    ttl: int
    priority: int | None
    created_at: datetime
