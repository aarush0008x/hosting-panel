"use client";

import React from "react";
import { useQuery } from "@tanstack/react-query";
import { Globe } from "lucide-react";
import { useAuth } from "@/components/providers";
import { Alert, Badge, Card, CardContent, EmptyState, Skeleton } from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import type { DashboardOverviewResponse } from "@/types/api";

export default function HostingPage() {
  const { session } = useAuth();
  const overview = useQuery({
    queryKey: ["dashboard-overview", session?.active_organization.id],
    queryFn: () => apiRequest<DashboardOverviewResponse>("/dashboard/overview"),
    enabled: Boolean(session),
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">
            Hosting, Websites &amp; Domains
          </h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Websites, virtual hosts, DNS zones, databases, SSL certificates, and file management.
          </p>
        </div>
        <Badge tone="neutral">Phase 3–5 Provisioning</Badge>
      </div>

      {overview.isLoading ? (
        <Skeleton className="h-48 w-full" />
      ) : overview.isError ? (
        <Alert tone="danger">Failed to load hosting summary.</Alert>
      ) : (
        <Card>
          <CardContent>
            <EmptyState
              icon={<Globe className="h-5 w-5" />}
              title={`Active Websites: ${overview.data?.metrics.websites ?? 0} · Domains: ${overview.data?.metrics.domains ?? 0}`}
              description="Database tables for hosting accounts, websites, domains, DNS zones, MariaDB databases, SSL certificates, email accounts, and backups are migrated and ready for Phase 3–5 agent provisioning."
            />
          </CardContent>
        </Card>
      )}
    </div>
  );
}
