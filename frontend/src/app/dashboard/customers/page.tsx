"use client";

import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { Plus, UserCheck } from "lucide-react";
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
import type { CustomerItem } from "@/types/api";

const schema = z.object({
  full_name: z.string().min(2),
  company_name: z.string().optional(),
  contact_email: z.string().email(),
  password: z.string().min(10),
});

export default function CustomersPage() {
  const { session, hasPermission } = useAuth();
  const { notify } = useToast();
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);

  const query = useQuery({
    queryKey: ["customers", session?.active_organization.id],
    queryFn: () => apiRequest<CustomerItem[]>("/customers"),
    enabled: Boolean(session) && hasPermission("customers:manage"),
  });

  const form = useForm<z.infer<typeof schema>>({ resolver: zodResolver(schema) });

  const onCreate = async (values: z.infer<typeof schema>) => {
    try {
      await apiRequest("/customers", { method: "POST", body: JSON.stringify(values) });
      await queryClient.invalidateQueries({ queryKey: ["customers"] });
      form.reset();
      setOpen(false);
      notify("Customer organization provisioned", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to create customer", "error");
    }
  };

  const toggleStatus = async (cust: CustomerItem) => {
    const next = cust.status === "active" ? "suspended" : "active";
    try {
      await apiRequest(`/customers/${cust.id}/status`, {
        method: "PATCH",
        body: JSON.stringify({ status: next }),
      });
      await queryClient.invalidateQueries({ queryKey: ["customers"] });
      notify(`Customer ${next}`, "info");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to update status", "error");
    }
  };

  if (!hasPermission("customers:manage")) {
    return <Alert tone="warning">Customer management requires Reseller or Administrator permissions.</Alert>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">Customer Accounts</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Isolated tenant customer accounts with suspension controls and reseller allocation enforcement.
          </p>
        </div>
        <Button onClick={() => setOpen(true)}>
          <Plus className="h-4 w-4" />
          Create Customer
        </Button>
      </div>

      <Card>
        <CardContent>
          {query.isLoading ? (
            <Skeleton className="h-48 w-full" />
          ) : !query.data?.length ? (
            <EmptyState
              icon={<UserCheck className="h-5 w-5" />}
              title="No customer accounts yet"
              description="Provision your first isolated customer organization."
            />
          ) : (
            <Table>
              <thead>
                <tr>
                  <Th>Company / Contact</Th>
                  <Th>Status</Th>
                  <Th>Created</Th>
                  <Th className="text-right">Action</Th>
                </tr>
              </thead>
              <tbody>
                {query.data.map((cust) => (
                  <tr key={cust.id}>
                    <Td>
                      <div className="font-medium">{cust.company_name || "Individual Account"}</div>
                      <div className="text-xs text-[var(--text-muted)]">{cust.contact_email}</div>
                    </Td>
                    <Td>
                      <Badge tone={cust.status === "active" ? "success" : "danger"}>{cust.status}</Badge>
                    </Td>
                    <Td className="text-xs text-[var(--text-muted)]">
                      {new Date(cust.created_at).toLocaleDateString()}
                    </Td>
                    <Td className="text-right">
                      <Button variant="secondary" size="sm" onClick={() => toggleStatus(cust)}>
                        {cust.status === "active" ? "Suspend" : "Activate"}
                      </Button>
                    </Td>
                  </tr>
                ))}
              </tbody>
            </Table>
          )}
        </CardContent>
      </Card>

      <Dialog open={open} onClose={() => setOpen(false)} title="Create Customer Account">
        <form onSubmit={form.handleSubmit(onCreate)} className="space-y-4">
          <Input label="Owner full name" error={form.formState.errors.full_name?.message} {...form.register("full_name")} />
          <Input label="Company name" {...form.register("company_name")} />
          <Input label="Contact email" type="email" error={form.formState.errors.contact_email?.message} {...form.register("contact_email")} />
          <Input label="Initial password" type="password" error={form.formState.errors.password?.message} {...form.register("password")} />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit" loading={form.formState.isSubmitting}>Create Customer</Button>
          </div>
        </form>
      </Dialog>
    </div>
  );
}
