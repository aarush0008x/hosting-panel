"use client";

import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Globe, Plus } from "lucide-react";
import { useAuth, useToast } from "@/components/providers";
import {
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
import type { DomainItem, HostingAccount, HostingPackage, WebsiteItem } from "@/types/api";

export default function HostingPage() {
  const { session, hasPermission } = useAuth();
  const { notify } = useToast();
  const queryClient = useQueryClient();

  const [pkgName, setPkgName] = useState("");
  const [sysUser, setSysUser] = useState("");
  const [selectedPkgId, setSelectedPkgId] = useState("");
  const [siteDomain, setSiteDomain] = useState("");
  const [selectedAccId, setSelectedAccId] = useState("");
  const [phpVersion, setPhpVersion] = useState("8.3");
  const [vhostPreview, setVhostPreview] = useState<WebsiteItem | null>(null);

  const canManage = hasPermission("hosting:manage");

  const packages = useQuery({
    queryKey: ["hosting-packages", session?.active_organization.id],
    queryFn: () => apiRequest<HostingPackage[]>("/hosting/packages"),
    enabled: Boolean(session),
  });

  const accounts = useQuery({
    queryKey: ["hosting-accounts", session?.active_organization.id],
    queryFn: () => apiRequest<HostingAccount[]>("/hosting/accounts"),
    enabled: Boolean(session),
  });

  const websites = useQuery({
    queryKey: ["hosting-websites", session?.active_organization.id],
    queryFn: () => apiRequest<WebsiteItem[]>("/hosting/websites"),
    enabled: Boolean(session),
  });

  const domains = useQuery({
    queryKey: ["hosting-domains", session?.active_organization.id],
    queryFn: () => apiRequest<DomainItem[]>("/domains"),
    enabled: Boolean(session),
  });

  const createPackage = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/hosting/packages", { method: "POST", body: JSON.stringify({ name: pkgName }) });
      setPkgName("");
      await queryClient.invalidateQueries({ queryKey: ["hosting-packages"] });
      notify("Hosting package created", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to create package", "error");
    }
  };

  const createAccount = async (e: React.FormEvent) => {
    e.preventDefault();
    const pkgId = selectedPkgId || packages.data?.[0]?.id;
    if (!pkgId) return notify("Create a hosting package first", "error");
    try {
      await apiRequest("/hosting/accounts", {
        method: "POST",
        body: JSON.stringify({ package_id: pkgId, system_username: sysUser }),
      });
      setSysUser("");
      await queryClient.invalidateQueries({ queryKey: ["hosting-accounts"] });
      notify("Hosting account created", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to create hosting account", "error");
    }
  };

  const createWebsite = async (e: React.FormEvent) => {
    e.preventDefault();
    const accId = selectedAccId || accounts.data?.[0]?.id;
    if (!accId) return notify("Create a hosting account first", "error");
    try {
      await apiRequest("/hosting/websites", {
        method: "POST",
        body: JSON.stringify({ hosting_account_id: accId, primary_domain: siteDomain, php_version: phpVersion }),
      });
      setSiteDomain("");
      await queryClient.invalidateQueries({ queryKey: ["hosting-websites"] });
      await queryClient.invalidateQueries({ queryKey: ["hosting-domains"] });
      notify("Website provisioned with Nginx vhost & sandboxed web root", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to create website", "error");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">
          Websites, Accounts &amp; Domains
        </h1>
        <p className="text-sm text-[var(--text-secondary)]">
          Manage hosting packages, isolated system accounts, PHP-FPM versions, and Nginx virtual hosts.
        </p>
      </div>

      {canManage && (
        <div className="grid gap-4 lg:grid-cols-3">
          <Card>
            <CardHeader>
              <CardTitle>1. Hosting Package</CardTitle>
              <CardDescription>Define disk, database, and website limits.</CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={createPackage} className="space-y-3">
                <Input label="Package name" placeholder="Starter 10GB" value={pkgName} onChange={(e) => setPkgName(e.target.value)} required />
                <Button type="submit" size="sm" className="w-full"><Plus className="h-3.5 w-3.5" /> Create Package</Button>
              </form>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>2. Hosting Account</CardTitle>
              <CardDescription>Bind an isolated system username to a package.</CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={createAccount} className="space-y-3">
                <Select label="Package" value={selectedPkgId || packages.data?.[0]?.id || ""} onChange={(e) => setSelectedPkgId(e.target.value)}>
                  {(packages.data ?? []).map((p) => (
                    <option key={p.id} value={p.id}>{p.name}</option>
                  ))}
                </Select>
                <Input label="System username" placeholder="siteuser1" value={sysUser} onChange={(e) => setSysUser(e.target.value)} required />
                <Button type="submit" size="sm" className="w-full"><Plus className="h-3.5 w-3.5" /> Create Account</Button>
              </form>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>3. Provision Website</CardTitle>
              <CardDescription>Creates web root, domain record, and Nginx config.</CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={createWebsite} className="space-y-3">
                <Select label="Account" value={selectedAccId || accounts.data?.[0]?.id || ""} onChange={(e) => setSelectedAccId(e.target.value)}>
                  {(accounts.data ?? []).map((a) => (
                    <option key={a.id} value={a.id}>{a.system_username}</option>
                  ))}
                </Select>
                <Input label="Primary domain" placeholder="app.example.com" value={siteDomain} onChange={(e) => setSiteDomain(e.target.value)} required />
                <Select label="PHP Version" value={phpVersion} onChange={(e) => setPhpVersion(e.target.value)}>
                  <option value="8.3">PHP 8.3</option>
                  <option value="8.4">PHP 8.4</option>
                  <option value="8.2">PHP 8.2</option>
                  <option value="8.1">PHP 8.1</option>
                </Select>
                <Button type="submit" size="sm" className="w-full"><Plus className="h-3.5 w-3.5" /> Provision Website</Button>
              </form>
            </CardContent>
          </Card>
        </div>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Websites</CardTitle>
          <CardDescription>Domains tracked: {domains.data?.length ?? 0}</CardDescription>
        </CardHeader>
        <CardContent>
          {websites.isLoading ? (
            <Skeleton className="h-40 w-full" />
          ) : !websites.data?.length ? (
            <EmptyState
              icon={<Globe className="h-5 w-5" />}
              title="No websites provisioned"
              description="Create a package and hosting account above, then provision your first website."
            />
          ) : (
            <Table>
              <thead>
                <tr>
                  <Th>Primary Domain</Th>
                  <Th>Document Root</Th>
                  <Th>PHP</Th>
                  <Th>Status</Th>
                  <Th className="text-right">Config</Th>
                </tr>
              </thead>
              <tbody>
                {websites.data.map((site) => (
                  <tr key={site.id}>
                    <Td className="font-medium">{site.primary_domain}</Td>
                    <Td className="font-mono text-xs text-[var(--text-secondary)]">{site.document_root}</Td>
                    <Td><Badge tone="neutral">PHP {site.php_version}</Badge></Td>
                    <Td><Badge tone="success">{site.status}</Badge></Td>
                    <Td className="text-right">
                      <Button variant="secondary" size="sm" onClick={() => setVhostPreview(site)}>
                        Nginx Vhost
                      </Button>
                    </Td>
                  </tr>
                ))}
              </tbody>
            </Table>
          )}
        </CardContent>
      </Card>

      <Dialog
        open={Boolean(vhostPreview)}
        onClose={() => setVhostPreview(null)}
        title={`Nginx Virtual Host — ${vhostPreview?.primary_domain ?? ""}`}
      >
        <pre className="overflow-x-auto rounded-lg bg-[var(--surface-subtle)] p-4 font-mono text-xs text-[var(--text-primary)]">
          {vhostPreview?.nginx_vhost_preview}
        </pre>
      </Dialog>
    </div>
  );
}
