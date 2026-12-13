"use client";

import React from "react";
import { KeyRound } from "lucide-react";
import { useAuth } from "@/components/providers";
import { Alert, Badge, Card, CardContent, EmptyState } from "@/components/ui/primitives";

export default function LicensingPage() {
  const { hasPermission } = useAuth();
  if (!hasPermission("licensing:manage")) {
    return <Alert tone="warning">Platform Owner authorization is required to manage commercial licenses.</Alert>;
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">Commercial Licensing</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Asymmetric signed licenses, server entitlements, activation history, and revocation.
          </p>
        </div>
        <Badge tone="neutral">Phase 7 Licensing Engine</Badge>
      </div>
      <Card>
        <CardContent>
          <EmptyState
            icon={<KeyRound className="h-5 w-5" />}
            title="Licensing Server Ready for Phase 7"
            description="Private signing keys remain strictly on the licensing server; customer panels verify entitlements using public keys with bounded grace periods."
          />
        </CardContent>
      </Card>
    </div>
  );
}
