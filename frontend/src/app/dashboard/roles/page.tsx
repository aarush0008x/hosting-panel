"use client";

import React from "react";
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "@/components/providers";
import { Alert, Badge, Card, CardContent, CardDescription, CardHeader, CardTitle, Skeleton } from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import type { RoleItem } from "@/types/api";

export default function RolesPage() {
  const { session, hasPermission } = useAuth();
  const rolesQuery = useQuery({
    queryKey: ["roles", session?.active_organization.id],
    queryFn: () => apiRequest<RoleItem[]>("/roles"),
    enabled: Boolean(session) && hasPermission("roles:read"),
  });

  if (!hasPermission("roles:read")) {
    return <Alert tone="warning">Your role does not permit viewing the RBAC catalog.</Alert>;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">Roles &amp; Permissions</h1>
        <p className="text-sm text-[var(--text-secondary)]">
          System and organization-scoped RBAC definitions enforced at every API boundary.
        </p>
      </div>

      {rolesQuery.isLoading ? (
        <div className="grid gap-4 md:grid-cols-2">
          <Skeleton className="h-44" />
          <Skeleton className="h-44" />
        </div>
      ) : rolesQuery.isError ? (
        <Alert tone="danger">
          {rolesQuery.error instanceof Error ? rolesQuery.error.message : "Failed to load roles"}
        </Alert>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {rolesQuery.data?.map((role) => (
            <Card key={role.id}>
              <CardHeader>
                <div className="flex items-center justify-between gap-2">
                  <CardTitle>{role.name}</CardTitle>
                  <Badge tone={role.is_system ? "neutral" : "info"}>
                    {role.is_system ? "System Role" : "Custom Role"}
                  </Badge>
                </div>
                <CardDescription>{role.description}</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="flex flex-wrap gap-1.5">
                  {role.permissions.map((perm) => (
                    <span
                      key={perm}
                      className="rounded-md border border-[var(--border-subtle)] bg-[var(--surface-subtle)] px-2 py-0.5 font-mono text-[11px] text-[var(--text-secondary)]"
                    >
                      {perm}
                    </span>
                  ))}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
