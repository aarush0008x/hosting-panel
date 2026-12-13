"use client";

import React, { useState } from "react";
import Link from "next/link";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { PublicFooter, PublicHeader } from "@/components/layout/public-chrome";
import { Alert, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Input } from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";

const requestSchema = z.object({
  email: z.string().email("Enter a valid email address"),
});

const confirmSchema = z.object({
  token: z.string().min(10, "Enter the reset token"),
  new_password: z
    .string()
    .min(10, "Password must be at least 10 characters")
    .regex(/[A-Z]/, "Include an uppercase letter")
    .regex(/[a-z]/, "Include a lowercase letter")
    .regex(/[0-9]/, "Include a number"),
});

export default function ForgotPasswordPage() {
  const [step, setStep] = useState<"request" | "confirm" | "done">("request");
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [devPreviewToken, setDevPreviewToken] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const reqForm = useForm<z.infer<typeof requestSchema>>({ resolver: zodResolver(requestSchema) });
  const confirmForm = useForm<z.infer<typeof confirmSchema>>({ resolver: zodResolver(confirmSchema) });

  const onRequest = async (values: z.infer<typeof requestSchema>) => {
    setErrorMessage(null);
    try {
      const res = await apiRequest<{ message: string; reset_token_preview?: string | null }>(
        "/auth/password-reset/request",
        {
          method: "POST",
          skipCsrf: true,
          body: JSON.stringify(values),
        },
      );
      setStatusMessage(res.message);
      if (res.reset_token_preview) {
        setDevPreviewToken(res.reset_token_preview);
        confirmForm.setValue("token", res.reset_token_preview);
      }
      setStep("confirm");
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Failed to request reset");
    }
  };

  const onConfirm = async (values: z.infer<typeof confirmSchema>) => {
    setErrorMessage(null);
    try {
      const res = await apiRequest<{ message: string }>("/auth/password-reset/confirm", {
        method: "POST",
        skipCsrf: true,
        body: JSON.stringify(values),
      });
      setStatusMessage(res.message);
      setStep("done");
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Failed to confirm password reset");
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-[var(--surface-canvas)]">
      <PublicHeader />
      <main className="flex flex-1 items-center justify-center px-4 py-16">
        <Card className="w-full max-w-md">
          <CardHeader>
            <CardTitle>Password recovery</CardTitle>
            <CardDescription>Request a single-use reset token and set a new password.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {errorMessage && <Alert tone="danger">{errorMessage}</Alert>}
            {statusMessage && <Alert tone="info">{statusMessage}</Alert>}
            {devPreviewToken && (
              <Alert tone="warning" title="Development token preview">
                Token pre-filled for local testing: <code className="font-mono text-xs">{devPreviewToken}</code>
              </Alert>
            )}

            {step === "request" && (
              <form onSubmit={reqForm.handleSubmit(onRequest)} className="space-y-4" noValidate>
                <Input
                  label="Account email"
                  type="email"
                  placeholder="operator@example.com"
                  error={reqForm.formState.errors.email?.message}
                  {...reqForm.register("email")}
                />
                <Button type="submit" loading={reqForm.formState.isSubmitting} className="w-full">
                  Request reset token
                </Button>
              </form>
            )}

            {step === "confirm" && (
              <form onSubmit={confirmForm.handleSubmit(onConfirm)} className="space-y-4" noValidate>
                <Input
                  label="Reset token"
                  placeholder="Paste reset token"
                  error={confirmForm.formState.errors.token?.message}
                  {...confirmForm.register("token")}
                />
                <Input
                  label="New password"
                  type="password"
                  placeholder="Minimum 10 characters"
                  error={confirmForm.formState.errors.new_password?.message}
                  {...confirmForm.register("new_password")}
                />
                <Button type="submit" loading={confirmForm.formState.isSubmitting} className="w-full">
                  Reset password
                </Button>
              </form>
            )}

            {step === "done" && (
              <Link href="/login">
                <Button className="w-full">Return to sign in</Button>
              </Link>
            )}
          </CardContent>
        </Card>
      </main>
      <PublicFooter />
    </div>
  );
}
