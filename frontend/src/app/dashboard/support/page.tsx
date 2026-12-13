"use client";

import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { LifeBuoy, Plus } from "lucide-react";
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
import type { SupportTicketItem } from "@/types/api";

export default function SupportPage() {
  const { session, hasPermission } = useAuth();
  const { notify } = useToast();
  const queryClient = useQueryClient();

  const [subject, setSubject] = useState("");
  const [description, setDescription] = useState("");
  const [priority, setPriority] = useState("normal");

  const tickets = useQuery({
    queryKey: ["support-tickets", session?.active_organization.id],
    queryFn: () => apiRequest<SupportTicketItem[]>("/support/tickets"),
    enabled: Boolean(session) && hasPermission("support:manage"),
  });

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/support/tickets", {
        method: "POST",
        body: JSON.stringify({ subject, description, priority }),
      });
      setSubject("");
      setDescription("");
      await queryClient.invalidateQueries({ queryKey: ["support-tickets"] });
      notify("Support ticket submitted", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to submit ticket", "error");
    }
  };

  const handleUpdateStatus = async (id: string, status: string) => {
    try {
      await apiRequest(`/support/tickets/${id}/status`, {
        method: "PATCH",
        body: JSON.stringify({ status }),
      });
      await queryClient.invalidateQueries({ queryKey: ["support-tickets"] });
      notify("Ticket status updated", "info");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Update failed", "error");
    }
  };

  if (!hasPermission("support:manage")) {
    return <Alert tone="warning">Your role does not permit support ticket access.</Alert>;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">Support Desk</h1>
        <p className="text-sm text-[var(--text-secondary)]">
          Submit and track organization support requests with staff/administrator resolution workflows.
        </p>
      </div>

      <Card>
        <CardHeader><CardTitle>Open Support Ticket</CardTitle></CardHeader>
        <CardContent>
          <form onSubmit={handleCreate} className="space-y-3 max-w-xl">
            <Input label="Subject" value={subject} onChange={(e) => setSubject(e.target.value)} required />
            <div className="space-y-1.5">
              <label className="block text-sm font-medium text-[var(--text-primary)]">Description</label>
              <textarea
                rows={3}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                required
                className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-elevated)] p-3 text-sm"
              />
            </div>
            <Select label="Priority" value={priority} onChange={(e) => setPriority(e.target.value)}>
              <option value="low">Low</option>
              <option value="normal">Normal</option>
              <option value="high">High</option>
              <option value="urgent">Urgent</option>
            </Select>
            <Button type="submit" size="sm"><Plus className="h-3.5 w-3.5" /> Submit Ticket</Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle>Tickets</CardTitle></CardHeader>
        <CardContent>
          {tickets.isLoading ? (
            <Skeleton className="h-40 w-full" />
          ) : !tickets.data?.length ? (
            <EmptyState icon={<LifeBuoy className="h-5 w-5" />} title="No support tickets" description="Open a ticket above if you need assistance." />
          ) : (
            <Table>
              <thead>
                <tr>
                  <Th>Subject</Th>
                  <Th>Priority</Th>
                  <Th>Status</Th>
                  <Th>Created</Th>
                  <Th className="text-right">Action</Th>
                </tr>
              </thead>
              <tbody>
                {tickets.data.map((t) => (
                  <tr key={t.id}>
                    <Td className="font-medium">{t.subject}</Td>
                    <Td><Badge tone={t.priority === "urgent" || t.priority === "high" ? "warning" : "neutral"}>{t.priority}</Badge></Td>
                    <Td><Badge tone={t.status === "resolved" || t.status === "closed" ? "success" : "info"}>{t.status}</Badge></Td>
                    <Td className="text-xs text-[var(--text-muted)]">{new Date(t.created_at).toLocaleDateString()}</Td>
                    <Td className="text-right">
                      {t.status !== "closed" && (
                        <Button variant="secondary" size="sm" onClick={() => handleUpdateStatus(t.id, "resolved")}>
                          Mark Resolved
                        </Button>
                      )}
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
