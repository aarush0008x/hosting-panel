"use client";

import React from "react";
import { useAuth } from "@/components/providers";
import { PublicFooter, PublicHeader } from "@/components/layout/public-chrome";
import { Card, CardContent } from "@/components/ui/primitives";

export default function LegalPage() {
  const { brand } = useAuth();
  return (
    <div className="min-h-screen flex flex-col bg-[var(--surface-canvas)]">
      <PublicHeader />
      <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-16 sm:px-6 space-y-6">
        <h1 className="text-3xl font-semibold tracking-tight text-[var(--text-primary)]">Terms &amp; Privacy</h1>
        <Card>
          <CardContent className="space-y-4 text-sm leading-relaxed text-[var(--text-secondary)]">
            <h2 className="text-base font-semibold text-[var(--text-primary)]">1. Service Governance</h2>
            <p>
              {brand.productName} provides multi-tenant hosting infrastructure management. Account administrators are
              responsible for activity performed within their organization boundaries and maintaining accurate contact
              information.
            </p>
            <h2 className="text-base font-semibold text-[var(--text-primary)]">2. Security &amp; Data Handling</h2>
            <p>
              Credentials are hashed with Argon2id. Authentication tokens are issued via HttpOnly cookies and tracked in
              revocable database sessions. Administrative and security actions are recorded in organization-scoped audit
              logs.
            </p>
            <h2 className="text-base font-semibold text-[var(--text-primary)]">3. Contact</h2>
            <p>For privacy or security inquiries, contact {brand.supportEmail}.</p>
          </CardContent>
        </Card>
      </main>
      <PublicFooter />
    </div>
  );
}
