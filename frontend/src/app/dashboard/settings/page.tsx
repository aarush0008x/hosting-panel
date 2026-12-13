"use client";

import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { Shield, Trash2 } from "lucide-react";
import { useAuth, useTheme, useToast } from "@/components/providers";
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
  Table,
  Td,
  Th,
} from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import type { SessionItem } from "@/types/api";

const profileSchema = z.object({
  full_name: z.string().min(2, "Full name must be at least 2 characters"),
});

const passwordSchema = z.object({
  current_password: z.string().min(1, "Enter current password"),
  new_password: z
    .string()
    .min(10, "Minimum 10 characters")
    .regex(/[A-Z]/, "Include an uppercase letter")
    .regex(/[a-z]/, "Include a lowercase letter")
    .regex(/[0-9]/, "Include a number"),
});

export default function SettingsPage() {
  const { session, refreshAuth } = useAuth();
  const { theme, setTheme } = useTheme();
  const { notify } = useToast();
  const queryClient = useQueryClient();

  const [mfaSetup, setMfaSetup] = useState<{ secret: string; otpauth_uri: string } | null>(null);
  const [mfaCode, setMfaCode] = useState("");
  const [disablePassword, setDisablePassword] = useState("");
  const [disableCode, setDisableCode] = useState("");

  const sessionsQuery = useQuery({
    queryKey: ["auth-sessions"],
    queryFn: () => apiRequest<SessionItem[]>("/auth/sessions"),
    enabled: Boolean(session),
  });

  const profileForm = useForm<z.infer<typeof profileSchema>>({
    resolver: zodResolver(profileSchema),
    values: { full_name: session?.user.full_name ?? "" },
  });

  const passwordForm = useForm<z.infer<typeof passwordSchema>>({
    resolver: zodResolver(passwordSchema),
  });

  const onSaveProfile = async (values: z.infer<typeof profileSchema>) => {
    try {
      await apiRequest("/users/me", { method: "PATCH", body: JSON.stringify(values) });
      await refreshAuth();
      notify("Profile updated", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to update profile", "error");
    }
  };

  const onChangePassword = async (values: z.infer<typeof passwordSchema>) => {
    try {
      await apiRequest("/users/me/change-password", { method: "POST", body: JSON.stringify(values) });
      passwordForm.reset();
      await queryClient.invalidateQueries({ queryKey: ["auth-sessions"] });
      notify("Password updated and other sessions revoked", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to change password", "error");
    }
  };

  const handleStartMfa = async () => {
    try {
      const res = await apiRequest<{ secret: string; otpauth_uri: string }>("/auth/mfa/setup", { method: "POST" });
      setMfaSetup(res);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Could not initialize MFA setup", "error");
    }
  };

  const handleEnableMfa = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/auth/mfa/enable", { method: "POST", body: JSON.stringify({ totp_code: mfaCode }) });
      setMfaSetup(null);
      setMfaCode("");
      await refreshAuth();
      notify("MFA enabled", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Invalid TOTP code", "error");
    }
  };

  const handleDisableMfa = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/auth/mfa/disable", {
        method: "POST",
        body: JSON.stringify({ password: disablePassword, totp_code: disableCode }),
      });
      setDisablePassword("");
      setDisableCode("");
      await refreshAuth();
      notify("MFA disabled", "info");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Unable to disable MFA", "error");
    }
  };

  const handleRevokeSession = async (sessionId: string) => {
    try {
      await apiRequest(`/auth/sessions/${sessionId}`, { method: "DELETE" });
      await queryClient.invalidateQueries({ queryKey: ["auth-sessions"] });
      notify("Session revoked", "info");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Unable to revoke session", "error");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">Account &amp; Security</h1>
        <p className="text-sm text-[var(--text-secondary)]">
          Manage your profile, password, multi-factor authentication, active sessions, and appearance.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Profile</CardTitle>
            <CardDescription>{session?.user.email}</CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={profileForm.handleSubmit(onSaveProfile)} className="space-y-4">
              <Input
                label="Full name"
                error={profileForm.formState.errors.full_name?.message}
                {...profileForm.register("full_name")}
              />
              <Button type="submit" loading={profileForm.formState.isSubmitting}>
                Save Profile
              </Button>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Appearance</CardTitle>
            <CardDescription>Choose light or dark surfaces across the control plane.</CardDescription>
          </CardHeader>
          <CardContent className="flex items-center gap-3">
            <Button variant={theme === "light" ? "primary" : "secondary"} onClick={() => setTheme("light")}>
              Light Theme
            </Button>
            <Button variant={theme === "dark" ? "primary" : "secondary"} onClick={() => setTheme("dark")}>
              Dark Theme
            </Button>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Change Password</CardTitle>
            <CardDescription>Updating your password revokes all other active sessions.</CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={passwordForm.handleSubmit(onChangePassword)} className="space-y-4">
              <Input
                label="Current password"
                type="password"
                error={passwordForm.formState.errors.current_password?.message}
                {...passwordForm.register("current_password")}
              />
              <Input
                label="New password"
                type="password"
                error={passwordForm.formState.errors.new_password?.message}
                {...passwordForm.register("new_password")}
              />
              <Button type="submit" loading={passwordForm.formState.isSubmitting}>
                Update Password
              </Button>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <CardTitle>Multi-Factor Authentication (TOTP)</CardTitle>
              <Badge tone={session?.user.mfa_enabled ? "success" : "neutral"}>
                {session?.user.mfa_enabled ? "Enabled" : "Disabled"}
              </Badge>
            </div>
            <CardDescription>Protect sign-ins with time-based one-time passwords.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {!session?.user.mfa_enabled ? (
              mfaSetup ? (
                <form onSubmit={handleEnableMfa} className="space-y-4">
                  <Alert tone="info" title="Configure authenticator app">
                    Add this secret key manually:{" "}
                    <code className="font-mono text-xs break-all">{mfaSetup.secret}</code>
                  </Alert>
                  <Input
                    label="6-digit verification code"
                    value={mfaCode}
                    onChange={(e) => setMfaCode(e.target.value)}
                    placeholder="123456"
                    required
                  />
                  <Button type="submit">Verify &amp; Enable MFA</Button>
                </form>
              ) : (
                <Button variant="secondary" onClick={handleStartMfa}>
                  <Shield className="h-4 w-4" aria-hidden="true" />
                  Set up TOTP MFA
                </Button>
              )
            ) : (
              <form onSubmit={handleDisableMfa} className="space-y-3">
                <Input
                  label="Current password"
                  type="password"
                  value={disablePassword}
                  onChange={(e) => setDisablePassword(e.target.value)}
                  required
                />
                <Input
                  label="Current 6-digit TOTP code"
                  value={disableCode}
                  onChange={(e) => setDisableCode(e.target.value)}
                  required
                />
                <Button type="submit" variant="danger">
                  Disable MFA
                </Button>
              </form>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Active &amp; Recent Sessions</CardTitle>
          <CardDescription>Database-backed refresh sessions bound to your account.</CardDescription>
        </CardHeader>
        <CardContent>
          {sessionsQuery.isLoading ? (
            <Skeleton className="h-32 w-full" />
          ) : (
            <Table>
              <thead>
                <tr>
                  <Th>Session</Th>
                  <Th>IP Address</Th>
                  <Th>Status</Th>
                  <Th>Last Active</Th>
                  <Th className="text-right">Action</Th>
                </tr>
              </thead>
              <tbody>
                {(sessionsQuery.data ?? []).map((sess) => (
                  <tr key={sess.id}>
                    <Td className="font-mono text-xs">
                      {sess.id.slice(0, 8)}… {sess.is_current && <Badge tone="info">Current</Badge>}
                    </Td>
                    <Td className="font-mono text-xs text-[var(--text-secondary)]">{sess.ip_address ?? "—"}</Td>
                    <Td>
                      <Badge tone={sess.revoked_at ? "danger" : "success"}>
                        {sess.revoked_at ? "Revoked" : "Active"}
                      </Badge>
                    </Td>
                    <Td className="text-xs text-[var(--text-muted)]">
                      {sess.last_used_at ? new Date(sess.last_used_at).toLocaleString() : "—"}
                    </Td>
                    <Td className="text-right">
                      {!sess.revoked_at && !sess.is_current && (
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => handleRevokeSession(sess.id)}
                          aria-label="Revoke session"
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
    </div>
  );
}
