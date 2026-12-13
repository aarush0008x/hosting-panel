"use client";

import React from "react";
import { useQuery } from "@tanstack/react-query";
import { Server } from "lucide-react";
import { useAuth } from "@/components/providers";
import { Alert, Badge, Card, CardContent, EmptyState, Skeleton } from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import type { DashboardOverviewResponse } from "@/types/api";

export default function ServersPage() {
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
          <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">Server Fleet</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Multi-distribution Linux nodes managed via authenticated server agents.
          </p>
        </div>
        <Badge tone="neutral">Phase 2 Enrollment Module</Badge>
      </div>

      {overview.isLoading ? (
        <Skeleton className="h-48 w-full" />
      ) : overview.isError ? (
        <Alert tone="danger">Failed to query server inventory count.</Alert>
      ) : (
        <Card>
          <CardContent>
            <EmptyState
              icon={<Server className="h-5 w-5" />}
              title={`Enrolled Servers: ${overview.data?.metrics.servers ?? 0}`}
              description="No servers are enrolled yet. Phase 2 adds short-lived enrollment tokens, mutual TLS/signed agent auth, and multi-distro capability probes for Ubuntu 24.04, Debian 12/13, AlmaLinux 9/10, and Rocky Linux 9/10."
            />
          </CardContent>
        </Card>
      )}
    </div>
  );
}
