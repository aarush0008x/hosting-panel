"use client";

import React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import {
  Archive,
  ArrowUpRight,
  Boxes,
  Clock,
  CreditCard,
  Database,
  FolderOpen,
  Globe,
  LifeBuoy,
  Lock,
  Mail,
  Network,
  Plus,
  Settings,
  Sliders,
} from "lucide-react";
import { useAuth } from "@/components/providers";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
  Skeleton,
} from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import type { DashboardOverviewResponse, WebsiteItem } from "@/types/api";

const TOOL_GROUPS = [
  {
    title: "Files, Apps & PHP",
    items: [
      { href: "/dashboard/files", label: "File Manager", desc: "Browse, upload, edit & manage permissions", icon: FolderOpen },
      { href: "/dashboard/apps", label: "App & WHMCS Installer", desc: "Install WHMCS zip or PHP starter apps", icon: Boxes },
      { href: "/dashboard/php-ini", label: "MultiPHP INI Editor", desc: "memory_limit, upload size & PHP version", icon: Sliders },
      { href: "/dashboard/hosting", label: "Websites & Domains", desc: "Domains, PHP versions & Nginx vhosts", icon: Globe },
      { href: "/dashboard/cron", label: "Cron Jobs", desc: "Schedule recurring PHP automation tasks", icon: Clock },
      { href: "/dashboard/backups", label: "Backups", desc: "Create SHA-256 archives & restore files", icon: Archive },
    ],
  },
  {
    title: "Databases & DNS",
    items: [
      { href: "/dashboard/databases", label: "Databases & Users", desc: "MariaDB / PostgreSQL databases & grants", icon: Database },
      { href: "/dashboard/dns", label: "DNS Zone Editor", desc: "A, AAAA, CNAME, MX, TXT, NS & SRV", icon: Network },
    ],
  },
  {
    title: "Email & Security",
    items: [
      { href: "/dashboard/email", label: "Email Accounts", desc: "Mailboxes, forwarders & SPF/DKIM/DMARC", icon: Mail },
      { href: "/dashboard/ssl", label: "SSL / TLS", desc: "Issue ACME certificates & inspect PEMs", icon: Lock },
      { href: "/dashboard/settings", label: "Account & MFA", desc: "Password, TOTP MFA & active sessions", icon: Settings },
    ],
  },
  {
    title: "Billing & Support",
    items: [
      { href: "/dashboard/billing", label: "Plans & Invoices", desc: "View subscriptions and billing history", icon: CreditCard },
      { href: "/dashboard/support", label: "Support Tickets", desc: "Open and track support requests", icon: LifeBuoy },
    ],
  },
];

export default function CpanelHomePage() {
  const { session } = useAuth();

  const overview = useQuery({
    queryKey: ["dashboard-overview", session?.active_organization.id],
    queryFn: () => apiRequest<DashboardOverviewResponse>("/dashboard/overview"),
    enabled: Boolean(session),
  });

  const websites = useQuery({
    queryKey: ["hosting-websites", session?.active_organization.id],
    queryFn: () => apiRequest<WebsiteItem[]>("/hosting/websites"),
    enabled: Boolean(session),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">
            Website Control Panel
          </h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Manage your websites, files, databases, DNS, SSL certificates, email, and backups for{" "}
            <span className="font-medium text-[var(--text-primary)]">{session?.active_organization.name}</span>.
          </p>
        </div>
        <Link href="/dashboard/hosting">
          <Button size="sm">
            <Plus className="h-4 w-4" aria-hidden="true" />
            Add Website
          </Button>
        </Link>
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
            { label: "Websites", value: overview.data.metrics.websites ?? 0 },
            { label: "Domains", value: overview.data.metrics.domains ?? 0 },
            { label: "Hosting Accounts", value: overview.data.metrics.hosting_accounts ?? 0 },
            { label: "Active Subscriptions", value: overview.data.metrics.active_subscriptions ?? 0 },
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

      <Card>
        <CardHeader className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle>Your Websites</CardTitle>
            <CardDescription>Jump directly into files, PHP configuration, or SSL for any website.</CardDescription>
          </div>
          <Link href="/dashboard/hosting">
            <Button variant="secondary" size="sm">Manage All</Button>
          </Link>
        </CardHeader>
        <CardContent>
          {websites.isLoading ? (
            <Skeleton className="h-28 w-full" />
          ) : !websites.data?.length ? (
            <EmptyState
              icon={<Globe className="h-5 w-5" />}
              title="No websites provisioned yet"
              description="Provision a website to unlock the sandboxed File Manager, Nginx vhost preview, and PHP controls."
              action={
                <Link href="/dashboard/hosting">
                  <Button size="sm">Provision First Website</Button>
                </Link>
              }
            />
          ) : (
            <div className="grid gap-3 md:grid-cols-2">
              {websites.data.map((site) => (
                <div
                  key={site.id}
                  className="flex items-center justify-between rounded-xl border border-[var(--border-subtle)] p-4"
                >
                  <div className="space-y-1 min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="truncate font-medium text-sm text-[var(--text-primary)]">
                        {site.primary_domain}
                      </span>
                      <Badge tone="success">PHP {site.php_version}</Badge>
                    </div>
                    <p className="truncate font-mono text-xs text-[var(--text-muted)]">{site.document_root}</p>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <Link href="/dashboard/files">
                      <Button variant="secondary" size="sm">
                        Files <ArrowUpRight className="h-3.5 w-3.5" />
                      </Button>
                    </Link>
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        {TOOL_GROUPS.map((group) => (
          <Card key={group.title}>
            <CardHeader>
              <CardTitle>{group.title}</CardTitle>
            </CardHeader>
            <CardContent className="grid gap-3 sm:grid-cols-2">
              {group.items.map((item) => {
                const Icon = item.icon;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className="group flex items-start gap-3 rounded-xl border border-[var(--border-subtle)] p-3.5 hover:bg-[var(--surface-subtle)] transition-colors"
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
        ))}
      </div>
    </div>
  );
}
