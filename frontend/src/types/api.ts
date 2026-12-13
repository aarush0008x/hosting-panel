export interface User {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  email_verified: boolean;
  mfa_enabled: boolean;
  last_login_at: string | null;
  created_at: string;
}

export interface OrganizationSummary {
  id: string;
  name: string;
  slug: string;
  account_type: string;
  status: string;
  role_slug: string;
  role_name: string;
  permissions: string[];
}

export interface AuthMeResponse {
  user: User;
  active_organization: OrganizationSummary;
  organizations: OrganizationSummary[];
  csrf_token: string;
}

export interface AuthActionResponse {
  message: string;
  user: User;
  active_organization: OrganizationSummary;
  csrf_token: string;
  verification_token_preview?: string | null;
}

export interface SessionItem {
  id: string;
  organization_id: string;
  ip_address: string | null;
  user_agent: string | null;
  created_at: string;
  last_used_at: string | null;
  expires_at: string;
  revoked_at: string | null;
  is_current: boolean;
}

export interface OrganizationMember {
  member_id: string;
  user_id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  email_verified: boolean;
  role_slug: string;
  role_name: string;
  joined_at: string | null;
}

export interface PermissionItem {
  id: string;
  code: string;
  name: string;
  category: string;
  description: string;
}

export interface RoleItem {
  id: string;
  organization_id: string | null;
  slug: string;
  name: string;
  description: string;
  is_system: boolean;
  permissions: string[];
}

export interface AuditLogItem {
  id: string;
  organization_id: string | null;
  actor_user_id: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  status: string;
  ip_address: string | null;
  created_at: string;
  metadata_json: Record<string, unknown>;
}

export interface AuditLogListResponse {
  items: AuditLogItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface PlatformConfigResponse {
  product_name: string;
  tagline: string;
  version: string;
  support_email: string;
  environment: string;
}

export interface DashboardOverviewResponse {
  scope: string;
  organization_name: string;
  role_slug: string;
  metrics: Record<string, number>;
  recent_audit_events: AuditLogItem[];
  system_health: Record<string, string>;
}

// Phase 2 — Servers
export interface ServerItem {
  id: string;
  organization_id: string;
  hostname: string;
  ip_address: string;
  region: string;
  os_name: string | null;
  os_version: string | null;
  kernel_version: string | null;
  architecture: string | null;
  status: string;
  maintenance_mode: boolean;
  created_at: string;
  updated_at: string;
}

export interface ServerRegistrationResponse {
  server: ServerItem;
  enrollment_token: string;
  enrollment_expires_at: string;
}

export interface ServerCapability {
  id: string;
  capability_key: string;
  supported: boolean;
  version: string | null;
  details_json: Record<string, unknown>;
  updated_at: string;
}

export interface ServerMetric {
  id: string;
  cpu_percent: number;
  ram_used_mb: number;
  ram_total_mb: number;
  disk_used_gb: number;
  disk_total_gb: number;
  load_average_1m: number;
  network_rx_bytes: number;
  network_tx_bytes: number;
  recorded_at: string;
}

export interface BackgroundJob {
  id: string;
  server_id: string | null;
  job_type: string;
  status: string;
  payload_json: Record<string, unknown>;
  result_json: Record<string, unknown> | null;
  error_message: string | null;
  created_at: string;
}

export interface ServerDetailResponse {
  server: ServerItem;
  agent_version: string | null;
  last_heartbeat_at: string | null;
  agent_revoked_at: string | null;
  capabilities: ServerCapability[];
  latest_metric: ServerMetric | null;
  recent_jobs: BackgroundJob[];
}

// Phase 3 — Hosting & Files
export interface HostingPackage {
  id: string;
  name: string;
  disk_quota_mb: number;
  bandwidth_quota_mb: number;
  max_websites: number;
  max_databases: number;
  max_email_accounts: number;
}

export interface HostingAccount {
  id: string;
  customer_id: string;
  package_id: string;
  server_id: string | null;
  system_username: string;
  status: string;
  created_at: string;
}

export interface WebsiteItem {
  id: string;
  hosting_account_id: string;
  primary_domain: string;
  document_root: string;
  php_version: string;
  status: string;
  nginx_vhost_preview: string;
  created_at: string;
}

export interface DomainItem {
  id: string;
  website_id: string | null;
  domain_name: string;
  is_primary: boolean;
  created_at: string;
}

export interface FileEntry {
  name: string;
  path: string;
  is_dir: boolean;
  size_bytes: number;
  permissions: string;
  modified_at: string;
}

// Phase 4 — Databases & DNS
export interface DatabaseItem {
  id: string;
  hosting_account_id: string;
  name: string;
  engine: string;
  connection_host: string;
  connection_port: number;
  provisioning_mode: string;
  created_at: string;
}

export interface DatabaseUserItem {
  id: string;
  database_id: string;
  username: string;
  privileges: string;
  created_at: string;
}

export interface DnsZoneItem {
  id: string;
  zone_name: string;
  serial: number;
  created_at: string;
}

export interface DnsRecordItem {
  id: string;
  zone_id: string;
  record_type: string;
  name: string;
  content: string;
  ttl: number;
  priority: number | null;
}

// Phase 5 — SSL, Email, Backups
export interface SslCertificateItem {
  id: string;
  domain_id: string;
  domain_name: string;
  issuer: string;
  status: string;
  expires_at: string | null;
  acme_configured: boolean;
  created_at: string;
}

export interface EmailAccountItem {
  id: string;
  domain_id: string;
  address: string;
  quota_mb: number;
  status: string;
  created_at: string;
}

export interface EmailForwarderItem {
  id: string;
  domain_id: string;
  source_address: string;
  destination_address: string;
}

export interface EmailDnsVerification {
  domain_name: string;
  zone_present: boolean;
  has_mx: boolean;
  has_spf: boolean;
  has_dkim: boolean;
  has_dmarc: boolean;
  recommendations: string[];
}

export interface BackupItem {
  id: string;
  hosting_account_id: string;
  backup_type: string;
  status: string;
  checksum_sha256: string | null;
  size_bytes: number;
  created_at: string;
}

export interface BackupScheduleItem {
  id: string;
  hosting_account_id: string;
  frequency: string;
  retention_count: number;
  enabled: boolean;
}

// Phase 6-7 — Customers, Resellers, Support, Billing, Licensing
export interface CustomerItem {
  id: string;
  organization_id: string;
  reseller_id: string | null;
  company_name: string | null;
  contact_email: string;
  status: string;
  created_at: string;
}

export interface ResellerItem {
  id: string;
  organization_id: string;
  max_customers: number;
  max_disk_gb: number;
  max_bandwidth_gb: number;
  status: string;
  allocated_customers: number;
  created_at: string;
}

export interface SupportTicketItem {
  id: string;
  subject: string;
  description: string;
  priority: string;
  status: string;
  created_at: string;
}

export interface BillingPlanItem {
  id: string;
  code: string;
  name: string;
  billing_cycle: string;
  price_amount: number;
  currency: string;
  max_servers: number;
  max_websites: number;
  disk_quota_mb: number;
  is_reseller_plan: boolean;
}

export interface SubscriptionItem {
  id: string;
  plan_code: string;
  billing_cycle: string;
  status: string;
  current_period_start: string;
  current_period_end: string;
}

export interface InvoiceItem {
  id: string;
  invoice_number: string;
  currency: string;
  subtotal_amount: number;
  tax_amount: number;
  total_amount: number;
  status: string;
  created_at: string;
}

export interface PaymentItem {
  id: string;
  invoice_id: string;
  provider: string;
  provider_reference: string | null;
  amount: number;
  currency: string;
  status: string;
  created_at: string;
}

export interface PaymentGatewayStatus {
  provider: string;
  configured: boolean;
  webhook_configured: boolean;
  tax_rate_percent: number;
}

export interface LicenseItem {
  id: string;
  organization_id: string;
  license_key_id: string;
  tier: string;
  max_servers: number;
  entitlements_json: Record<string, unknown>;
  signature: string;
  is_revoked: boolean;
  expires_at: string;
  created_at: string;
}

export interface LicenseValidationResult {
  valid: boolean;
  signature_verified: boolean;
  license_key_id: string;
  tier: string;
  max_servers: number;
  is_revoked: boolean;
  in_grace_period: boolean;
  expires_at: string;
  reason: string;
}
