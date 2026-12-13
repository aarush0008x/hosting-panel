"use client";

import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { Plus, Store } from "lucide-react";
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
import type { ResellerItem } from "@/types/api";

const schema = z.object({
  full_name: z.string().min(2),
  organization_name: z.string().min(2),
  email: z.string().email(),
  password: z.string().min(10),
  max_customers: z.coerce.number().int().min(1),
  max_disk_gb: z.coerce.number().int().min(10),
});

export default function ResellersPage() {
  const { session, hasPermission } = useAuth();
  const { notify } = useToast();
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);

  const query = useQuery({
    queryKey: ["resellers", session?.active_organization.id],
    queryFn: () => apiRequest<ResellerItem[]>("/resellers"),
    enabled: Boolean(session) && hasPermission("resellers:manage"),
  });

  const form = useForm<z.infer<typeof schema>>({
    resolver: zodResolver(schema),
    defaultValues: { max_customers: 25, max_disk_gb: 250 },
  });

  const onCreate = async (values: z.infer<typeof schema>) => {
    try {
      await apiRequest("/resellers", { method: "POST", body: JSON.stringify(values) });
      await queryClient.invalidateQueries({ queryKey: ["resellers"] });
      form.reset({ max_customers: 25, max_disk_gb: 250 });
      setOpen(false);
      notify("Reseller account created", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to create reseller", "error");
    }
  };

  if (!hasPermission("resellers:manage")) {
    return <Alert tone="warning">Administrator or Platform Owner permissions are required.</Alert>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">Reseller Management</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Delegate isolated customer capacity and resource limits to reseller partners.
          </p>
        </div>
        <Button onClick={() => setOpen(true)}>
          <Plus className="h-4 w-4" />
          Add Reseller
        </Button>
      </div>

      <Card>
        <CardContent>
          {query.isLoading ? (
            <Skeleton className="h-48 w-full" />
          ) : !query.data?.length ? (
            <EmptyState
              icon={<Store className="h-5 w-5" />}
              title="No resellers configured"
              description="Create a reseller account to allocate customer quotas."
            />
          ) : (
            <Table>
              <thead>
                <tr>
                  <Th>Reseller Org ID</Th>
                  <Th>Customers</Th>
                  <Th>Disk Quota</Th>
                  <Th>Bandwidth Quota</Th>
                  <Th>Status</Th>
                </tr>
              </thead>
              <tbody>
                {query.data.map((r) => (
                  <tr key={r.id}>
                    <Td className="font-mono text-xs">{r.organization_id.slice(0, 12)}…</Td>
                    <Td className="text-sm">{r.allocated_customers} / {r.max_customers}</Td>
                    <Td className="text-sm">{r.max_disk_gb} GB</Td>
                    <Td className="text-sm">{r.max_bandwidth_gb} GB</Td>
                    <Td>
                      <Badge tone={r.status === "active" ? "success" : "danger"}>{r.status}</Badge>
                    </Td>
                  </tr>
                ))}
              </tbody>
            </Table>
          )}
        </CardContent>
      </Card>

      <Dialog open={open} onClose={() => setOpen(false)} title="Create Reseller Account">
        <form onSubmit={form.handleSubmit(onCreate)} className="space-y-4">
          <Input label="Owner full name" {...form.register("full_name")} />
          <Input label="Reseller brand/org name" {...form.register("organization_name")} />
          <Input label="Email" type="email" {...form.register("email")} />
          <Input label="Initial password" type="password" {...form.register("password")} />
          <div className="grid grid-cols-2 gap-3">
            <Input label="Max customers" type="number" {...form.register("max_customers")} />
            <Input label="Max disk (GB)" type="number" {...form.register("max_disk_gb")} />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit" loading={form.formState.isSubmitting}>Create Reseller</Button>
          </div>
        </form>
      </Dialog>
    </div>
  );
}
