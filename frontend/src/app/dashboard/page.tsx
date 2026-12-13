"use client";

import React, { Suspense, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { Activity, Globe, Server, ShieldCheck, Users } from "lucide-react";
import { useAuth, useToast } from "@/components/providers";
import {
  Alert,
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
  Skeleton,
  StatusIndicator,
  Table,
  Td,
  Th,
} from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import type { DashboardOverviewResponse } from "@/types/api";

function DashboardOverviewInner() {
  const { session, refreshAuth } = useAuth();
  const { notify } = useToast();
  const searchParams = useSearchParams();
  const verifyTokenParam = searchParams.get("verifyToken");
  const [verifyInput, setVerifyInput] = useState(verifyTokenParam ?? "");
  const [verifying, setVerifying] = useState(false);

  const overviewQuery = useQuery({
    queryKey: ["dashboard-overview", session?.active_organization?.id],
    queryFn: () => apiRequest<DashboardOverviewResponse>("/dashboard/overview"),
    enabled: Boolean(session),
  });

  const handleVerifyEmail = async () => {
    if (!verifyInput.trim()) return;
    setVerifying(true);
    try {
      await apiRequest("/auth/verify-email", {
        method: "POST",
        skipCsrf: true,
        body: JSON.stringify({ token: verifyInput.trim() }),
      });
      await refreshAuth();
      notify("Email address verified", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Verification failed", "error");
    } finally {
      setVerifying(false);
    }
  };

  if (overviewQuery.isLoading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-10 w-64" />
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Skeleton className="h-28" />
          <Skeleton className="h-28" />
          <Skeleton className="h-28" />
          <Skeleton className="h-28" />
        </div>
        <Skeleton className="h-64" />
      </div>
    );
  }

  if (overviewQuery.isError || !overviewQuery.data) {
    return (
      <Alert tone="danger" title="Failed to load dashboard overview">
        {overviewQuery.error instanceof Error ? overviewQuery.error.message : "Backend API unavailable."}
      </Alert>
    );
  }

  const data = overviewQuery.data;
  const statCards = [
    { label: "Organization Members", value: data.metrics.organization_members ?? 0, icon: Users },
    { label: "Enrolled Servers", value: data.metrics.servers ?? 0, icon: Server },
    { label: "Websites", value: data.metrics.websites ?? 0, icon: Globe },
    { label: "Active Subscriptions", value: data.metrics.active_subscriptions ?? 0, icon: ShieldCheck },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">
            {data.organization_name}
          </h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Authenticated as {session?.user.full_name} · Role:{" "}
            <span className="font-medium text-[var(--text-primary)]">{session?.active_organization.role_name}</span>
          </p>
        </div>
        <div className="flex items-center gap-3">
          <StatusIndicator
            status={data.system_health.api === "healthy" ? "healthy" : "degraded"}
            label="API Healthy"
          />
          <StatusIndicator
            status={data.system_health.database === "healthy" ? "healthy" : "degraded"}
            label="Database Connected"
          />
        </div>
      </div>

      {session && !session.user.email_verified && (
        <Alert tone="warning" title="Email verification pending">
          <div className="mt-2 flex flex-col gap-2 sm:flex-row sm:items-center">
            <input
              type="text"
              value={verifyInput}
              onChange={(e) => setVerifyInput(e.target.value)}
              placeholder="Paste verification token"
              className="h-9 flex-1 rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-elevated)] px-3 text-xs font-mono text-[var(--text-primary)]"
            />
            <Button size="sm" loading={verifying} onClick={handleVerifyEmail}>
              Verify Email
            </Button>
          </div>
        </Alert>
      )}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {statCards.map((stat) => {
          const Icon = stat.icon;
          return (
            <Card key={stat.label}>
              <CardContent className="flex items-center justify-between">
                <div>
                  <p className="text-xs font-medium text-[var(--text-muted)]">{stat.label}</p>
                  <p className="mt-1.5 text-2xl font-semibold tracking-tight text-[var(--text-primary)]">
                    {stat.value}
                  </p>
                </div>
                <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-[var(--border-subtle)] bg-[var(--surface-subtle)] text-[var(--text-secondary)]">
                  <Icon className="h-4 w-4" aria-hidden="true" />
                </div>
              </CardContent>
            </Card>
          );
        })}
      </div>

      <Card>
        <CardHeader className="flex items-center justify-between">
          <div>
            <CardTitle>Recent Organization Activity</CardTitle>
            <CardDescription>Immutable audit events scoped to your active tenant boundary.</CardDescription>
          </div>
          <Link href="/dashboard/audit">
            <Button variant="secondary" size="sm">
              View All Logs
            </Button>
          </Link>
        </CardHeader>
        <CardContent>
          {data.recent_audit_events.length === 0 ? (
            <EmptyState
              icon={<Activity className="h-5 w-5" />}
              title="No recorded activity yet"
              description="Authentication, member updates, and administrative actions will appear here."
            />
          ) : (
            <Table>
              <thead>
                <tr>
                  <Th>Action</Th>
                  <Th>Resource</Th>
                  <Th>Status</Th>
                  <Th>Timestamp</Th>
                </tr>
              </thead>
              <tbody>
                {data.recent_audit_events.map((event) => (
                  <tr key={event.id}>
                    <Td className="font-mono text-xs">{event.action}</Td>
                    <Td className="text-xs text-[var(--text-secondary)]">{event.resource_type}</Td>
                    <Td>
                      <Badge tone={event.status === "success" ? "success" : "danger"}>{event.status}</Badge>
                    </Td>
                    <Td className="text-xs text-[var(--text-muted)]">
                      {new Date(event.created_at).toLocaleString()}
                    </Td>
                  </tr>
                ))}
              </tbody>
            </Table>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

export default function DashboardOverviewPage() {
  return (
    <Suspense fallback={<Skeleton className="h-64 w-full" />}>
      <DashboardOverviewInner />
    </Suspense>
  );
}
