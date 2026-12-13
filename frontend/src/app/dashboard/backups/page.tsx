"use client";

import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Archive, Download, Plus, RotateCcw } from "lucide-react";
import { useAuth, useToast } from "@/components/providers";
import {
  Alert,
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  EmptyState,
  Input,
  Select,
  Skeleton,
  Table,
  Td,
  Th,
} from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import type { BackupItem, BackupScheduleItem, HostingAccount } from "@/types/api";

export default function BackupsPage() {
  const { session, hasPermission } = useAuth();
  const { notify } = useToast();
  const queryClient = useQueryClient();

  const [accountId, setAccountId] = useState("");
  const [frequency, setFrequency] = useState("daily");
  const [retention, setRetention] = useState("7");

  const accounts = useQuery({
    queryKey: ["hosting-accounts", session?.active_organization.id],
    queryFn: () => apiRequest<HostingAccount[]>("/hosting/accounts"),
    enabled: Boolean(session),
  });

  const backups = useQuery({
    queryKey: ["backups", session?.active_organization.id],
    queryFn: () => apiRequest<BackupItem[]>("/backups"),
    enabled: Boolean(session) && hasPermission("backups:manage"),
  });

  const schedules = useQuery({
    queryKey: ["backup-schedules", session?.active_organization.id],
    queryFn: () => apiRequest<BackupScheduleItem[]>("/backups/schedules"),
    enabled: Boolean(session) && hasPermission("backups:manage"),
  });

  const activeAccId = accountId || accounts.data?.[0]?.id || "";

  const handleCreateBackup = async () => {
    if (!activeAccId) return notify("Create a hosting account first", "error");
    try {
      await apiRequest("/backups", { method: "POST", body: JSON.stringify({ hosting_account_id: activeAccId, backup_type: "full" }) });
      await queryClient.invalidateQueries({ queryKey: ["backups"] });
      notify("Backup archive created with SHA-256 verification", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to create backup", "error");
    }
  };

  const handleRestore = async (id: string) => {
    try {
      await apiRequest(`/backups/${id}/restore`, { method: "POST" });
      notify("Backup verified and restored into sandboxed directory", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Restore failed", "error");
    }
  };

  const handleCreateSchedule = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeAccId) return notify("Create a hosting account first", "error");
    try {
      await apiRequest("/backups/schedules", {
        method: "POST",
        body: JSON.stringify({ hosting_account_id: activeAccId, frequency, retention_count: Number(retention) }),
      });
      await queryClient.invalidateQueries({ queryKey: ["backup-schedules"] });
      notify("Backup schedule saved", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to create schedule", "error");
    }
  };

  if (!hasPermission("backups:manage")) {
    return <Alert tone="warning">Your role does not permit backup management.</Alert>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">Backup Management</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Create SHA-256 verified `.tar.gz` archives, configure retention schedules, and run safe restores.
          </p>
        </div>
        {accounts.data && accounts.data.length > 0 && (
          <div className="flex items-center gap-2">
            <Select value={activeAccId} onChange={(e) => setAccountId(e.target.value)} aria-label="Hosting Account">
              {accounts.data.map((a) => <option key={a.id} value={a.id}>{a.system_username}</option>)}
            </Select>
            <Button onClick={handleCreateBackup}><Plus className="h-4 w-4" /> Create Backup</Button>
          </div>
        )}
      </div>

      <Card>
        <CardHeader><CardTitle>Retention Schedules ({schedules.data?.length ?? 0})</CardTitle></CardHeader>
        <CardContent>
          <form onSubmit={handleCreateSchedule} className="grid gap-3 sm:grid-cols-3 items-end max-w-2xl">
            <Select label="Frequency" value={frequency} onChange={(e) => setFrequency(e.target.value)}>
              <option value="daily">Daily</option>
              <option value="weekly">Weekly</option>
              <option value="monthly">Monthly</option>
            </Select>
            <Input label="Retain copies" type="number" value={retention} onChange={(e) => setRetention(e.target.value)} required />
            <Button type="submit" variant="secondary">Save Schedule</Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle>Backup History</CardTitle></CardHeader>
        <CardContent>
          {backups.isLoading ? (
            <Skeleton className="h-40 w-full" />
          ) : !backups.data?.length ? (
            <EmptyState icon={<Archive className="h-5 w-5" />} title="No backups recorded" description="Create an on-demand backup above." />
          ) : (
            <Table>
              <thead>
                <tr>
                  <Th>Type</Th>
                  <Th>Size</Th>
                  <Th>SHA-256</Th>
                  <Th>Status</Th>
                  <Th>Created</Th>
                  <Th className="text-right">Actions</Th>
                </tr>
              </thead>
              <tbody>
                {backups.data.map((b) => (
                  <tr key={b.id}>
                    <Td className="text-xs font-medium">{b.backup_type}</Td>
                    <Td className="text-xs">{b.size_bytes} B</Td>
                    <Td className="font-mono text-xs text-[var(--text-muted)]">{b.checksum_sha256?.slice(0, 12) ?? "—"}…</Td>
                    <Td><Badge tone="success">{b.status}</Badge></Td>
                    <Td className="text-xs text-[var(--text-muted)]">{new Date(b.created_at).toLocaleString()}</Td>
                    <Td className="text-right space-x-2">
                      <a href={`/api/v1/backups/${b.id}/download`} className="inline-flex items-center rounded-lg border border-[var(--border-subtle)] px-2.5 py-1 text-xs">
                        <Download className="h-3.5 w-3.5 mr-1" /> Download
                      </a>
                      <Button variant="secondary" size="sm" onClick={() => handleRestore(b.id)}>
                        <RotateCcw className="h-3.5 w-3.5" /> Restore
                      </Button>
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
