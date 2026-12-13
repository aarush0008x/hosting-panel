"use client";

import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { Trash2, UserPlus, Users } from "lucide-react";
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
  Dialog,
  EmptyState,
  Input,
  Select,
  Skeleton,
  Table,
  Td,
  Th,
} from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import type { OrganizationMember, RoleItem } from "@/types/api";

const addMemberSchema = z.object({
  full_name: z.string().min(2, "Full name is required"),
  email: z.string().email("Enter a valid email"),
  password: z
    .string()
    .min(10, "Initial password must be at least 10 characters")
    .regex(/[A-Z]/, "Include an uppercase letter")
    .regex(/[a-z]/, "Include a lowercase letter")
    .regex(/[0-9]/, "Include a number"),
  role_slug: z.string().min(1, "Select a role"),
});

export default function TeamPage() {
  const { session, hasPermission, refreshAuth } = useAuth();
  const { notify } = useToast();
  const queryClient = useQueryClient();
  const [openAdd, setOpenAdd] = useState(false);
  const [orgName, setOrgName] = useState(session?.active_organization.name ?? "");
  const [savingOrg, setSavingOrg] = useState(false);

  const canManageMembers = hasPermission("org:members:manage");
  const canUpdateOrg = hasPermission("org:update");

  const membersQuery = useQuery({
    queryKey: ["org-members", session?.active_organization.id],
    queryFn: () => apiRequest<OrganizationMember[]>("/organizations/current/members"),
    enabled: Boolean(session) && hasPermission("users:read"),
  });

  const rolesQuery = useQuery({
    queryKey: ["roles", session?.active_organization.id],
    queryFn: () => apiRequest<RoleItem[]>("/roles"),
    enabled: Boolean(session) && hasPermission("roles:read"),
  });

  const form = useForm<z.infer<typeof addMemberSchema>>({
    resolver: zodResolver(addMemberSchema),
    defaultValues: { role_slug: "staff" },
  });

  const handleRenameOrg = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingOrg(true);
    try {
      await apiRequest("/organizations/current", {
        method: "PATCH",
        body: JSON.stringify({ name: orgName }),
      });
      await refreshAuth();
      notify("Organization name updated", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to update organization", "error");
    } finally {
      setSavingOrg(false);
    }
  };

  const handleAddMember = async (values: z.infer<typeof addMemberSchema>) => {
    try {
      await apiRequest("/organizations/current/members", {
        method: "POST",
        body: JSON.stringify(values),
      });
      await queryClient.invalidateQueries({ queryKey: ["org-members"] });
      form.reset({ role_slug: "staff" });
      setOpenAdd(false);
      notify("Member added to organization", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to add member", "error");
    }
  };

  const handleRemoveMember = async (memberId: string) => {
    try {
      await apiRequest(`/organizations/current/members/${memberId}`, { method: "DELETE" });
      await queryClient.invalidateQueries({ queryKey: ["org-members"] });
      notify("Member removed", "info");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Unable to remove member", "error");
    }
  };

  if (!hasPermission("users:read")) {
    return (
      <Alert tone="warning" title="Restricted Access">
        Your current role ({session?.active_organization.role_name}) does not include permission to inspect organization
        members.
      </Alert>
    );
  }

  const assignableRoles = (rolesQuery.data ?? []).filter((r) => r.slug !== "platform_owner");

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">
            Organization &amp; Team
          </h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Manage tenant metadata and role-scoped members inside {session?.active_organization.name}.
          </p>
        </div>
        {canManageMembers && (
          <Button onClick={() => setOpenAdd(true)}>
            <UserPlus className="h-4 w-4" aria-hidden="true" />
            Add Member
          </Button>
        )}
      </div>

      {canUpdateOrg && (
        <Card>
          <CardHeader>
            <CardTitle>Organization Profile</CardTitle>
            <CardDescription>Slug: {session?.active_organization.slug}</CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleRenameOrg} className="flex flex-col gap-3 sm:flex-row sm:items-end max-w-lg">
              <div className="flex-1">
                <Input
                  label="Organization name"
                  value={orgName}
                  onChange={(e) => setOrgName(e.target.value)}
                  required
                />
              </div>
              <Button type="submit" loading={savingOrg}>
                Save Changes
              </Button>
            </form>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Members</CardTitle>
          <CardDescription>All members listed below are strictly isolated to this organization.</CardDescription>
        </CardHeader>
        <CardContent>
          {membersQuery.isLoading ? (
            <Skeleton className="h-40 w-full" />
          ) : membersQuery.isError ? (
            <Alert tone="danger">
              {membersQuery.error instanceof Error ? membersQuery.error.message : "Failed to load members"}
            </Alert>
          ) : !membersQuery.data?.length ? (
            <EmptyState
              icon={<Users className="h-5 w-5" />}
              title="No members found"
              description="Invite or add team members to collaborate within this organization."
            />
          ) : (
            <Table>
              <thead>
                <tr>
                  <Th>Member</Th>
                  <Th>Role</Th>
                  <Th>Status</Th>
                  <Th className="text-right">Actions</Th>
                </tr>
              </thead>
              <tbody>
                {membersQuery.data.map((member) => (
                  <tr key={member.member_id}>
                    <Td>
                      <div className="font-medium text-[var(--text-primary)]">{member.full_name}</div>
                      <div className="text-xs text-[var(--text-muted)]">{member.email}</div>
                    </Td>
                    <Td>
                      <Badge tone="neutral">{member.role_name}</Badge>
                    </Td>
                    <Td>
                      <Badge tone={member.is_active ? "success" : "danger"}>
                        {member.is_active ? "Active" : "Suspended"}
                      </Badge>
                    </Td>
                    <Td className="text-right">
                      {canManageMembers && member.user_id !== session?.user.id && (
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => handleRemoveMember(member.member_id)}
                          aria-label={`Remove ${member.full_name}`}
                        >
                          <Trash2 className="h-4 w-4 text-red-500" />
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

      <Dialog
        open={openAdd}
        onClose={() => setOpenAdd(false)}
        title="Add Organization Member"
        description="Assign an existing or newly provisioned user to this organization."
      >
        <form onSubmit={form.handleSubmit(handleAddMember)} className="space-y-4">
          <Input
            label="Full name"
            error={form.formState.errors.full_name?.message}
            {...form.register("full_name")}
          />
          <Input
            label="Email address"
            type="email"
            error={form.formState.errors.email?.message}
            {...form.register("email")}
          />
          <Input
            label="Initial password"
            type="password"
            hint="Used only if creating a new user account."
            error={form.formState.errors.password?.message}
            {...form.register("password")}
          />
          <Select label="Role" error={form.formState.errors.role_slug?.message} {...form.register("role_slug")}>
            {assignableRoles.map((role) => (
              <option key={role.id} value={role.slug}>
                {role.name}
              </option>
            ))}
          </Select>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setOpenAdd(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={form.formState.isSubmitting}>
              Add Member
            </Button>
          </div>
        </form>
      </Dialog>
    </div>
  );
}
