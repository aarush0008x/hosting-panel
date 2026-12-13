"use client";

import React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  CreditCard,
  Globe,
  KeyRound,
  LifeBuoy,
  Plug,
  Server,
  ShieldCheck,
  Sliders,
  Store,
  UserCheck,
  Users,
} from "lucide-react";
import { useAuth } from "@/components/providers";
import {
  Alert,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Skeleton,
  StatusIndicator,
} from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import type { DashboardOverviewResponse } from "@/types/api";

const WHM_SECTIONS = [
  {
    title: "Server Configuration & Fleet",
    items: [
      { href: "/dashboard/servers", label: "Server Inventory", desc: "Register servers, enrollment tokens & live telemetry", icon: Server, perm: "servers:read" },
      { href: "/dashboard/hosting", label: "Packages & Hosting Accounts", desc: "Quota packages, accounts & vhost configs", icon: Globe, perm: "hosting:read" },
      { href: "/dashboard/php-ini", label: "MultiPHP INI Editor", desc: "Edit per-website PHP INI & FPM directives", icon: Sliders, perm: "hosting:manage" },
    ],
  },
  {
    title: "Account, Reseller & WHMCS Functions",
    items: [
      { href: "/dashboard/customers", label: "Customer Accounts", desc: "Create, suspend, and activate customer tenants", icon: UserCheck, perm: "customers:manage" },
      { href: "/dashboard/resellers", label: "Reseller Center", desc: "Manage reseller allocations & disk quotas", icon: Store, perm: "resellers:manage" },
      { href: "/dashboard/whmcs", label: "WHMCS Integration", desc: "API tokens & WHMCS server module download", icon: Plug, perm: "resellers:manage" },
    ],
  },
  {
    title: "Access Control & Compliance",
    items: [
      { href: "/dashboard/team", label: "Team & Organization", desc: "Staff members & organization profile", icon: Users, perm: "users:read" },
      { href: "/dashboard/roles", label: "Roles & RBAC", desc: "Inspect system roles & permissions", icon: ShieldCheck, perm: "roles:read" },
      { href: "/dashboard/audit", label: "Security Audit Logs", desc: "Review immutable tenant/platform actions", icon: Activity, perm: "audit:read" },
    ],
  },
  {
    title: "Commercial, Licensing & Support",
    items: [
      { href: "/dashboard/billing", label: "Billing & Plans", desc: "Products, subscriptions, invoices & webhooks", icon: CreditCard, perm: "billing:read" },
      { href: "/dashboard/licensing", label: "Commercial Licensing", desc: "Issue & revoke Ed25519 signed licenses", icon: KeyRound, perm: "licensing:manage" },
      { href: "/dashboard/support", label: "Support Queue", desc: "Manage incoming organization tickets", icon: LifeBuoy, perm: "support:manage" },
    ],
  },
];

export default function WhmHomePage() {
  const { session, hasPermission } = useAuth();

  const canAccessWhm =
    hasPermission("servers:read") ||
    hasPermission("customers:manage") ||
    hasPermission("resellers:manage") ||
    hasPermission("platform:manage");

  const overview = useQuery({
    queryKey: ["dashboard-overview", session?.active_organization.id],
    queryFn: () => apiRequest<DashboardOverviewResponse>("/dashboard/overview"),
    enabled: Boolean(session) && canAccessWhm,
  });

  if (!canAccessWhm) {
    return (
      <Alert tone="warning" title="Website Panel Account">
        <p className="mb-3">
          WHM Server Administration is restricted to Platform Owners, Administrators, Resellers, and Staff.
        </p>
        <Link href="/cpanel">
          <Button size="sm">Go to Website Panel (cPanel)</Button>
        </Link>
      </Alert>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">
            WHM Infrastructure &amp; Provider Panel
          </h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Central server fleet, customer/reseller provisioning, RBAC, billing, and licensing for{" "}
            <span className="font-medium text-[var(--text-primary)]">{session?.active_organization.name}</span>.
          </p>
        </div>
        <div className="flex items-center gap-3">
          {overview.data && (
            <>
              <StatusIndicator
                status={overview.data.system_health.api === "healthy" ? "healthy" : "degraded"}
                label="API Healthy"
              />
              <StatusIndicator
                status={overview.data.system_health.database === "healthy" ? "healthy" : "degraded"}
                label="Database Connected"
              />
            </>
          )}
          <Link href="/cpanel">
            <Button variant="secondary" size="sm">Open Website Panel</Button>
          </Link>
        </div>
      </div>

      {overview.isLoading ? (
        <div className="grid gap-4 sm:grid-cols-4">
          <Skeleton className="h-24" />
          <Skeleton className="h-24" />
          <Skeleton className="h-24" />
          <Skeleton className="h-24" />
        </div>
      ) : overview.data ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { label: "Registered Servers", value: overview.data.metrics.servers ?? 0 },
            { label: "Customers", value: overview.data.metrics.customers ?? 0 },
            { label: "Active Subscriptions", value: overview.data.metrics.active_subscriptions ?? 0 },
            { label: "Open Support Tickets", value: overview.data.metrics.open_tickets ?? 0 },
          ].map((stat) => (
            <Card key={stat.label}>
              <CardContent>
                <p className="text-xs font-medium text-[var(--text-muted)]">{stat.label}</p>
                <p className="mt-1 text-2xl font-semibold text-[var(--text-primary)]">{stat.value}</p>
              </CardContent>
            </Card>
          ))}
        </div>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-2">
        {WHM_SECTIONS.map((sec) => {
          const allowed = sec.items.filter((i) => !i.perm || hasPermission(i.perm));
          if (allowed.length === 0) return null;
          return (
            <Card key={sec.title}>
              <CardHeader>
                <CardTitle>{sec.title}</CardTitle>
              </CardHeader>
              <CardContent className="grid gap-3 sm:grid-cols-2">
                {allowed.map((item) => {
                  const Icon = item.icon;
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      className="flex items-start gap-3 rounded-xl border border-[var(--border-subtle)] p-3.5 hover:bg-[var(--surface-subtle)] transition-colors"
                    >
                      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-elevated)] text-[var(--text-primary)]">
                        <Icon className="h-4 w-4" aria-hidden="true" />
                      </div>
                      <div className="min-w-0">
                        <p className="text-sm font-medium text-[var(--text-primary)]">{item.label}</p>
                        <p className="text-xs text-[var(--text-secondary)] leading-snug">{item.desc}</p>
                      </div>
                    </Link>
                  );
                })}
              </CardContent>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
