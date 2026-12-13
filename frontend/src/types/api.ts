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
