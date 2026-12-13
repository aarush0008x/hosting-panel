"use client";

import React from "react";
import { PublicFooter, PublicHeader } from "@/components/layout/public-chrome";
import { Badge, Card, CardContent } from "@/components/ui/primitives";

const MODULES = [
  {
    phase: "Phase 1 & 1B — Active",
    tone: "success" as const,
    title: "Identity, Multi-Tenancy, RBAC & Audit",
    items: [
      "Argon2id credentials with HttpOnly JWT + refresh-token rotation",
      "Double-submit CSRF protection and TOTP MFA",
      "Organization isolation and five-tier RBAC hierarchy",
      "Immutable audit logging and session revocation",
    ],
  },
  {
    phase: "Phase 2 — Planned",
    tone: "neutral" as const,
    title: "Server Fleet & Multi-Distro Agents",
    items: [
      "Short-lived token agent enrollment and credential rotation",
      "Ubuntu 24.04, Debian 12/13, AlmaLinux 9/10, Rocky Linux 9/10 adapters",
      "Real-time CPU, RAM, disk, and service health telemetry",
      "Strict allowlisted operations without unrestricted shells",
    ],
  },
  {
    phase: "Phase 3–5 — Planned",
    tone: "neutral" as const,
    title: "Websites, Databases, DNS, SSL & Email",
    items: [
      "Nginx vhosts, PHP version management, and sandboxed file manager",
      "MariaDB provisioning, user grants, and backup workflows",
      "DNS zone records, ACME SSL issuance/renewal, and mailbox quotas",
      "Automated retention schedules and verified restores",
    ],
  },
  {
    phase: "Phase 6–8 — Planned",
    tone: "neutral" as const,
    title: "Resellers, Billing & Asymmetric Licensing",
    items: [
      "Customer and reseller quota allocation",
      "Subscriptions, invoices, taxes, and signed webhook verification",
      "Offline-tolerant asymmetric license verification",
      "Prometheus, Grafana, and disaster-recovery runbooks",
    ],
  },
];

export default function FeaturesPage() {
  return (
    <div className="min-h-screen flex flex-col bg-[var(--surface-canvas)]">
      <PublicHeader />
      <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-16 sm:px-6">
        <div className="max-w-2xl space-y-3">
          <h1 className="text-3xl font-semibold tracking-tight text-[var(--text-primary)]">Platform Capabilities</h1>
          <p className="text-sm leading-relaxed text-[var(--text-secondary)]">
            Engineered as a modular monolith with independently deployable Linux server agents. Each phase ships with
            real backend APIs, authorization checks, and automated tests.
          </p>
        </div>

        <div className="mt-10 grid gap-5 sm:grid-cols-2">
          {MODULES.map((mod) => (
            <Card key={mod.title}>
              <CardContent className="space-y-4">
                <Badge tone={mod.tone}>{mod.phase}</Badge>
                <h2 className="text-base font-semibold text-[var(--text-primary)]">{mod.title}</h2>
                <ul className="space-y-2 text-sm text-[var(--text-secondary)]">
                  {mod.items.map((item) => (
                    <li key={item} className="flex items-start gap-2">
                      <span className="mt-1.5 h-1.5 w-1.5 rounded-full bg-[var(--text-muted)] shrink-0" />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              </CardContent>
            </Card>
          ))}
        </div>
      </main>
      <PublicFooter />
    </div>
  );
}
