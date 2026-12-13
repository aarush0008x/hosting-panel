"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { PublicFooter, PublicHeader } from "@/components/layout/public-chrome";
import { useAuth, useToast } from "@/components/providers";
import { Alert, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Input } from "@/components/ui/primitives";
import { ApiError, apiRequest } from "@/lib/api";
import type { AuthActionResponse } from "@/types/api";

const loginSchema = z.object({
  email: z.string().email("Enter a valid email address"),
  password: z.string().min(1, "Password is required"),
  totp_code: z.string().optional(),
});

type LoginFormValues = z.infer<typeof loginSchema>;

export default function LoginPage() {
  const router = useRouter();
  const { brand, refreshAuth } = useAuth();
  const { notify } = useToast();
  const [mfaRequired, setMfaRequired] = useState(false);
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
  });

  const onSubmit = async (values: LoginFormValues) => {
    setServerError(null);
    try {
      const res = await apiRequest<AuthActionResponse>("/auth/login", {
        method: "POST",
        skipCsrf: true,
        body: JSON.stringify({
          email: values.email,
          password: values.password,
          totp_code: values.totp_code?.trim() || undefined,
        }),
      });
      await refreshAuth();
      notify("Signed in successfully", "success");
      router.push(res.active_organization.role_slug === "customer" ? "/cpanel" : "/whm");
    } catch (err) {
      if (err instanceof ApiError && err.code === "mfa_required") {
        setMfaRequired(true);
        setServerError("Enter the 6-digit verification code from your authenticator app.");
        return;
      }
      setServerError(err instanceof Error ? err.message : "Unable to sign in");
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-[var(--surface-canvas)]">
      <PublicHeader />
      <main className="flex flex-1 items-center justify-center px-4 py-16">
        <Card className="w-full max-w-md">
          <CardHeader>
            <CardTitle>Sign in to {brand.productName}</CardTitle>
            <CardDescription>Access your organization console and infrastructure tools.</CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
              {serverError && <Alert tone={mfaRequired ? "info" : "danger"}>{serverError}</Alert>}
              <Input
                label="Email address"
                type="email"
                autoComplete="email"
                placeholder="operator@example.com"
                error={errors.email?.message}
                {...register("email")}
              />
              <Input
                label="Password"
                type="password"
                autoComplete="current-password"
                placeholder="Enter your password"
                error={errors.password?.message}
                {...register("password")}
              />
              {mfaRequired && (
                <Input
                  label="Authenticator code"
                  type="text"
                  inputMode="numeric"
                  maxLength={6}
                  placeholder="123456"
                  error={errors.totp_code?.message}
                  {...register("totp_code")}
                />
              )}
              <div className="flex items-center justify-end">
                <Link href="/forgot-password" className="text-xs text-[var(--text-secondary)] hover:text-[var(--text-primary)]">
                  Forgot password?
                </Link>
              </div>
              <Button type="submit" loading={isSubmitting} className="w-full">
                {mfaRequired ? "Verify and sign in" : "Sign in"}
              </Button>
            </form>
            <p className="mt-6 text-center text-xs text-[var(--text-secondary)]">
              Need an organization account?{" "}
              <Link href="/register" className="font-medium text-[var(--text-primary)] underline underline-offset-4">
                Create one
              </Link>
            </p>
          </CardContent>
        </Card>
      </main>
      <PublicFooter />
    </div>
  );
}
