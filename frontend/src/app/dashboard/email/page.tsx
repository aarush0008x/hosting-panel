"use client";

import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Mail, Plus } from "lucide-react";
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
import type { DomainItem, EmailAccountItem, EmailDnsVerification, EmailForwarderItem } from "@/types/api";

export default function EmailPage() {
  const { session, hasPermission } = useAuth();
  const { notify } = useToast();
  const queryClient = useQueryClient();

  const [domainId, setDomainId] = useState("");
  const [localPart, setLocalPart] = useState("");
  const [password, setPassword] = useState("");
  const [quotaMb, setQuotaMb] = useState("1024");
  const [fwdSource, setFwdSource] = useState("");
  const [fwdDest, setFwdDest] = useState("");
  const [dnsVerification, setDnsVerification] = useState<EmailDnsVerification | null>(null);

  const domains = useQuery({
    queryKey: ["hosting-domains", session?.active_organization.id],
    queryFn: () => apiRequest<DomainItem[]>("/domains"),
    enabled: Boolean(session),
  });

  const mailboxes = useQuery({
    queryKey: ["email-mailboxes", session?.active_organization.id],
    queryFn: () => apiRequest<EmailAccountItem[]>("/email/mailboxes"),
    enabled: Boolean(session) && hasPermission("email:manage"),
  });

  const forwarders = useQuery({
    queryKey: ["email-forwarders", session?.active_organization.id],
    queryFn: () => apiRequest<EmailForwarderItem[]>("/email/forwarders"),
    enabled: Boolean(session) && hasPermission("email:manage"),
  });

  const activeDomainId = domainId || domains.data?.[0]?.id || "";

  const handleCreateMailbox = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeDomainId) return notify("Add a domain first", "error");
    try {
      await apiRequest("/email/mailboxes", {
        method: "POST",
        body: JSON.stringify({ domain_id: activeDomainId, local_part: localPart, password, quota_mb: Number(quotaMb) }),
      });
      setLocalPart("");
      setPassword("");
      await queryClient.invalidateQueries({ queryKey: ["email-mailboxes"] });
      notify("Mailbox created", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to create mailbox", "error");
    }
  };

  const handleCreateForwarder = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeDomainId) return notify("Add a domain first", "error");
    try {
      await apiRequest("/email/forwarders", {
        method: "POST",
        body: JSON.stringify({ domain_id: activeDomainId, source_local_part: fwdSource, destination_address: fwdDest }),
      });
      setFwdSource("");
      setFwdDest("");
      await queryClient.invalidateQueries({ queryKey: ["email-forwarders"] });
      notify("Forwarder created", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to create forwarder", "error");
    }
  };

  const handleVerifyDns = async () => {
    if (!activeDomainId) return;
    try {
      const res = await apiRequest<EmailDnsVerification>(`/email/verify-dns/${activeDomainId}`);
      setDnsVerification(res);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to verify DNS", "error");
    }
  };

  if (!hasPermission("email:manage")) {
    return <Alert tone="warning">Your role does not permit email management.</Alert>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">Email Hosting</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Manage mailboxes, quotas, forwarders, and verify MX/SPF/DKIM/DMARC deliverability records.
          </p>
        </div>
        {activeDomainId && (
          <div className="flex items-center gap-2">
            <Select value={activeDomainId} onChange={(e) => setDomainId(e.target.value)} aria-label="Email Domain">
              {(domains.data ?? []).map((d) => (
                <option key={d.id} value={d.id}>{d.domain_name}</option>
              ))}
            </Select>
            <Button variant="secondary" size="sm" onClick={handleVerifyDns}>Verify Mail DNS</Button>
          </div>
        )}
      </div>

      {dnsVerification && (
        <Alert tone={dnsVerification.has_mx && dnsVerification.has_spf && dnsVerification.has_dmarc ? "success" : "warning"} title={`Deliverability check for ${dnsVerification.domain_name}`}>
          <div className="mt-1 flex flex-wrap gap-2">
            <Badge tone={dnsVerification.has_mx ? "success" : "danger"}>MX</Badge>
            <Badge tone={dnsVerification.has_spf ? "success" : "danger"}>SPF</Badge>
            <Badge tone={dnsVerification.has_dkim ? "success" : "warning"}>DKIM</Badge>
            <Badge tone={dnsVerification.has_dmarc ? "success" : "danger"}>DMARC</Badge>
          </div>
          {dnsVerification.recommendations.length > 0 && (
            <ul className="mt-2 list-disc pl-4 text-xs">
              {dnsVerification.recommendations.map((rec) => <li key={rec}>{rec}</li>)}
            </ul>
          )}
        </Alert>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>Create Mailbox</CardTitle></CardHeader>
          <CardContent>
            <form onSubmit={handleCreateMailbox} className="space-y-3">
              <Input label="Local part (before @)" placeholder="support" value={localPart} onChange={(e) => setLocalPart(e.target.value)} required />
              <Input label="Password" type="password" value={password} onChange={(e) => setPassword(e.target.value)} required />
              <Input label="Quota (MB)" type="number" value={quotaMb} onChange={(e) => setQuotaMb(e.target.value)} required />
              <Button type="submit" size="sm"><Plus className="h-3.5 w-3.5" /> Create Mailbox</Button>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>Create Forwarder</CardTitle></CardHeader>
          <CardContent>
            <form onSubmit={handleCreateForwarder} className="space-y-3">
              <Input label="Source local part" placeholder="sales" value={fwdSource} onChange={(e) => setFwdSource(e.target.value)} required />
              <Input label="Destination email" type="email" placeholder="team@example.com" value={fwdDest} onChange={(e) => setFwdDest(e.target.value)} required />
              <Button type="submit" variant="secondary" size="sm"><Plus className="h-3.5 w-3.5" /> Add Forwarder</Button>
            </form>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader><CardTitle>Mailboxes &amp; Forwarders ({forwarders.data?.length ?? 0})</CardTitle></CardHeader>
        <CardContent>
          {mailboxes.isLoading ? (
            <Skeleton className="h-40 w-full" />
          ) : !mailboxes.data?.length ? (
            <EmptyState icon={<Mail className="h-5 w-5" />} title="No mailboxes yet" description="Create a mailbox for an organization domain above." />
          ) : (
            <Table>
              <thead>
                <tr>
                  <Th>Address</Th>
                  <Th>Quota</Th>
                  <Th>Status</Th>
                  <Th>Created</Th>
                </tr>
              </thead>
              <tbody>
                {mailboxes.data.map((m) => (
                  <tr key={m.id}>
                    <Td className="font-mono text-xs">{m.address}</Td>
                    <Td className="text-xs">{m.quota_mb} MB</Td>
                    <Td><Badge tone="success">{m.status}</Badge></Td>
                    <Td className="text-xs text-[var(--text-muted)]">{new Date(m.created_at).toLocaleDateString()}</Td>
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
