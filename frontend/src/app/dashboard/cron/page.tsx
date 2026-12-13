"use client";

import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Clock, Plus, Trash2 } from "lucide-react";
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
import type { WebsiteItem } from "@/types/api";

interface CronJobItem {
  id: string;
  website_id: string;
  schedule_expr: string;
  script_path: string;
  enabled: boolean;
  created_at: string;
}

export default function CronJobsPage() {
  const { session, hasPermission } = useAuth();
  const { notify } = useToast();
  const queryClient = useQueryClient();

  const [siteId, setSiteId] = useState("");
  const [schedule, setSchedule] = useState("*/5 * * * *");
  const [scriptPath, setScriptPath] = useState("crons/cron.php");

  const websites = useQuery({
    queryKey: ["hosting-websites", session?.active_organization.id],
    queryFn: () => apiRequest<WebsiteItem[]>("/hosting/websites"),
    enabled: Boolean(session),
  });

  const jobs = useQuery({
    queryKey: ["cron-jobs", session?.active_organization.id],
    queryFn: () => apiRequest<CronJobItem[]>("/cron"),
    enabled: Boolean(session) && hasPermission("hosting:manage"),
  });

  const activeSiteId = siteId || websites.data?.[0]?.id || "";

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeSiteId) return notify("Provision a website first", "error");
    try {
      await apiRequest("/cron", {
        method: "POST",
        body: JSON.stringify({ website_id: activeSiteId, schedule_expr: schedule, script_path: scriptPath }),
      });
      await queryClient.invalidateQueries({ queryKey: ["cron-jobs"] });
      notify("Cron job scheduled", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to create cron job", "error");
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await apiRequest(`/cron/${id}`, { method: "DELETE" });
      await queryClient.invalidateQueries({ queryKey: ["cron-jobs"] });
      notify("Cron job removed", "info");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to delete", "error");
    }
  };

  if (!hasPermission("hosting:manage")) {
    return <Alert tone="warning">Your role does not permit managing cron jobs.</Alert>;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">Cron Jobs</h1>
        <p className="text-sm text-[var(--text-secondary)]">
          Schedule recurring PHP scripts (e.g. WHMCS automation `crons/cron.php`) using safe relative paths inside `public_html`.
        </p>
      </div>

      <Card>
        <CardHeader><CardTitle>Add Scheduled Task</CardTitle></CardHeader>
        <CardContent>
          <form onSubmit={handleCreate} className="grid gap-3 md:grid-cols-4 items-end">
            <Select label="Website" value={activeSiteId} onChange={(e) => setSiteId(e.target.value)}>
              {(websites.data ?? []).map((s) => (
                <option key={s.id} value={s.id}>{s.primary_domain}</option>
              ))}
            </Select>
            <Input label="Cron Schedule (5-field)" value={schedule} onChange={(e) => setSchedule(e.target.value)} required />
            <Input label="Relative Script Path" value={scriptPath} onChange={(e) => setScriptPath(e.target.value)} required />
            <Button type="submit"><Plus className="h-4 w-4" /> Add Cron Job</Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle>Configured Cron Jobs</CardTitle></CardHeader>
        <CardContent>
          {jobs.isLoading ? (
            <Skeleton className="h-32 w-full" />
          ) : !jobs.data?.length ? (
            <EmptyState icon={<Clock className="h-5 w-5" />} title="No cron jobs yet" description="Schedule a PHP cron task above." />
          ) : (
            <Table>
              <thead>
                <tr>
                  <Th>Schedule</Th>
                  <Th>Script</Th>
                  <Th>Status</Th>
                  <Th className="text-right">Action</Th>
                </tr>
              </thead>
              <tbody>
                {jobs.data.map((j) => (
                  <tr key={j.id}>
                    <Td className="font-mono text-xs">{j.schedule_expr}</Td>
                    <Td className="font-mono text-xs">{j.script_path}</Td>
                    <Td><Badge tone={j.enabled ? "success" : "neutral"}>{j.enabled ? "Active" : "Disabled"}</Badge></Td>
                    <Td className="text-right">
                      <Button variant="ghost" size="sm" onClick={() => handleDelete(j.id)}>
                        <Trash2 className="h-4 w-4 text-red-500" />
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
