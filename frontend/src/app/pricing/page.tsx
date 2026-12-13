"use client";

import React from "react";
import Link from "next/link";
import { PublicFooter, PublicHeader } from "@/components/layout/public-chrome";
import { Alert, Badge, Button, Card, CardContent } from "@/components/ui/primitives";

const TIERS = [
  {
    name: "Single Server",
    audience: "Independent operators",
    summary: "Control plane + single enrolled Linux node with customer hosting accounts.",
    limits: ["1 enrolled server", "Unlimited websites within host capacity", "Standard RBAC & audit logging"],
  },
  {
    name: "Reseller & Multi-Node",
    audience: "Growing hosting providers",
    summary: "Delegated reseller quotas across multiple regional Linux servers.",
    limits: ["Up to 10 enrolled servers", "Reseller customer allocations", "Automated backups & DNS zones"],
  },
  {
    name: "Commercial Fleet",
    audience: "Enterprise & high-scale hosts",
    summary: "Multi-region infrastructure, signed licensing, and custom SLA integrations.",
    limits: ["Unlimited server capacity", "Custom RBAC roles & MFA enforcement", "Dedicated Prometheus/Grafana telemetry"],
  },
];

export default function PricingPage() {
  return (
    <div className="min-h-screen flex flex-col bg-[var(--surface-canvas)]">
      <PublicHeader />
      <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-16 sm:px-6 space-y-10">
        <div className="max-w-2xl space-y-3">
          <h1 className="text-3xl font-semibold tracking-tight text-[var(--text-primary)]">
            Plan &amp; Licensing Structure
          </h1>
          <p className="text-sm leading-relaxed text-[var(--text-secondary)]">
            Commercial subscription tiers and asymmetric server-limit licensing are modeled for Phase 7 activation.
          </p>
        </div>

        <Alert tone="info" title="Commercial billing integration status">
          Payment gateway checkout (Stripe/webhooks) is scheduled for Phase 7. You can create a free development
          organization today to evaluate the control plane.
        </Alert>

        <div className="grid gap-5 md:grid-cols-3">
          {TIERS.map((tier) => (
            <Card key={tier.name} className="flex flex-col justify-between">
              <CardContent className="space-y-4">
                <div className="space-y-1">
                  <Badge tone="neutral">{tier.audience}</Badge>
                  <h2 className="pt-2 text-lg font-semibold text-[var(--text-primary)]">{tier.name}</h2>
                  <p className="text-sm text-[var(--text-secondary)]">{tier.summary}</p>
                </div>
                <ul className="space-y-2 border-t border-[var(--border-subtle)] pt-4 text-sm text-[var(--text-secondary)]">
                  {tier.limits.map((limit) => (
                    <li key={limit}>• {limit}</li>
                  ))}
                </ul>
              </CardContent>
              <div className="border-t border-[var(--border-subtle)] p-6">
                <Link href="/register">
                  <Button variant="secondary" className="w-full">
                    Start with an Organization
                  </Button>
                </Link>
              </div>
            </Card>
          ))}
        </div>
      </main>
      <PublicFooter />
    </div>
  );
}
