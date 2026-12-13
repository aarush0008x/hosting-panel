"use client";

import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Network, Plus, Trash2 } from "lucide-react";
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
import type { DnsRecordItem, DnsZoneItem } from "@/types/api";

export default function DnsPage() {
  const { session, hasPermission } = useAuth();
  const { notify } = useToast();
  const queryClient = useQueryClient();

  const [zoneName, setZoneName] = useState("");
  const [selectedZoneId, setSelectedZoneId] = useState("");
  const [recordType, setRecordType] = useState("A");
  const [name, setName] = useState("@");
  const [content, setContent] = useState("");
  const [ttl, setTtl] = useState("3600");
  const [priority, setPriority] = useState("");

  const zones = useQuery({
    queryKey: ["dns-zones", session?.active_organization.id],
    queryFn: () => apiRequest<DnsZoneItem[]>("/dns/zones"),
    enabled: Boolean(session) && hasPermission("dns:manage"),
  });

  const activeZoneId = selectedZoneId || zones.data?.[0]?.id || "";

  const records = useQuery({
    queryKey: ["dns-records", activeZoneId],
    queryFn: () => apiRequest<DnsRecordItem[]>(`/dns/zones/${activeZoneId}/records`),
    enabled: Boolean(activeZoneId),
  });

  const handleCreateZone = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const z = await apiRequest<DnsZoneItem>("/dns/zones", { method: "POST", body: JSON.stringify({ zone_name: zoneName }) });
      setZoneName("");
      setSelectedZoneId(z.id);
      await queryClient.invalidateQueries({ queryKey: ["dns-zones"] });
      notify("DNS zone created", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to create DNS zone", "error");
    }
  };

  const handleCreateRecord = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeZoneId) return;
    try {
      await apiRequest(`/dns/zones/${activeZoneId}/records`, {
        method: "POST",
        body: JSON.stringify({
          record_type: recordType,
          name,
          content,
          ttl: Number(ttl),
          priority: priority ? Number(priority) : null,
        }),
      });
      setContent("");
      await queryClient.invalidateQueries({ queryKey: ["dns-records", activeZoneId] });
      notify("DNS record added", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Record validation failed", "error");
    }
  };

  const handleDeleteRecord = async (recordId: string) => {
    try {
      await apiRequest(`/dns/zones/${activeZoneId}/records/${recordId}`, { method: "DELETE" });
      await queryClient.invalidateQueries({ queryKey: ["dns-records", activeZoneId] });
      notify("DNS record deleted", "info");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to delete record", "error");
    }
  };

  if (!hasPermission("dns:manage")) {
    return <Alert tone="warning">Your role does not permit DNS management.</Alert>;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">DNS Management</h1>
        <p className="text-sm text-[var(--text-secondary)]">
          Manage authoritative zones and validated A, AAAA, CNAME, MX, TXT, NS, and SRV records.
        </p>
      </div>

      <Card>
        <CardHeader><CardTitle>Create DNS Zone</CardTitle></CardHeader>
        <CardContent>
          <form onSubmit={handleCreateZone} className="flex flex-col gap-3 sm:flex-row sm:items-end max-w-lg">
            <div className="flex-1">
              <Input label="Zone domain" placeholder="example.org" value={zoneName} onChange={(e) => setZoneName(e.target.value)} required />
            </div>
            <Button type="submit"><Plus className="h-4 w-4" /> Create Zone</Button>
          </form>
        </CardContent>
      </Card>

      {zones.isLoading ? (
        <Skeleton className="h-48 w-full" />
      ) : !zones.data?.length ? (
        <EmptyState icon={<Network className="h-5 w-5" />} title="No DNS zones yet" description="Create a DNS zone above to manage records." />
      ) : (
        <Card>
          <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-center gap-3">
              <Select value={activeZoneId} onChange={(e) => setSelectedZoneId(e.target.value)} aria-label="Active DNS Zone">
                {zones.data.map((z) => (
                  <option key={z.id} value={z.id}>{z.zone_name} (SOA {z.serial})</option>
                ))}
              </Select>
              <a href={`/api/v1/dns/zones/${activeZoneId}/export`} target="_blank" rel="noreferrer">
                <Button variant="secondary" size="sm">Export BIND</Button>
              </a>
            </div>
          </CardHeader>
          <CardContent className="space-y-6">
            <form onSubmit={handleCreateRecord} className="grid gap-3 md:grid-cols-6 items-end">
              <Select label="Type" value={recordType} onChange={(e) => setRecordType(e.target.value)}>
                {["A", "AAAA", "CNAME", "MX", "TXT", "NS", "SRV"].map((t) => (
                  <option key={t} value={t}>{t}</option>
                ))}
              </Select>
              <Input label="Name" value={name} onChange={(e) => setName(e.target.value)} required />
              <div className="md:col-span-2">
                <Input label="Content" placeholder="203.0.113.10" value={content} onChange={(e) => setContent(e.target.value)} required />
              </div>
              <Input label="TTL" type="number" value={ttl} onChange={(e) => setTtl(e.target.value)} required />
              <div className="flex gap-2">
                {(recordType === "MX" || recordType === "SRV") && (
                  <Input label="Priority" type="number" value={priority} onChange={(e) => setPriority(e.target.value)} required />
                )}
                <Button type="submit" className="w-full">Add</Button>
              </div>
            </form>

            {records.isLoading ? (
              <Skeleton className="h-32 w-full" />
            ) : (
              <Table>
                <thead>
                  <tr>
                    <Th>Type</Th>
                    <Th>Name</Th>
                    <Th>Content</Th>
                    <Th>TTL</Th>
                    <Th>Priority</Th>
                    <Th className="text-right">Action</Th>
                  </tr>
                </thead>
                <tbody>
                  {(records.data ?? []).map((r) => (
                    <tr key={r.id}>
                      <Td><Badge tone="info">{r.record_type}</Badge></Td>
                      <Td className="font-mono text-xs">{r.name}</Td>
                      <Td className="font-mono text-xs break-all">{r.content}</Td>
                      <Td className="text-xs">{r.ttl}</Td>
                      <Td className="text-xs">{r.priority ?? "—"}</Td>
                      <Td className="text-right">
                        <Button variant="ghost" size="sm" onClick={() => handleDeleteRecord(r.id)}>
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
      )}
    </div>
  );
}
