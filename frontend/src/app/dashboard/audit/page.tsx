"use client";

import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Activity } from "lucide-react";
import { useAuth } from "@/components/providers";
import {
  Alert,
  Badge,
  Button,
  Card,
  CardContent,
  EmptyState,
  Skeleton,
  Table,
  Td,
  Th,
} from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import type { AuditLogListResponse } from "@/types/api";

export default function AuditPage() {
  const { session, hasPermission } = useAuth();
  const [offset, setOffset] = useState(0);
  const [actionFilter, setActionFilter] = useState("");
  const limit = 20;

  const auditQuery = useQuery({
    queryKey: ["audit-logs", session?.active_organization.id, offset, actionFilter],
    queryFn: () => {
      const params = new URLSearchParams({ limit: String(limit), offset: String(offset) });
      if (actionFilter.trim()) params.set("action", actionFilter.trim());
      return apiRequest<AuditLogListResponse>(`/audit?${params.toString()}`);
    },
    enabled: Boolean(session) && hasPermission("audit:read"),
  });

  if (!hasPermission("audit:read")) {
    return <Alert tone="warning">Your role does not permit viewing audit logs.</Alert>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">Audit Logs</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Security, authentication, and administrative events recorded by the backend.
          </p>
        </div>
        <input
          type="search"
          value={actionFilter}
          onChange={(e) => {
            setOffset(0);
            setActionFilter(e.target.value);
          }}
          placeholder="Filter exact action (e.g. auth.login)"
          className="h-9 w-full sm:w-64 rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-elevated)] px-3 text-sm text-[var(--text-primary)]"
        />
      </div>

      <Card>
        <CardContent>
          {auditQuery.isLoading ? (
            <Skeleton className="h-56 w-full" />
          ) : auditQuery.isError ? (
            <Alert tone="danger">
              {auditQuery.error instanceof Error ? auditQuery.error.message : "Failed to load audit logs"}
            </Alert>
          ) : !auditQuery.data?.items.length ? (
            <EmptyState
              icon={<Activity className="h-5 w-5" />}
              title="No matching audit logs"
              description="Try clearing the action filter or performing an action in your organization."
            />
          ) : (
            <div className="space-y-4">
              <Table>
                <thead>
                  <tr>
                    <Th>Action</Th>
                    <Th>Resource</Th>
                    <Th>Status</Th>
                    <Th>IP Address</Th>
                    <Th>Timestamp</Th>
                  </tr>
                </thead>
                <tbody>
                  {auditQuery.data.items.map((item) => (
                    <tr key={item.id}>
                      <Td className="font-mono text-xs">{item.action}</Td>
                      <Td className="text-xs text-[var(--text-secondary)]">{item.resource_type}</Td>
                      <Td>
                        <Badge tone={item.status === "success" ? "success" : "danger"}>{item.status}</Badge>
                      </Td>
                      <Td className="font-mono text-xs text-[var(--text-muted)]">{item.ip_address ?? "—"}</Td>
                      <Td className="text-xs text-[var(--text-muted)]">
                        {new Date(item.created_at).toLocaleString()}
                      </Td>
                    </tr>
                  ))}
                </tbody>
              </Table>
              <div className="flex items-center justify-between text-xs text-[var(--text-secondary)]">
                <span>
                  Showing {offset + 1}–{Math.min(offset + limit, auditQuery.data.total)} of {auditQuery.data.total}
                </span>
                <div className="flex gap-2">
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={offset === 0}
                    onClick={() => setOffset(Math.max(0, offset - limit))}
                  >
                    Previous
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={offset + limit >= auditQuery.data.total}
                    onClick={() => setOffset(offset + limit)}
                  >
                    Next
                  </Button>
                </div>
              </div>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
