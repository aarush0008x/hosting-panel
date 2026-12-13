"use client";

import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { KeyRound, Plus, ShieldOff } from "lucide-react";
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
import type { LicenseItem, LicenseValidationResult } from "@/types/api";

export default function LicensingPage() {
  const { session, hasPermission } = useAuth();
  const { notify } = useToast();
  const queryClient = useQueryClient();

  const [orgId, setOrgId] = useState(session?.active_organization.id ?? "");
  const [tier, setTier] = useState("pro");
  const [maxServers, setMaxServers] = useState("5");
  const [validDays, setValidDays] = useState("365");
  const [validateKey, setValidateKey] = useState("");
  const [validationResult, setValidationResult] = useState<LicenseValidationResult | null>(null);

  const canManage = hasPermission("licensing:manage");

  const pubKey = useQuery({
    queryKey: ["license-public-key"],
    queryFn: () => apiRequest<{ algorithm: string; public_key_pem: string }>("/licenses/public-key"),
    enabled: Boolean(session) && canManage,
  });

  const licenses = useQuery({
    queryKey: ["licenses"],
    queryFn: () => apiRequest<LicenseItem[]>("/licenses"),
    enabled: Boolean(session) && canManage,
  });

  const handleIssue = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/licenses", {
        method: "POST",
        body: JSON.stringify({
          organization_id: orgId || session?.active_organization.id,
          tier,
          max_servers: Number(maxServers),
          valid_days: Number(validDays),
          entitlements: { multi_server: true },
        }),
      });
      await queryClient.invalidateQueries({ queryKey: ["licenses"] });
      notify("Ed25519 signed license issued", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to issue license", "error");
    }
  };

  const handleValidate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await apiRequest<LicenseValidationResult>("/licenses/validate", {
        method: "POST",
        skipCsrf: true,
        body: JSON.stringify({ license_key_id: validateKey }),
      });
      setValidationResult(res);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Validation failed", "error");
    }
  };

  const handleRevoke = async (id: string) => {
    try {
      await apiRequest(`/licenses/${id}/revoke`, { method: "POST" });
      await queryClient.invalidateQueries({ queryKey: ["licenses"] });
      notify("License revoked", "info");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Revoke failed", "error");
    }
  };

  if (!canManage) {
    return <Alert tone="warning">Platform Owner authorization is required to manage commercial licenses.</Alert>;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">Commercial Licensing</h1>
        <p className="text-sm text-[var(--text-secondary)]">
          Asymmetric Ed25519 license signing, server limits, validation, grace-period tracking, and revocation.
        </p>
      </div>

      {pubKey.data && (
        <Card>
          <CardHeader>
            <CardTitle>Public Verification Key ({pubKey.data.algorithm})</CardTitle>
            <CardDescription>
              Customer installations use only this public key; the private signing key never leaves the licensing server.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <pre className="overflow-x-auto rounded-lg bg-[var(--surface-subtle)] p-3 font-mono text-xs">
              {pubKey.data.public_key_pem}
            </pre>
          </CardContent>
        </Card>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>Issue Signed License</CardTitle></CardHeader>
          <CardContent>
            <form onSubmit={handleIssue} className="space-y-3">
              <Input label="Target Organization UUID" value={orgId} onChange={(e) => setOrgId(e.target.value)} required />
              <div className="grid grid-cols-3 gap-3">
                <Select label="Tier" value={tier} onChange={(e) => setTier(e.target.value)}>
                  <option value="starter">starter</option>
                  <option value="pro">pro</option>
                  <option value="reseller">reseller</option>
                  <option value="enterprise">enterprise</option>
                </Select>
                <Input label="Max Servers" type="number" value={maxServers} onChange={(e) => setMaxServers(e.target.value)} required />
                <Input label="Valid Days" type="number" value={validDays} onChange={(e) => setValidDays(e.target.value)} required />
              </div>
              <Button type="submit" size="sm"><Plus className="h-3.5 w-3.5" /> Issue License</Button>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>Validate License Key</CardTitle></CardHeader>
          <CardContent className="space-y-3">
            <form onSubmit={handleValidate} className="flex gap-2 items-end">
              <div className="flex-1">
                <Input label="License Key ID" placeholder="LIC-..." value={validateKey} onChange={(e) => setValidateKey(e.target.value)} required />
              </div>
              <Button type="submit" variant="secondary">Verify</Button>
            </form>
            {validationResult && (
              <Alert tone={validationResult.valid ? "success" : "danger"} title={validationResult.reason}>
                Signature verified: {String(validationResult.signature_verified)} · Tier: {validationResult.tier} · Max servers: {validationResult.max_servers}
              </Alert>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader><CardTitle>Issued Licenses</CardTitle></CardHeader>
        <CardContent>
          {licenses.isLoading ? (
            <Skeleton className="h-40 w-full" />
          ) : !licenses.data?.length ? (
            <EmptyState icon={<KeyRound className="h-5 w-5" />} title="No licenses issued" description="Issue an Ed25519 signed license above." />
          ) : (
            <Table>
              <thead>
                <tr>
                  <Th>Key ID</Th>
                  <Th>Tier</Th>
                  <Th>Server Limit</Th>
                  <Th>Status</Th>
                  <Th>Expires</Th>
                  <Th className="text-right">Action</Th>
                </tr>
              </thead>
              <tbody>
                {licenses.data.map((lic) => (
                  <tr key={lic.id}>
                    <Td className="font-mono text-xs">{lic.license_key_id}</Td>
                    <Td><Badge tone="info">{lic.tier}</Badge></Td>
                    <Td className="text-xs">{lic.max_servers}</Td>
                    <Td><Badge tone={lic.is_revoked ? "danger" : "success"}>{lic.is_revoked ? "Revoked" : "Active"}</Badge></Td>
                    <Td className="text-xs text-[var(--text-muted)]">{new Date(lic.expires_at).toLocaleDateString()}</Td>
                    <Td className="text-right">
                      {!lic.is_revoked && (
                        <Button variant="danger" size="sm" onClick={() => handleRevoke(lic.id)}>
                          <ShieldOff className="h-3.5 w-3.5" /> Revoke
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
