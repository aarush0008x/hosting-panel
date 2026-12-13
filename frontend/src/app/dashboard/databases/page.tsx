"use client";

import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Database, Plus, Trash2 } from "lucide-react";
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
import type { DatabaseItem, DatabaseUserItem, HostingAccount } from "@/types/api";

export default function DatabasesPage() {
  const { session, hasPermission } = useAuth();
  const { notify } = useToast();
  const queryClient = useQueryClient();

  const [dbName, setDbName] = useState("");
  const [engine, setEngine] = useState("mariadb");
  const [accountId, setAccountId] = useState("");

  const [selectedDbId, setSelectedDbId] = useState("");
  const [dbUser, setDbUser] = useState("");
  const [dbPassword, setDbPassword] = useState("");
  const [privileges, setPrivileges] = useState("ALL");

  const accounts = useQuery({
    queryKey: ["hosting-accounts", session?.active_organization.id],
    queryFn: () => apiRequest<HostingAccount[]>("/hosting/accounts"),
    enabled: Boolean(session),
  });

  const databases = useQuery({
    queryKey: ["databases", session?.active_organization.id],
    queryFn: () => apiRequest<DatabaseItem[]>("/databases"),
    enabled: Boolean(session) && hasPermission("databases:manage"),
  });

  const dbUsers = useQuery({
    queryKey: ["database-users", session?.active_organization.id],
    queryFn: () => apiRequest<DatabaseUserItem[]>("/databases/users"),
    enabled: Boolean(session) && hasPermission("databases:manage"),
  });

  const handleCreateDb = async (e: React.FormEvent) => {
    e.preventDefault();
    const acc = accountId || accounts.data?.[0]?.id;
    if (!acc) return notify("Create a hosting account first", "error");
    try {
      await apiRequest("/databases", {
        method: "POST",
        body: JSON.stringify({ hosting_account_id: acc, name: dbName, engine }),
      });
      setDbName("");
      await queryClient.invalidateQueries({ queryKey: ["databases"] });
      notify("Database created", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to create database", "error");
    }
  };

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    const targetDb = selectedDbId || databases.data?.[0]?.id;
    if (!targetDb) return notify("Create a database first", "error");
    try {
      await apiRequest("/databases/users", {
        method: "POST",
        body: JSON.stringify({ database_id: targetDb, username: dbUser, password: dbPassword, privileges }),
      });
      setDbUser("");
      setDbPassword("");
      await queryClient.invalidateQueries({ queryKey: ["database-users"] });
      notify("Database user created", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to create database user", "error");
    }
  };

  const handleDeleteDb = async (id: string) => {
    try {
      await apiRequest(`/databases/${id}`, { method: "DELETE" });
      await queryClient.invalidateQueries({ queryKey: ["databases"] });
      notify("Database deleted", "info");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to delete database", "error");
    }
  };

  if (!hasPermission("databases:manage")) {
    return <Alert tone="warning">Your role does not permit database management.</Alert>;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">Database Management</h1>
        <p className="text-sm text-[var(--text-secondary)]">
          Provision MariaDB/PostgreSQL databases, scoped database users, and inspect connection endpoints.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>Create Database</CardTitle></CardHeader>
          <CardContent>
            <form onSubmit={handleCreateDb} className="space-y-3">
              <Select label="Hosting account" value={accountId || accounts.data?.[0]?.id || ""} onChange={(e) => setAccountId(e.target.value)}>
                {(accounts.data ?? []).map((a) => (
                  <option key={a.id} value={a.id}>{a.system_username}</option>
                ))}
              </Select>
              <Input label="Database name" placeholder="app_prod" value={dbName} onChange={(e) => setDbName(e.target.value)} required />
              <Select label="Engine" value={engine} onChange={(e) => setEngine(e.target.value)}>
                <option value="mariadb">MariaDB</option>
                <option value="postgresql">PostgreSQL</option>
              </Select>
              <Button type="submit" size="sm"><Plus className="h-3.5 w-3.5" /> Create Database</Button>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>Create Database User</CardTitle></CardHeader>
          <CardContent>
            <form onSubmit={handleCreateUser} className="space-y-3">
              <Select label="Target database" value={selectedDbId || databases.data?.[0]?.id || ""} onChange={(e) => setSelectedDbId(e.target.value)}>
                {(databases.data ?? []).map((d) => (
                  <option key={d.id} value={d.id}>{d.name}</option>
                ))}
              </Select>
              <Input label="Username" placeholder="app_user" value={dbUser} onChange={(e) => setDbUser(e.target.value)} required />
              <Input label="Password" type="password" value={dbPassword} onChange={(e) => setDbPassword(e.target.value)} required />
              <Select label="Privileges" value={privileges} onChange={(e) => setPrivileges(e.target.value)}>
                <option value="ALL">ALL</option>
                <option value="READ_WRITE">READ_WRITE</option>
                <option value="READ_ONLY">READ_ONLY</option>
              </Select>
              <Button type="submit" size="sm"><Plus className="h-3.5 w-3.5" /> Create User</Button>
            </form>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader><CardTitle>Databases &amp; Connection Endpoints</CardTitle></CardHeader>
        <CardContent>
          {databases.isLoading ? (
            <Skeleton className="h-40 w-full" />
          ) : !databases.data?.length ? (
            <EmptyState icon={<Database className="h-5 w-5" />} title="No databases yet" description="Create your first database above." />
          ) : (
            <Table>
              <thead>
                <tr>
                  <Th>Name</Th>
                  <Th>Engine</Th>
                  <Th>Endpoint</Th>
                  <Th>Host Integration</Th>
                  <Th className="text-right">Action</Th>
                </tr>
              </thead>
              <tbody>
                {databases.data.map((d) => (
                  <tr key={d.id}>
                    <Td className="font-mono text-xs font-medium">{d.name}</Td>
                    <Td><Badge tone="neutral">{d.engine}</Badge></Td>
                    <Td className="font-mono text-xs">{d.connection_host}:{d.connection_port}</Td>
                    <Td><Badge tone={d.provisioning_mode === "mariadb_live" ? "success" : "warning"}>{d.provisioning_mode}</Badge></Td>
                    <Td className="text-right">
                      <Button variant="ghost" size="sm" onClick={() => handleDeleteDb(d.id)}>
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

      {dbUsers.data && dbUsers.data.length > 0 && (
        <Card>
          <CardHeader><CardTitle>Database Users</CardTitle></CardHeader>
          <CardContent>
            <Table>
              <thead>
                <tr>
                  <Th>Username</Th>
                  <Th>Privileges</Th>
                  <Th>Created</Th>
                </tr>
              </thead>
              <tbody>
                {dbUsers.data.map((u) => (
                  <tr key={u.id}>
                    <Td className="font-mono text-xs">{u.username}</Td>
                    <Td><Badge tone="info">{u.privileges}</Badge></Td>
                    <Td className="text-xs text-[var(--text-muted)]">{new Date(u.created_at).toLocaleDateString()}</Td>
                  </tr>
                ))}
              </tbody>
            </Table>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
