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
import { apiRequest } from "@/lib/api";
import type { AuthActionResponse } from "@/types/api";

const registerSchema = z.object({
  full_name: z.string().min(2, "Full name must be at least 2 characters"),
  organization_name: z.string().min(2, "Organization name must be at least 2 characters"),
  email: z.string().email("Enter a valid email address"),
  password: z
    .string()
    .min(10, "Password must be at least 10 characters")
    .regex(/[A-Z]/, "Include at least one uppercase letter")
    .regex(/[a-z]/, "Include at least one lowercase letter")
    .regex(/[0-9]/, "Include at least one number"),
});

type RegisterFormValues = z.infer<typeof registerSchema>;

export default function RegisterPage() {
  const router = useRouter();
  const { brand, refreshAuth } = useAuth();
  const { notify } = useToast();
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<RegisterFormValues>({
    resolver: zodResolver(registerSchema),
  });

  const onSubmit = async (values: RegisterFormValues) => {
    setServerError(null);
    try {
      const res = await apiRequest<AuthActionResponse>("/auth/register", {
        method: "POST",
        skipCsrf: true,
        body: JSON.stringify(values),
      });
      await refreshAuth();
      notify("Organization created and signed in", "success");
      if (res.verification_token_preview) {
        router.push(`/dashboard?verifyToken=${encodeURIComponent(res.verification_token_preview)}`);
      } else {
        router.push("/dashboard");
      }
    } catch (err) {
      setServerError(err instanceof Error ? err.message : "Registration failed");
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-[var(--surface-canvas)]">
      <PublicHeader />
      <main className="flex flex-1 items-center justify-center px-4 py-16">
        <Card className="w-full max-w-md">
          <CardHeader>
            <CardTitle>Create your {brand.productName} account</CardTitle>
            <CardDescription>Provision an isolated organization workspace in seconds.</CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
              {serverError && <Alert tone="danger">{serverError}</Alert>}
              <Input
                label="Full name"
                placeholder="Alex Morgan"
                error={errors.full_name?.message}
                {...register("full_name")}
              />
              <Input
                label="Organization name"
                placeholder="Northwind Hosting"
                error={errors.organization_name?.message}
                {...register("organization_name")}
              />
              <Input
                label="Email address"
                type="email"
                autoComplete="email"
                placeholder="alex@example.com"
                error={errors.email?.message}
                {...register("email")}
              />
              <Input
                label="Password"
                type="password"
                autoComplete="new-password"
                placeholder="Minimum 10 characters"
                hint="Use uppercase, lowercase, and at least one number."
                error={errors.password?.message}
                {...register("password")}
              />
              <Button type="submit" loading={isSubmitting} className="w-full">
                Create account
              </Button>
            </form>
            <p className="mt-6 text-center text-xs text-[var(--text-secondary)]">
              Already have an account?{" "}
              <Link href="/login" className="font-medium text-[var(--text-primary)] underline underline-offset-4">
                Sign in
              </Link>
            </p>
          </CardContent>
        </Card>
      </main>
      <PublicFooter />
    </div>
  );
}
