"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { ArrowUpRight, Plus, Server as ServerIcon } from "lucide-react";
import { useAuth, useToast } from "@/components/providers";
import {
  Alert,
  Badge,
  Button,
  Card,
  CardContent,
  Dialog,
  EmptyState,
  Input,
  Skeleton,
  Table,
  Td,
  Th,
} from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import type { ServerItem, ServerRegistrationResponse } from "@/types/api";

const serverSchema = z.object({
  hostname: z.string().min(3, "Hostname is required").regex(/^[a-zA-Z0-9.-]+$/, "Invalid hostname"),
  ip_address: z.string().min(3, "IP address is required"),
  region: z.string().min(2, "Region is required"),
});

export default function ServersPage() {
  const { session, hasPermission } = useAuth();
  const { notify } = useToast();
  const queryClient = useQueryClient();
  const [openAdd, setOpenAdd] = useState(false);
  const [createdToken, setCreatedToken] = useState<ServerRegistrationResponse | null>(null);

  const canManage = hasPermission("servers:manage");

  const serversQuery = useQuery({
    queryKey: ["servers", session?.active_organization.id],
    queryFn: () => apiRequest<ServerItem[]>("/servers"),
    enabled: Boolean(session) && hasPermission("servers:read"),
  });

  const form = useForm<z.infer<typeof serverSchema>>({
    resolver: zodResolver(serverSchema),
    defaultValues: { region: "us-east" },
  });

  const onCreate = async (values: z.infer<typeof serverSchema>) => {
    try {
      const res = await apiRequest<ServerRegistrationResponse>("/servers", {
        method: "POST",
        body: JSON.stringify(values),
      });
      setCreatedToken(res);
      form.reset({ region: "us-east" });
      setOpenAdd(false);
      await queryClient.invalidateQueries({ queryKey: ["servers"] });
      notify("Server registered; copy the one-time enrollment token below", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to register server", "error");
    }
  };

  if (!hasPermission("servers:read")) {
    return <Alert tone="warning">Your role does not permit viewing server inventory.</Alert>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">Server Fleet</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Multi-distribution Linux nodes managed via short-lived token enrollment and replay-protected heartbeats.
          </p>
        </div>
        {canManage && (
          <Button onClick={() => setOpenAdd(true)}>
            <Plus className="h-4 w-4" aria-hidden="true" />
            Register Server
          </Button>
        )}
      </div>

      {createdToken && (
        <Alert tone="info" title={`One-time enrollment token for ${createdToken.server.hostname}`}>
          <p className="mb-2 text-xs">
            Expires at {new Date(createdToken.enrollment_expires_at).toLocaleString()}. Store it now; it will not be
            displayed again.
          </p>
          <pre className="overflow-x-auto rounded-lg bg-[var(--surface-subtle)] p-3 font-mono text-xs text-[var(--text-primary)]">
            {`python server-agent/main.py --control-plane-url http://127.0.0.1:8000 --enroll-token ${createdToken.enrollment_token}`}
          </pre>
        </Alert>
      )}

      <Card>
        <CardContent>
          {serversQuery.isLoading ? (
            <Skeleton className="h-48 w-full" />
          ) : serversQuery.isError ? (
            <Alert tone="danger">
              {serversQuery.error instanceof Error ? serversQuery.error.message : "Failed to load servers"}
            </Alert>
          ) : !serversQuery.data?.length ? (
            <EmptyState
              icon={<ServerIcon className="h-5 w-5" />}
              title="No servers registered yet"
              description="Register a Linux host (Ubuntu 24.04, Debian 12/13, AlmaLinux 9/10, or Rocky Linux 9/10) to generate an agent enrollment token."
            />
          ) : (
            <Table>
              <thead>
                <tr>
                  <Th>Hostname</Th>
                  <Th>IP Address</Th>
                  <Th>OS / Arch</Th>
                  <Th>Region</Th>
                  <Th>Status</Th>
                  <Th className="text-right">Details</Th>
                </tr>
              </thead>
              <tbody>
                {serversQuery.data.map((srv) => (
                  <tr key={srv.id}>
                    <Td className="font-medium">{srv.hostname}</Td>
                    <Td className="font-mono text-xs">{srv.ip_address}</Td>
                    <Td className="text-xs text-[var(--text-secondary)]">
                      {srv.os_name ? `${srv.os_name} ${srv.os_version ?? ""} (${srv.architecture ?? ""})` : "Pending agent"}
                    </Td>
                    <Td className="text-xs text-[var(--text-secondary)]">{srv.region}</Td>
                    <Td>
                      <Badge
                        tone={
                          srv.status === "online"
                            ? "success"
                            : srv.status === "revoked"
                              ? "danger"
                              : srv.status === "maintenance"
                                ? "warning"
                                : "neutral"
                        }
                      >
                        {srv.status}
                      </Badge>
                    </Td>
                    <Td className="text-right">
                      <Link href={`/dashboard/servers/${srv.id}`}>
                        <Button variant="secondary" size="sm">
                          Inspect
                          <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                        </Button>
                      </Link>
                    </Td>
                  </tr>
                ))}
              </tbody>
            </Table>
          )}
        </CardContent>
      </Card>

      <Dialog
        open={openAdd}
        onClose={() => setOpenAdd(false)}
        title="Register Linux Server"
        description="Generates a short-lived single-use enrollment token for server-agent."
      >
        <form onSubmit={form.handleSubmit(onCreate)} className="space-y-4">
          <Input
            label="Hostname"
            placeholder="web01.example.com"
            error={form.formState.errors.hostname?.message}
            {...form.register("hostname")}
          />
          <Input
            label="IP Address"
            placeholder="203.0.113.10"
            error={form.formState.errors.ip_address?.message}
            {...form.register("ip_address")}
          />
          <Input
            label="Region"
            placeholder="us-east"
            error={form.formState.errors.region?.message}
            {...form.register("region")}
          />
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setOpenAdd(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={form.formState.isSubmitting}>
              Register &amp; Issue Token
            </Button>
          </div>
        </form>
      </Dialog>
    </div>
  );
}
