"""Pydantic schemas for Customers, Resellers, Support, Billing, Payments, and Licensing."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class CustomerCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    company_name: str | None = Field(default=None, max_length=150)
    contact_email: EmailStr
    password: str = Field(min_length=10, max_length=128)


class CustomerStatusUpdate(BaseModel):
    status: Literal["active", "suspended"]


class CustomerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    reseller_id: UUID | None
    company_name: str | None
    contact_email: EmailStr
    status: str
    created_at: datetime


class ResellerCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    organization_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    max_customers: int = Field(default=25, ge=1, le=10000)
    max_disk_gb: int = Field(default=250, ge=10)
    max_bandwidth_gb: int = Field(default=2000, ge=10)


class ResellerUpdate(BaseModel):
    max_customers: int | None = Field(default=None, ge=1)
    max_disk_gb: int | None = Field(default=None, ge=10)
    max_bandwidth_gb: int | None = Field(default=None, ge=10)
    status: Literal["active", "suspended"] | None = None


class ResellerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    max_customers: int
    max_disk_gb: int
    max_bandwidth_gb: int
    status: str
    allocated_customers: int = 0
    created_at: datetime


class SupportTicketCreate(BaseModel):
    subject: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=5, max_length=5000)
    priority: Literal["low", "normal", "high", "urgent"] = "normal"


class SupportTicketStatusUpdate(BaseModel):
    status: Literal["open", "in_progress", "resolved", "closed"]


class SupportTicketResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    created_by_user_id: UUID | None
    subject: str
    description: str
    priority: str
    status: str
    created_at: datetime


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    title: str
    message: str
    severity: str
    is_read: bool
    created_at: datetime


class BillingPlanCreate(BaseModel):
    code: str = Field(min_length=2, max_length=64, pattern=r"^[a-z0-9_-]+$")
    name: str = Field(min_length=2, max_length=120)
    billing_cycle: Literal["trial", "monthly", "annual", "custom"] = "monthly"
    price_amount: float = Field(ge=0.0)
    currency: str = Field(default="USD", min_length=3, max_length=8)
    max_servers: int = Field(default=1, ge=1)
    max_websites: int = Field(default=5, ge=1)
    disk_quota_mb: int = Field(default=10240, ge=100)
    is_reseller_plan: bool = False


class BillingPlanResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    billing_cycle: str
    price_amount: float
    currency: str
    max_servers: int
    max_websites: int
    disk_quota_mb: int
    is_reseller_plan: bool
    is_active: bool


class DiscountCodeCreate(BaseModel):
    code: str = Field(min_length=2, max_length=64, pattern=r"^[A-Z0-9_-]+$")
    percent_off: int = Field(ge=1, le=100)
    max_redemptions: int | None = Field(default=None, ge=1)


class DiscountCodeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    percent_off: int
    max_redemptions: int | None
    redemptions_count: int
    is_active: bool


class SubscriptionCreate(BaseModel):
    plan_code: str = Field(min_length=2, max_length=64)
    discount_code: str | None = Field(default=None, max_length=64)


class SubscriptionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    plan_code: str
    billing_cycle: str
    status: str
    current_period_start: datetime
    current_period_end: datetime
    created_at: datetime


class InvoiceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    subscription_id: UUID | None
    invoice_number: str
    currency: str
    subtotal_amount: float
    tax_amount: float
    total_amount: float
    status: str
    due_at: datetime | None
    created_at: datetime


class PaymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    invoice_id: UUID
    provider: str
    provider_reference: str | None
    amount: float
    currency: str
    status: str
    created_at: datetime


class RefundCreate(BaseModel):
    payment_id: UUID
    amount: float = Field(gt=0.0)
    reason: str = Field(min_length=3, max_length=255)


class RefundResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    payment_id: UUID
    amount: float
    reason: str
    status: str
    created_at: datetime


class PaymentGatewayStatusResponse(BaseModel):
    provider: str
    configured: bool
    webhook_configured: bool
    tax_rate_percent: float


class LicenseIssueRequest(BaseModel):
    organization_id: UUID
    tier: Literal["starter", "pro", "reseller", "enterprise"]
    max_servers: int = Field(ge=1, le=100000)
    valid_days: int = Field(default=365, ge=1, le=3650)
    entitlements: dict[str, Any] = Field(default_factory=dict)


class LicenseValidateRequest(BaseModel):
    license_key_id: str = Field(min_length=4, max_length=64)


class LicenseActivateRequest(BaseModel):
    license_key_id: str = Field(min_length=4, max_length=64)
    server_fingerprint: str = Field(min_length=8, max_length=128)
    hostname: str = Field(min_length=3, max_length=255)


class LicenseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    license_key_id: str
    tier: str
    max_servers: int
    entitlements_json: dict[str, Any]
    signature: str
    is_revoked: bool
    expires_at: datetime
    created_at: datetime


class LicenseValidationResponse(BaseModel):
    valid: bool
    signature_verified: bool
    license_key_id: str
    tier: str
    max_servers: int
    is_revoked: bool
    in_grace_period: bool
    grace_until: datetime | None
    expires_at: datetime
    reason: str


class LicenseActivationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    license_id: UUID
    server_fingerprint: str
    hostname: str
    status: str
    last_validated_at: datetime


class LicensePublicKeyResponse(BaseModel):
    algorithm: str
    public_key_pem: str
