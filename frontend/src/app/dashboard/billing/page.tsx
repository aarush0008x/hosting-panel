"use client";

import React from "react";
import { useQuery } from "@tanstack/react-query";
import { CreditCard } from "lucide-react";
import { useAuth } from "@/components/providers";
import { Badge, Card, CardContent, EmptyState, Skeleton } from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import type { DashboardOverviewResponse } from "@/types/api";

export default function BillingPage() {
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
          <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">Billing &amp; Plans</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Subscriptions, invoices, tax configuration, and verified payment provider webhooks.
          </p>
        </div>
        <Badge tone="neutral">Phase 7 Integration</Badge>
      </div>
      {overview.isLoading ? (
        <Skeleton className="h-48 w-full" />
      ) : (
        <Card>
          <CardContent>
            <EmptyState
              icon={<CreditCard className="h-5 w-5" />}
              title={`Active Subscriptions: ${overview.data?.metrics.active_subscriptions ?? 0}`}
              description="No payment provider is configured yet. Phase 7 connects real subscription engines, invoice PDFs, and signature-verified webhooks."
            />
          </CardContent>
        </Card>
      )}
    </div>
  );
}
