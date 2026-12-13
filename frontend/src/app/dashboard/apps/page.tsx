"use client";

import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Boxes, Upload } from "lucide-react";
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

interface InstalledAppItem {
  id: string;
  website_id: string;
  app_slug: string;
  version: string;
  install_path: string;
  status: string;
  created_at: string;
}

export default function AppsInstallerPage() {
  const { session, hasPermission } = useAuth();
  const { notify } = useToast();
  const queryClient = useQueryClient();

  const [selectedSiteId, setSelectedSiteId] = useState("");
  const [installPath, setInstallPath] = useState("billing");
  const [uploading, setUploading] = useState(false);

  const websites = useQuery({
    queryKey: ["hosting-websites", session?.active_organization.id],
    queryFn: () => apiRequest<WebsiteItem[]>("/hosting/websites"),
    enabled: Boolean(session),
  });

  const apps = useQuery({
    queryKey: ["installed-apps", session?.active_organization.id],
    queryFn: () => apiRequest<InstalledAppItem[]>("/apps"),
    enabled: Boolean(session),
  });

  const activeSiteId = selectedSiteId || websites.data?.[0]?.id || "";

  const handleInstallScaffold = async (appSlug: "php_starter" | "whmcs_preflight") => {
    if (!activeSiteId) return notify("Provision a website first", "error");
    try {
      await apiRequest("/apps/install", {
        method: "POST",
        body: JSON.stringify({
          website_id: activeSiteId,
          app_slug: appSlug,
          install_path: appSlug === "whmcs_preflight" ? installPath : "",
        }),
      });
      await queryClient.invalidateQueries({ queryKey: ["installed-apps"] });
      notify(`Installed ${appSlug} into website`, "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Installation failed", "error");
    }
  };

  const handleUploadWhmcsZip = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !activeSiteId) return;
    setUploading(true);
    const fd = new FormData();
    fd.append("website_id", activeSiteId);
    fd.append("app_slug", "whmcs");
    fd.append("install_path", installPath);
    fd.append("file", file);
    try {
      await apiRequest("/apps/install-zip", { method: "POST", body: fd });
      await queryClient.invalidateQueries({ queryKey: ["installed-apps"] });
      notify(`Extracted ${file.name} into website/${installPath || "public_html"}`, "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Zip deployment failed", "error");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  };

  if (!hasPermission("hosting:manage")) {
    return <Alert tone="warning">Your role does not permit installing applications.</Alert>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">
            App &amp; WHMCS Installer
          </h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Deploy PHP starter templates, run WHMCS PHP/ionCube preflight checks, or extract your licensed WHMCS `.zip` safely.
          </p>
        </div>
        {websites.data && websites.data.length > 0 && (
          <Select value={activeSiteId} onChange={(e) => setSelectedSiteId(e.target.value)} aria-label="Target Website">
            {websites.data.map((site) => (
              <option key={site.id} value={site.id}>{site.primary_domain}</option>
            ))}
          </Select>
        )}
      </div>

      {!activeSiteId ? (
        <EmptyState
          icon={<Boxes className="h-5 w-5" />}
          title="No website available"
          description="Provision a website under Websites & Domains first, then deploy apps or WHMCS into it."
        />
      ) : (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Install WHMCS on Website</CardTitle>
              <CardDescription>
                Prepare the website for WHMCS (checks PHP/MySQL/cURL/ionCube + generates `configuration.php.example`) or upload your licensed WHMCS `.zip` archive directly (zip-slip protected).
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <Input
                label="Subfolder inside public_html (leave blank for root)"
                placeholder="billing"
                value={installPath}
                onChange={(e) => setInstallPath(e.target.value)}
              />
              <div className="flex flex-wrap gap-3">
                <Button variant="secondary" onClick={() => handleInstallScaffold("whmcs_preflight")}>
                  Generate WHMCS Preflight &amp; Config Template
                </Button>
                <label className="inline-flex h-9 cursor-pointer items-center gap-2 rounded-lg bg-[var(--accent-primary)] px-4 text-sm font-medium text-[var(--accent-primary-fg)] hover:opacity-90">
                  <Upload className="h-4 w-4" />
                  {uploading ? "Extracting..." : "Upload Licensed WHMCS .zip"}
                  <input type="file" accept=".zip" className="hidden" onChange={handleUploadWhmcsZip} disabled={uploading} />
                </label>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>PHP Application Starters</CardTitle>
              <CardDescription>Quick-deploy a minimal PHP entry point into `public_html`.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <p className="text-sm text-[var(--text-secondary)]">
                Creates `index.php` inside the selected website&apos;s sandboxed web root so you can verify PHP-FPM routing immediately.
              </p>
              <Button variant="secondary" onClick={() => handleInstallScaffold("php_starter")}>
                Deploy PHP Starter (`index.php`)
              </Button>
            </CardContent>
          </Card>
        </div>
      )}

      <Card>
        <CardHeader><CardTitle>Installed Applications</CardTitle></CardHeader>
        <CardContent>
          {apps.isLoading ? (
            <Skeleton className="h-32 w-full" />
          ) : !apps.data?.length ? (
            <EmptyState icon={<Boxes className="h-5 w-5" />} title="No apps deployed yet" description="Deploy WHMCS or a PHP starter above." />
          ) : (
            <Table>
              <thead>
                <tr>
                  <Th>Application</Th>
                  <Th>Version</Th>
                  <Th>Path</Th>
                  <Th>Status</Th>
                  <Th>Installed</Th>
                </tr>
              </thead>
              <tbody>
                {apps.data.map((a) => (
                  <tr key={a.id}>
                    <Td className="font-mono text-xs font-medium">{a.app_slug}</Td>
                    <Td className="text-xs">{a.version}</Td>
                    <Td className="font-mono text-xs">/{a.install_path}</Td>
                    <Td><Badge tone="success">{a.status}</Badge></Td>
                    <Td className="text-xs text-[var(--text-muted)]">{new Date(a.created_at).toLocaleString()}</Td>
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
