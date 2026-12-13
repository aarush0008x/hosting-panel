"use client";

import React, { useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, RefreshCw, ShieldAlert, Wrench } from "lucide-react";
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
  Select,
  Skeleton,
  Table,
  Td,
  Th,
} from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import type { ServerDetailResponse, ServerRegistrationResponse } from "@/types/api";

function UsageBar({ label, percent, detail }: { label: string; percent: number; detail: string }) {
  const clamped = Math.min(100, Math.max(0, percent));
  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between text-xs">
        <span className="font-medium text-[var(--text-primary)]">{label}</span>
        <span className="text-[var(--text-secondary)]">{detail}</span>
      </div>
      <div className="h-2 w-full rounded-full bg-[var(--surface-subtle)] overflow-hidden">
        <div className="h-full rounded-full bg-[var(--accent-blue)]" style={{ width: `${clamped}%` }} />
      </div>
    </div>
  );
}

export default function ServerDetailPage() {
  const params = useParams<{ id: string }>();
  const serverId = params.id;
  const { hasPermission } = useAuth();
  const { notify } = useToast();
  const queryClient = useQueryClient();
  const [jobType, setJobType] = useState("check_services");
  const [rotatedToken, setRotatedToken] = useState<string | null>(null);

  const canManage = hasPermission("servers:manage");

  const detailQuery = useQuery({
    queryKey: ["server-detail", serverId],
    queryFn: () => apiRequest<ServerDetailResponse>(`/servers/${serverId}`),
    enabled: Boolean(serverId),
  });

  const handleToggleMaintenance = async () => {
    if (!detailQuery.data) return;
    try {
      await apiRequest(`/servers/${serverId}`, {
        method: "PATCH",
        body: JSON.stringify({ maintenance_mode: !detailQuery.data.server.maintenance_mode }),
      });
      await queryClient.invalidateQueries({ queryKey: ["server-detail", serverId] });
      notify("Maintenance mode updated", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to update server", "error");
    }
  };

  const handleRotateToken = async () => {
    try {
      const res = await apiRequest<ServerRegistrationResponse>(`/servers/${serverId}/rotate-token`, { method: "POST" });
      setRotatedToken(res.enrollment_token);
      await queryClient.invalidateQueries({ queryKey: ["server-detail", serverId] });
      notify("New enrollment token issued", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to rotate token", "error");
    }
  };

  const handleRevokeAgent = async () => {
    try {
      await apiRequest(`/servers/${serverId}/revoke-agent`, { method: "POST" });
      await queryClient.invalidateQueries({ queryKey: ["server-detail", serverId] });
      notify("Agent credential revoked", "info");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to revoke agent", "error");
    }
  };

  const handleDispatchJob = async () => {
    try {
      await apiRequest(`/servers/${serverId}/jobs`, {
        method: "POST",
        body: JSON.stringify({ job_type: jobType, payload: {} }),
      });
      await queryClient.invalidateQueries({ queryKey: ["server-detail", serverId] });
      notify(`Queued allowlisted job: ${jobType}`, "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to queue job", "error");
    }
  };

  if (detailQuery.isLoading) {
    return <Skeleton className="h-72 w-full" />;
  }
  if (detailQuery.isError || !detailQuery.data) {
    return <Alert tone="danger">Failed to load server details.</Alert>;
  }

  const { server, agent_version, last_heartbeat_at, capabilities, latest_metric, recent_jobs } = detailQuery.data;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1">
          <Link href="/dashboard/servers" className="inline-flex items-center gap-1.5 text-xs text-[var(--text-secondary)] hover:text-[var(--text-primary)]">
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to servers
          </Link>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">{server.hostname}</h1>
            <Badge tone={server.status === "online" ? "success" : server.status === "revoked" ? "danger" : "warning"}>
              {server.status}
            </Badge>
          </div>
          <p className="text-xs text-[var(--text-secondary)] font-mono">
            {server.ip_address} · {server.region} · {server.os_name ?? "OS pending"} {server.os_version ?? ""} · kernel{" "}
            {server.kernel_version ?? "—"}
          </p>
        </div>

        {canManage && (
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" size="sm" onClick={handleToggleMaintenance}>
              <Wrench className="h-3.5 w-3.5" />
              {server.maintenance_mode ? "Exit Maintenance" : "Maintenance Mode"}
            </Button>
            <Button variant="secondary" size="sm" onClick={handleRotateToken}>
              <RefreshCw className="h-3.5 w-3.5" />
              Rotate Enrollment Token
            </Button>
            <Button variant="danger" size="sm" onClick={handleRevokeAgent}>
              <ShieldAlert className="h-3.5 w-3.5" />
              Revoke Agent
            </Button>
          </div>
        )}
      </div>

      {rotatedToken && (
        <Alert tone="info" title="New enrollment token">
          <code className="font-mono text-xs break-all">{rotatedToken}</code>
        </Alert>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Resource Telemetry</CardTitle>
            <CardDescription>
              Agent v{agent_version ?? "—"} · Last heartbeat:{" "}
              {last_heartbeat_at ? new Date(last_heartbeat_at).toLocaleString() : "Never"}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {!latest_metric ? (
              <p className="text-sm text-[var(--text-secondary)]">
                No real telemetry received yet. Enroll and start `server-agent` on the host to stream live metrics.
              </p>
            ) : (
              <>
                <UsageBar
                  label="CPU Utilization"
                  percent={latest_metric.cpu_percent}
                  detail={`${latest_metric.cpu_percent}% (load ${latest_metric.load_average_1m})`}
                />
                <UsageBar
                  label="Memory (RAM)"
                  percent={(latest_metric.ram_used_mb / latest_metric.ram_total_mb) * 100}
                  detail={`${latest_metric.ram_used_mb} / ${latest_metric.ram_total_mb} MB`}
                />
                <UsageBar
                  label="Disk Usage"
                  percent={(latest_metric.disk_used_gb / latest_metric.disk_total_gb) * 100}
                  detail={`${latest_metric.disk_used_gb} / ${latest_metric.disk_total_gb} GB`}
                />
                <div className="flex justify-between border-t border-[var(--border-subtle)] pt-3 text-xs text-[var(--text-secondary)]">
                  <span>Network RX: {latest_metric.network_rx_bytes.toLocaleString()} B</span>
                  <span>Network TX: {latest_metric.network_tx_bytes.toLocaleString()} B</span>
                </div>
              </>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Capabilities &amp; Service Health</CardTitle>
            <CardDescription>Detected packages, distribution adapters, and systemd services.</CardDescription>
          </CardHeader>
          <CardContent>
            {capabilities.length === 0 ? (
              <p className="text-sm text-[var(--text-secondary)]">No capability probes recorded yet.</p>
            ) : (
              <div className="space-y-2">
                {capabilities.map((cap) => (
                  <div
                    key={cap.id}
                    className="flex items-center justify-between rounded-lg border border-[var(--border-subtle)] px-3 py-2 text-xs"
                  >
                    <span className="font-mono text-[var(--text-primary)]">{cap.capability_key}</span>
                    <div className="flex items-center gap-2">
                      {cap.version && <span className="text-[var(--text-muted)]">{cap.version}</span>}
                      <Badge tone={cap.supported ? "success" : "neutral"}>
                        {cap.supported ? "Available" : "Unavailable"}
                      </Badge>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle>Allowlisted Agent Jobs</CardTitle>
            <CardDescription>Only explicitly allowlisted server operations can be dispatched.</CardDescription>
          </div>
          {canManage && (
            <div className="flex items-center gap-2">
              <Select value={jobType} onChange={(e) => setJobType(e.target.value)} aria-label="Select allowlisted job">
                <option value="collect_metrics">collect_metrics</option>
                <option value="check_services">check_services</option>
                <option value="validate_nginx">validate_nginx</option>
                <option value="reload_nginx">reload_nginx</option>
                <option value="check_ssl">check_ssl</option>
              </Select>
              <Button size="sm" onClick={handleDispatchJob}>
                Dispatch Job
              </Button>
            </div>
          )}
        </CardHeader>
        <CardContent>
          {recent_jobs.length === 0 ? (
            <p className="text-sm text-[var(--text-secondary)]">No jobs dispatched to this server yet.</p>
          ) : (
            <Table>
              <thead>
                <tr>
                  <Th>Operation</Th>
                  <Th>Status</Th>
                  <Th>Created</Th>
                </tr>
              </thead>
              <tbody>
                {recent_jobs.map((job) => (
                  <tr key={job.id}>
                    <Td className="font-mono text-xs">{job.job_type}</Td>
                    <Td>
                      <Badge
                        tone={
                          job.status === "completed" ? "success" : job.status === "failed" ? "danger" : "neutral"
                        }
                      >
                        {job.status}
                      </Badge>
                    </Td>
                    <Td className="text-xs text-[var(--text-muted)]">{new Date(job.created_at).toLocaleString()}</Td>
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
