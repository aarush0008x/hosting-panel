"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  Archive,
  Boxes,
  Building2,
  Clock,
  CreditCard,
  Database,
  FolderOpen,
  Globe,
  KeyRound,
  Layers,
  LayoutDashboard,
  LifeBuoy,
  Lock,
  LogOut,
  Mail,
  Menu,
  Moon,
  Network,
  Plug,
  Server,
  Settings,
  ShieldCheck,
  Sliders,
  Store,
  Sun,
  UserCheck,
  Users,
  X,
} from "lucide-react";
import { useAuth, useTheme, useToast } from "@/components/providers";
import { apiRequest } from "@/lib/api";
import { Badge, Button, Skeleton, cn } from "@/components/ui/primitives";

interface NavItem {
  href: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  permission?: string;
}

const CPANEL_NAV_ITEMS: NavItem[] = [
  { href: "/cpanel", label: "Website Panel Home", icon: LayoutDashboard },
  { href: "/dashboard/hosting", label: "Websites & Domains", icon: Globe, permission: "hosting:read" },
  { href: "/dashboard/apps", label: "App & WHMCS Installer", icon: Boxes, permission: "hosting:manage" },
  { href: "/dashboard/files", label: "File Manager", icon: FolderOpen, permission: "files:manage" },
  { href: "/dashboard/php-ini", label: "MultiPHP INI Editor", icon: Sliders, permission: "hosting:manage" },
  { href: "/dashboard/cron", label: "Cron Jobs", icon: Clock, permission: "hosting:manage" },
  { href: "/dashboard/databases", label: "Databases", icon: Database, permission: "databases:manage" },
  { href: "/dashboard/dns", label: "DNS Zone Editor", icon: Network, permission: "dns:manage" },
  { href: "/dashboard/ssl", label: "SSL / TLS", icon: Lock, permission: "ssl:manage" },
  { href: "/dashboard/email", label: "Email & Forwarders", icon: Mail, permission: "email:manage" },
  { href: "/dashboard/backups", label: "Backup & Restore", icon: Archive, permission: "backups:manage" },
  { href: "/dashboard/billing", label: "Billing & Invoices", icon: CreditCard, permission: "billing:read" },
  { href: "/dashboard/support", label: "Support Desk", icon: LifeBuoy, permission: "support:manage" },
  { href: "/dashboard/settings", label: "Account & MFA", icon: Settings },
];

const WHM_NAV_ITEMS: NavItem[] = [
  { href: "/whm", label: "WHM Home", icon: LayoutDashboard },
  { href: "/dashboard/servers", label: "Server Fleet", icon: Server, permission: "servers:read" },
  { href: "/dashboard/customers", label: "Customer Accounts", icon: UserCheck, permission: "customers:manage" },
  { href: "/dashboard/resellers", label: "Reseller Center", icon: Store, permission: "resellers:manage" },
  { href: "/dashboard/whmcs", label: "WHMCS Integration", icon: Plug, permission: "resellers:manage" },
  { href: "/dashboard/hosting", label: "Packages & Accounts", icon: Globe, permission: "hosting:read" },
  { href: "/dashboard/php-ini", label: "PHP INI Editor", icon: Sliders, permission: "hosting:manage" },
  { href: "/dashboard/team", label: "Team & Organization", icon: Users, permission: "users:read" },
  { href: "/dashboard/roles", label: "Roles & RBAC", icon: ShieldCheck, permission: "roles:read" },
  { href: "/dashboard/audit", label: "Audit Logs", icon: Activity, permission: "audit:read" },
  { href: "/dashboard/billing", label: "Plans & Billing", icon: CreditCard, permission: "billing:read" },
  { href: "/dashboard/licensing", label: "Licensing Server", icon: KeyRound, permission: "licensing:manage" },
  { href: "/dashboard/support", label: "Support Queue", icon: LifeBuoy, permission: "support:manage" },
  { href: "/dashboard/settings", label: "Account & Security", icon: Settings },
];

const WHM_PATH_PREFIXES = [
  "/whm",
  "/dashboard/servers",
  "/dashboard/customers",
  "/dashboard/resellers",
  "/dashboard/whmcs",
  "/dashboard/licensing",
  "/dashboard/team",
  "/dashboard/roles",
  "/dashboard/audit",
];

export function DashboardShell({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const { session, isLoading, isAuthenticated, brand, logout, refreshAuth, hasPermission } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const { notify } = useToast();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [switchingOrg, setSwitchingOrg] = useState(false);

  const canAccessWhm =
    hasPermission("servers:read") ||
    hasPermission("customers:manage") ||
    hasPermission("resellers:manage") ||
    hasPermission("platform:manage");

  const inferredMode: "whm" | "cpanel" =
    canAccessWhm && (WHM_PATH_PREFIXES.some((p) => pathname.startsWith(p)) || pathname === "/dashboard")
      ? "whm"
      : "cpanel";

  const [panelMode, setPanelMode] = useState<"whm" | "cpanel">(inferredMode);

  useEffect(() => {
    setPanelMode(inferredMode);
  }, [inferredMode]);

  useEffect(() => {
    if (!isLoading && !isAuthenticated) {
      router.replace(`/login?next=${encodeURIComponent(pathname)}`);
    }
  }, [isLoading, isAuthenticated, pathname, router]);

  if (isLoading || !isAuthenticated || !session) {
    return (
      <div className="min-h-screen bg-[var(--surface-canvas)] p-6">
        <div className="mx-auto max-w-6xl space-y-6">
          <Skeleton className="h-12 w-full" />
          <div className="grid gap-4 md:grid-cols-3">
            <Skeleton className="h-32" />
            <Skeleton className="h-32" />
            <Skeleton className="h-32" />
          </div>
          <Skeleton className="h-64 w-full" />
        </div>
      </div>
    );
  }

  const activeMode = canAccessWhm ? panelMode : "cpanel";
  const rawNav = activeMode === "whm" ? WHM_NAV_ITEMS : CPANEL_NAV_ITEMS;
  const visibleNav = rawNav.filter((item) => !item.permission || hasPermission(item.permission));

  const switchMode = (target: "whm" | "cpanel") => {
    setPanelMode(target);
    setMobileOpen(false);
    router.push(target === "whm" ? "/whm" : "/cpanel");
  };

  const handleSwitchOrg = async (organizationId: string) => {
    setSwitchingOrg(true);
    try {
      await apiRequest("/auth/switch-organization", {
        method: "POST",
        body: JSON.stringify({ organization_id: organizationId }),
      });
      await refreshAuth();
      notify("Switched active organization", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to switch organization", "error");
    } finally {
      setSwitchingOrg(false);
    }
  };

  const handleLogout = async () => {
    await logout();
    notify("Signed out", "info");
    router.push("/login");
  };

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between p-4">
      <div className="space-y-5">
        <div className="flex items-center justify-between px-2">
          <Link href={activeMode === "whm" ? "/whm" : "/cpanel"} className="flex items-center gap-2.5 text-[var(--text-primary)]">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-elevated)]">
              <Layers className="h-4 w-4" aria-hidden="true" />
            </span>
            <div>
              <span className="block text-sm font-semibold tracking-tight leading-tight">{brand.productName}</span>
              <span className="block text-[10px] font-medium uppercase tracking-wider text-[var(--text-muted)]">
                {activeMode === "whm" ? "WHM Admin" : "Website Panel"}
              </span>
            </div>
          </Link>
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            className="lg:hidden rounded-lg p-1 text-[var(--text-muted)] hover:bg-[var(--surface-subtle)]"
            aria-label="Close navigation"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {canAccessWhm && (
          <div className="grid grid-cols-2 gap-1 rounded-xl border border-[var(--border-subtle)] bg-[var(--surface-subtle)] p-1">
            <button
              type="button"
              onClick={() => switchMode("whm")}
              className={cn(
                "rounded-lg px-2.5 py-1.5 text-xs font-medium transition-colors cursor-pointer",
                activeMode === "whm"
                  ? "bg-[var(--surface-elevated)] text-[var(--text-primary)] shadow-2xs"
                  : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]",
              )}
            >
              WHM
            </button>
            <button
              type="button"
              onClick={() => switchMode("cpanel")}
              className={cn(
                "rounded-lg px-2.5 py-1.5 text-xs font-medium transition-colors cursor-pointer",
                activeMode === "cpanel"
                  ? "bg-[var(--surface-elevated)] text-[var(--text-primary)] shadow-2xs"
                  : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]",
              )}
            >
              cPanel
            </button>
          </div>
        )}

        <div className="space-y-1.5 px-1">
          <label htmlFor="org-switcher" className="flex items-center gap-1.5 text-[11px] font-medium uppercase tracking-wider text-[var(--text-muted)]">
            <Building2 className="h-3 w-3" aria-hidden="true" />
            Organization
          </label>
          <select
            id="org-switcher"
            disabled={switchingOrg}
            value={session.active_organization.id}
            onChange={(e) => handleSwitchOrg(e.target.value)}
            className="w-full h-9 rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-elevated)] px-2.5 text-xs font-medium text-[var(--text-primary)] focus:outline-none focus:ring-2 focus:ring-[var(--accent-blue)]/25"
          >
            {session.organizations.map((org) => (
              <option key={org.id} value={org.id}>
                {org.name} ({org.role_name})
              </option>
            ))}
          </select>
        </div>

        <nav className="space-y-1" aria-label="Control panel navigation">
          {visibleNav.map((item) => {
            const active =
              item.href === "/cpanel" || item.href === "/whm"
                ? pathname === item.href
                : pathname.startsWith(item.href);
            const Icon = item.icon;
            return (
              <Link
                key={`${activeMode}-${item.href}`}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                className={cn(
                  "flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                  active
                    ? "bg-[var(--surface-elevated)] text-[var(--text-primary)] border border-[var(--border-subtle)] shadow-2xs"
                    : "text-[var(--text-secondary)] hover:bg-[var(--surface-subtle)] hover:text-[var(--text-primary)] border border-transparent",
                )}
              >
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>
      </div>

      <div className="space-y-3 border-t border-[var(--border-subtle)] pt-4">
        <div className="px-2">
          <p className="truncate text-sm font-medium text-[var(--text-primary)]">{session.user.full_name}</p>
          <p className="truncate text-xs text-[var(--text-muted)]">{session.user.email}</p>
          <div className="mt-2 flex items-center gap-2">
            <Badge tone="neutral">{session.active_organization.role_name}</Badge>
            {session.user.mfa_enabled && <Badge tone="success">MFA</Badge>}
          </div>
        </div>
        <Button variant="ghost" size="sm" className="w-full justify-start" onClick={handleLogout}>
          <LogOut className="h-4 w-4" aria-hidden="true" />
          Sign out
        </Button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-[var(--surface-canvas)] flex">
      <aside className="hidden lg:block w-64 shrink-0 border-r border-[var(--border-subtle)] bg-[var(--surface-canvas)]">
        <div className="sticky top-0 h-screen overflow-y-auto">{sidebarContent}</div>
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-black/40" onClick={() => setMobileOpen(false)} />
          <aside className="relative z-10 w-72 bg-[var(--surface-canvas)] border-r border-[var(--border-subtle)] h-full overflow-y-auto">
            {sidebarContent}
          </aside>
        </div>
      )}

      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-[var(--border-subtle)] bg-[var(--surface-canvas)]/90 backdrop-blur-sm px-4 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation"
              className="lg:hidden rounded-lg border border-[var(--border-subtle)] p-1.5 text-[var(--text-secondary)]"
            >
              <Menu className="h-4 w-4" />
            </button>
            <Badge tone={activeMode === "whm" ? "info" : "success"}>
              {activeMode === "whm" ? "WHM · Server & Provider Panel" : "cPanel · Website Panel"}
            </Badge>
            <span className="hidden sm:inline text-xs font-medium text-[var(--text-muted)]">
              {session.active_organization.name}
            </span>
          </div>
          <div className="flex items-center gap-2">
            {canAccessWhm && (
              <Button
                variant="secondary"
                size="sm"
                onClick={() => switchMode(activeMode === "whm" ? "cpanel" : "whm")}
              >
                {activeMode === "whm" ? "Open Website Panel" : "Open WHM Admin"}
              </Button>
            )}
            <button
              type="button"
              onClick={toggleTheme}
              aria-label="Toggle color theme"
              className="flex h-8 w-8 items-center justify-center rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-elevated)] text-[var(--text-secondary)] hover:text-[var(--text-primary)] cursor-pointer"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
          </div>
        </header>
        <main className="flex-1 p-4 sm:p-8">
          <div className="mx-auto max-w-6xl space-y-6">{children}</div>
        </main>
      </div>
    </div>
  );
}
