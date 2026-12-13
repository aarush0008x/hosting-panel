"use client";

import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Lock, Plus, RefreshCw } from "lucide-react";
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
  Select,
  Skeleton,
  Table,
  Td,
  Th,
} from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import type { DomainItem, SslCertificateItem } from "@/types/api";

export default function SslPage() {
  const { session, hasPermission } = useAuth();
  const { notify } = useToast();
  const queryClient = useQueryClient();

  const [domainId, setDomainId] = useState("");
  const [issuer, setIssuer] = useState("letsencrypt");
  const [pemInput, setPemInput] = useState("");
  const [inspected, setInspected] = useState<{ subject: string; issuer: string; not_valid_after: string; san_domains: string[] } | null>(null);

  const domains = useQuery({
    queryKey: ["hosting-domains", session?.active_organization.id],
    queryFn: () => apiRequest<DomainItem[]>("/domains"),
    enabled: Boolean(session),
  });

  const certs = useQuery({
    queryKey: ["ssl-certs", session?.active_organization.id],
    queryFn: () => apiRequest<SslCertificateItem[]>("/ssl/certificates"),
    enabled: Boolean(session) && hasPermission("ssl:manage"),
  });

  const handleIssue = async (e: React.FormEvent) => {
    e.preventDefault();
    const dom = domainId || domains.data?.[0]?.id;
    if (!dom) return notify("Add a domain first", "error");
    try {
      await apiRequest("/ssl/certificates", { method: "POST", body: JSON.stringify({ domain_id: dom, issuer }) });
      await queryClient.invalidateQueries({ queryKey: ["ssl-certs"] });
      notify("SSL certificate request recorded", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to request certificate", "error");
    }
  };

  const handleRenew = async (id: string) => {
    try {
      await apiRequest(`/ssl/certificates/${id}/renew`, { method: "POST" });
      await queryClient.invalidateQueries({ queryKey: ["ssl-certs"] });
      notify("Renewal requested", "info");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to renew", "error");
    }
  };

  const handleInspect = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await apiRequest<typeof inspected>("/ssl/inspect", {
        method: "POST",
        body: JSON.stringify({ pem_certificate: pemInput }),
      });
      setInspected(res);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Invalid PEM certificate", "error");
    }
  };

  if (!hasPermission("ssl:manage")) {
    return <Alert tone="warning">Your role does not permit SSL management.</Alert>;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">SSL Certificates</h1>
        <p className="text-sm text-[var(--text-secondary)]">
          Manage ACME certificate issuance, renewals, and inspect X.509 certificate metadata.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>Request ACME Certificate</CardTitle></CardHeader>
          <CardContent>
            <form onSubmit={handleIssue} className="space-y-3">
              <Select label="Domain" value={domainId || domains.data?.[0]?.id || ""} onChange={(e) => setDomainId(e.target.value)}>
                {(domains.data ?? []).map((d) => (
                  <option key={d.id} value={d.id}>{d.domain_name}</option>
                ))}
              </Select>
              <Select label="Certificate Authority" value={issuer} onChange={(e) => setIssuer(e.target.value)}>
                <option value="letsencrypt">Let&apos;s Encrypt (Production)</option>
                <option value="letsencrypt_staging">Let&apos;s Encrypt (Staging)</option>
                <option value="custom">Custom PEM</option>
              </Select>
              <Button type="submit" size="sm"><Plus className="h-3.5 w-3.5" /> Issue Certificate</Button>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>Inspect X.509 PEM Certificate</CardTitle></CardHeader>
          <CardContent>
            <form onSubmit={handleInspect} className="space-y-3">
              <textarea
                rows={4}
                value={pemInput}
                onChange={(e) => setPemInput(e.target.value)}
                placeholder="-----BEGIN CERTIFICATE-----"
                className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-elevated)] p-2.5 font-mono text-xs"
              />
              <Button type="submit" variant="secondary" size="sm">Inspect PEM</Button>
            </form>
            {inspected && (
              <div className="mt-3 rounded-lg border border-[var(--border-subtle)] p-3 text-xs space-y-1">
                <div><strong>Subject:</strong> {inspected.subject}</div>
                <div><strong>Issuer:</strong> {inspected.issuer}</div>
                <div><strong>Expires:</strong> {new Date(inspected.not_valid_after).toLocaleString()}</div>
                <div><strong>SANs:</strong> {inspected.san_domains.join(", ") || "—"}</div>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader><CardTitle>Certificates</CardTitle></CardHeader>
        <CardContent>
          {certs.isLoading ? (
            <Skeleton className="h-40 w-full" />
          ) : !certs.data?.length ? (
            <EmptyState icon={<Lock className="h-5 w-5" />} title="No SSL certificates yet" description="Issue a certificate for an enrolled domain above." />
          ) : (
            <Table>
              <thead>
                <tr>
                  <Th>Domain</Th>
                  <Th>Issuer</Th>
                  <Th>Status</Th>
                  <Th>Expires</Th>
                  <Th className="text-right">Action</Th>
                </tr>
              </thead>
              <tbody>
                {certs.data.map((c) => (
                  <tr key={c.id}>
                    <Td className="font-medium">{c.domain_name}</Td>
                    <Td className="text-xs">{c.issuer}</Td>
                    <Td>
                      <Badge tone={c.status === "acme_queued" ? "success" : "warning"}>{c.status}</Badge>
                    </Td>
                    <Td className="text-xs text-[var(--text-muted)]">
                      {c.expires_at ? new Date(c.expires_at).toLocaleDateString() : "Pending ACME config"}
                    </Td>
                    <Td className="text-right">
                      <Button variant="secondary" size="sm" onClick={() => handleRenew(c.id)}>
                        <RefreshCw className="h-3.5 w-3.5" /> Renew
                      </Button>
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
