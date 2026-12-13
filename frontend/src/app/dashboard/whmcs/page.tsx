"use client";

import React, { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, KeyRound, Plug } from "lucide-react";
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
  Input,
  Skeleton,
} from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";

interface WhmcsConfig {
  configured: boolean;
  whmcs_url: string;
  whmcs_identifier: string;
  api_token_prefix: string | null;
  is_active: boolean;
  new_api_token?: string | null;
}

export default function WhmcsIntegrationPage() {
  const { session, hasPermission } = useAuth();
  const { notify } = useToast();
  const queryClient = useQueryClient();

  const [whmcsUrl, setWhmcsUrl] = useState("");
  const [identifier, setIdentifier] = useState("");
  const [generatedToken, setGeneratedToken] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const canManage = hasPermission("resellers:manage");

  const configQuery = useQuery({
    queryKey: ["whmcs-config", session?.active_organization.id],
    queryFn: () => apiRequest<WhmcsConfig>("/whmcs/config"),
    enabled: Boolean(session) && canManage,
  });

  useEffect(() => {
    if (!configQuery.data) return;
    setWhmcsUrl(configQuery.data.whmcs_url);
    setIdentifier(configQuery.data.whmcs_identifier);
  }, [configQuery.data]);

  const handleSave = async (rotateToken: boolean) => {
    setSaving(true);
    try {
      const res = await apiRequest<WhmcsConfig>(`/whmcs/config?rotate_token=${rotateToken}`, {
        method: "POST",
        body: JSON.stringify({ whmcs_url: whmcsUrl, whmcs_identifier: identifier }),
      });
      if (res.new_api_token) setGeneratedToken(res.new_api_token);
      await queryClient.invalidateQueries({ queryKey: ["whmcs-config"] });
      notify(rotateToken ? "Generated new WHMCS API token" : "WHMCS settings saved", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to save WHMCS config", "error");
    } finally {
      setSaving(false);
    }
  };

  if (!canManage) {
    return <Alert tone="warning">Reseller or Administrator permissions are required for WHMCS integration.</Alert>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">WHMCS Integration</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Connect an external WHMCS billing instance to automatically provision, suspend, unsuspend, and terminate hosting accounts.
          </p>
        </div>
        <a href="/api/v1/whmcs/module-download">
          <Button variant="secondary" size="sm">
            <Download className="h-4 w-4" />
            Download `hostingpanel.php` Module
          </Button>
        </a>
      </div>

      {generatedToken && (
        <Alert tone="info" title="One-time WHMCS Access Hash / API Token">
          <p className="mb-2 text-xs">
            Paste this token into WHMCS Admin → Setup → Servers → Access Hash. It is stored hashed and will not be shown again.
          </p>
          <code className="block rounded-lg bg-[var(--surface-subtle)] p-2.5 font-mono text-xs break-all">
            {generatedToken}
          </code>
        </Alert>
      )}

      {configQuery.isLoading ? (
        <Skeleton className="h-48 w-full" />
      ) : (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle>WHMCS Connection &amp; API Token</CardTitle>
                <Badge tone={configQuery.data?.configured ? "success" : "neutral"}>
                  {configQuery.data?.configured ? `Active (${configQuery.data.api_token_prefix}…)` : "Not Configured"}
                </Badge>
              </div>
              <CardDescription>Authenticates inbound WHMCS calls to `/api/v1/whmcs/provision`.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <Input label="WHMCS URL" placeholder="https://billing.aaren.bond" value={whmcsUrl} onChange={(e) => setWhmcsUrl(e.target.value)} />
              <Input label="WHMCS Server Identifier" placeholder="whmcs-primary" value={identifier} onChange={(e) => setIdentifier(e.target.value)} />
              <div className="flex flex-wrap gap-2">
                <Button onClick={() => handleSave(false)} loading={saving}>
                  <Plug className="h-4 w-4" /> Save Settings
                </Button>
                <Button variant="secondary" onClick={() => handleSave(true)} loading={saving}>
                  <KeyRound className="h-4 w-4" /> Generate / Rotate WHMCS Token
                </Button>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>WHMCS Setup Instructions</CardTitle>
              <CardDescription>Install the server module in your WHMCS directory.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-sm text-[var(--text-secondary)]">
              <p>1. Download `hostingpanel.php` above and place it at:</p>
              <pre className="rounded-lg bg-[var(--surface-subtle)] p-2.5 font-mono text-xs text-[var(--text-primary)]">
                modules/servers/hostingpanel/hostingpanel.php
              </pre>
              <p>2. In WHMCS Admin → **System Settings → Servers → Add New Server**, choose module **Hosting Control Panel**.</p>
              <p>3. Enter your control plane hostname (e.g. `panel.aaren.bond`) and paste the generated token into **Access Hash**.</p>
              <p>4. Click **Test Connection** to verify provisioning access.</p>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
