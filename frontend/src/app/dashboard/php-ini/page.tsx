"use client";

import React, { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Sliders } from "lucide-react";
import { useAuth, useToast } from "@/components/providers";
import {
  Alert,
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
} from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import type { WebsiteItem } from "@/types/api";

interface PhpIniData {
  website_id: string;
  primary_domain: string;
  php_version: string;
  directives: {
    memory_limit: string;
    upload_max_filesize: string;
    post_max_size: string;
    max_execution_time: number;
    max_input_time: number;
    max_input_vars: number;
    display_errors: "Off" | "On";
    date_timezone: string;
    session_gc_maxlifetime: number;
  };
  user_ini_preview: string;
  fpm_pool_preview: string;
}

export default function PhpIniPage() {
  const { session, hasPermission } = useAuth();
  const { notify } = useToast();
  const queryClient = useQueryClient();

  const [selectedSiteId, setSelectedSiteId] = useState("");
  const [phpVersion, setPhpVersion] = useState("8.3");
  const [memoryLimit, setMemoryLimit] = useState("256M");
  const [uploadMax, setUploadMax] = useState("64M");
  const [postMax, setPostMax] = useState("64M");
  const [execTime, setExecTime] = useState("60");
  const [inputTime, setInputTime] = useState("60");
  const [inputVars, setInputVars] = useState("3000");
  const [displayErrors, setDisplayErrors] = useState<"Off" | "On">("Off");
  const [timezone, setTimezone] = useState("UTC");
  const [sessionLifetime, setSessionLifetime] = useState("1440");
  const [saving, setSaving] = useState(false);

  const websites = useQuery({
    queryKey: ["hosting-websites", session?.active_organization.id],
    queryFn: () => apiRequest<WebsiteItem[]>("/hosting/websites"),
    enabled: Boolean(session),
  });

  const activeSiteId = selectedSiteId || websites.data?.[0]?.id || "";

  const iniQuery = useQuery({
    queryKey: ["php-ini", activeSiteId],
    queryFn: () => apiRequest<PhpIniData>(`/php-ini/${activeSiteId}`),
    enabled: Boolean(activeSiteId) && hasPermission("hosting:manage"),
  });

  useEffect(() => {
    if (!iniQuery.data) return;
    const d = iniQuery.data.directives;
    setPhpVersion(iniQuery.data.php_version);
    setMemoryLimit(d.memory_limit);
    setUploadMax(d.upload_max_filesize);
    setPostMax(d.post_max_size);
    setExecTime(String(d.max_execution_time));
    setInputTime(String(d.max_input_time));
    setInputVars(String(d.max_input_vars));
    setDisplayErrors(d.display_errors);
    setTimezone(d.date_timezone);
    setSessionLifetime(String(d.session_gc_maxlifetime));
  }, [iniQuery.data]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeSiteId) return;
    setSaving(true);
    try {
      await apiRequest(`/php-ini/${activeSiteId}`, {
        method: "PUT",
        body: JSON.stringify({
          php_version: phpVersion,
          directives: {
            memory_limit: memoryLimit,
            upload_max_filesize: uploadMax,
            post_max_size: postMax,
            max_execution_time: Number(execTime),
            max_input_time: Number(inputTime),
            max_input_vars: Number(inputVars),
            display_errors: displayErrors,
            date_timezone: timezone,
            session_gc_maxlifetime: Number(sessionLifetime),
          },
        }),
      });
      await queryClient.invalidateQueries({ queryKey: ["php-ini", activeSiteId] });
      await queryClient.invalidateQueries({ queryKey: ["hosting-websites"] });
      notify("Saved PHP INI settings and updated .user.ini", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to save PHP INI", "error");
    } finally {
      setSaving(false);
    }
  };

  if (!hasPermission("hosting:manage")) {
    return <Alert tone="warning">Your role does not permit editing PHP INI settings.</Alert>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">MultiPHP INI Editor</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Configure validated per-website PHP directives, write `.user.ini`, and preview PHP-FPM pool settings.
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
          icon={<Sliders className="h-5 w-5" />}
          title="No website provisioned"
          description="Provision a website under Websites & Domains first to configure its PHP INI directives."
        />
      ) : iniQuery.isLoading ? (
        <Skeleton className="h-72 w-full" />
      ) : (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>PHP Directives — {iniQuery.data?.primary_domain}</CardTitle>
              <CardDescription>Writes directly into the sandboxed `public_html/.user.ini`.</CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleSave} className="space-y-4">
                <div className="grid grid-cols-2 gap-3">
                  <Select label="PHP Version" value={phpVersion} onChange={(e) => setPhpVersion(e.target.value)}>
                    <option value="8.4">PHP 8.4</option>
                    <option value="8.3">PHP 8.3</option>
                    <option value="8.2">PHP 8.2</option>
                    <option value="8.1">PHP 8.1</option>
                  </Select>
                  <Select label="display_errors" value={displayErrors} onChange={(e) => setDisplayErrors(e.target.value as "Off" | "On")}>
                    <option value="Off">Off (Recommended)</option>
                    <option value="On">On (Debug)</option>
                  </Select>
                </div>

                <div className="grid grid-cols-3 gap-3">
                  <Input label="memory_limit" value={memoryLimit} onChange={(e) => setMemoryLimit(e.target.value)} required />
                  <Input label="upload_max_filesize" value={uploadMax} onChange={(e) => setUploadMax(e.target.value)} required />
                  <Input label="post_max_size" value={postMax} onChange={(e) => setPostMax(e.target.value)} required />
                </div>

                <div className="grid grid-cols-3 gap-3">
                  <Input label="max_execution_time" type="number" value={execTime} onChange={(e) => setExecTime(e.target.value)} required />
                  <Input label="max_input_time" type="number" value={inputTime} onChange={(e) => setInputTime(e.target.value)} required />
                  <Input label="max_input_vars" type="number" value={inputVars} onChange={(e) => setInputVars(e.target.value)} required />
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <Input label="date.timezone" value={timezone} onChange={(e) => setTimezone(e.target.value)} required />
                  <Input label="session.gc_maxlifetime" type="number" value={sessionLifetime} onChange={(e) => setSessionLifetime(e.target.value)} required />
                </div>

                <Button type="submit" loading={saving}>Save PHP INI</Button>
              </form>
            </CardContent>
          </Card>

          <div className="space-y-6">
            <Card>
              <CardHeader>
                <CardTitle>.user.ini Output</CardTitle>
              </CardHeader>
              <CardContent>
                <pre className="overflow-x-auto rounded-lg bg-[var(--surface-subtle)] p-4 font-mono text-xs">
                  {iniQuery.data?.user_ini_preview}
                </pre>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>PHP-FPM Pool Directives</CardTitle>
              </CardHeader>
              <CardContent>
                <pre className="overflow-x-auto rounded-lg bg-[var(--surface-subtle)] p-4 font-mono text-xs">
                  {iniQuery.data?.fpm_pool_preview}
                </pre>
              </CardContent>
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}
