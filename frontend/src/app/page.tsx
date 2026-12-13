"use client";

import React from "react";
import Link from "next/link";
import { ArrowRight, CheckCircle2, Lock, Server, Shield, Terminal } from "lucide-react";
import { useAuth } from "@/components/providers";
import { PublicFooter, PublicHeader } from "@/components/layout/public-chrome";
import { Badge, Button, Card, CardContent } from "@/components/ui/primitives";

const PILLARS = [
  {
    icon: Shield,
    title: "Multi-Tenant Isolation",
    description:
      "Every query and API boundary enforces organization ownership and fine-grained RBAC across owners, administrators, staff, resellers, and customers.",
  },
  {
    icon: Lock,
    title: "Defense-in-Depth Auth",
    description:
      "Argon2id password hashing, HttpOnly cookie sessions, CSRF double-submit protection, TOTP MFA, brute-force lockout, and immutable audit logs.",
  },
  {
    icon: Server,
    title: "Multi-Distribution Agents",
    description:
      "Capability-checked adapters target Ubuntu 24.04 LTS, Debian 12/13, AlmaLinux 9/10, and Rocky Linux 9/10 without arbitrary root shell execution.",
  },
  {
    icon: Terminal,
    title: "Asynchronous Control Plane",
    description:
      "FastAPI API plane backed by PostgreSQL, Redis, and Celery workers separates control decisions from long-running server provisioning tasks.",
  },
];

const TARGETS = [
  "Ubuntu Server 24.04 LTS",
  "Debian 12 & 13",
  "AlmaLinux 9 & 10",
  "Rocky Linux 9 & 10",
];

export default function HomePage() {
  const { brand, isAuthenticated, session } = useAuth();
  const consoleHref = session?.active_organization.role_slug === "customer" ? "/cpanel" : "/whm";

  return (
    <div className="min-h-screen flex flex-col bg-[var(--surface-canvas)]">
      <PublicHeader />
      <main className="flex-1">
        <section className="mx-auto max-w-5xl px-4 py-20 sm:px-6 sm:py-28">
          <div className="max-w-3xl space-y-6">
            <Badge tone="neutral">Phase 1 &amp; 1B Foundation Ready · Configurable Platform</Badge>
            <h1 className="text-3xl font-semibold tracking-tight text-[var(--text-primary)] sm:text-5xl sm:leading-[1.12]">
              A calm, isolated control plane for multi-server Linux hosting.
            </h1>
            <p className="text-base leading-relaxed text-[var(--text-secondary)] sm:text-lg">
              {brand.productName} is an independent hosting management platform engineered with strict tenant
              isolation, verifiable RBAC, and allowlisted server automation.
            </p>
            <div className="flex flex-wrap items-center gap-3 pt-2">
              <Link href={isAuthenticated ? consoleHref : "/register"}>
                <Button size="lg">
                  {isAuthenticated ? "Open Console" : "Create Organization"}
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Button>
              </Link>
              <Link href="/docs">
                <Button variant="secondary" size="lg">
                  Read Architecture Docs
                </Button>
              </Link>
            </div>
          </div>

          <div className="mt-16 grid gap-5 sm:grid-cols-2">
            {PILLARS.map((item) => {
              const Icon = item.icon;
              return (
                <Card key={item.title}>
                  <CardContent className="space-y-2.5">
                    <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-subtle)] text-[var(--text-primary)]">
                      <Icon className="h-4 w-4" aria-hidden="true" />
                    </div>
                    <h2 className="text-base font-semibold text-[var(--text-primary)]">{item.title}</h2>
                    <p className="text-sm leading-relaxed text-[var(--text-secondary)]">{item.description}</p>
                  </CardContent>
                </Card>
              );
            })}
          </div>

          <div className="mt-12 rounded-2xl border border-[var(--border-subtle)] bg-[var(--surface-elevated)] p-6 sm:p-8">
            <div className="flex flex-col gap-6 sm:flex-row sm:items-center sm:justify-between">
              <div className="space-y-1">
                <h2 className="text-base font-semibold text-[var(--text-primary)]">
                  Target Linux Compatibility Matrix
                </h2>
                <p className="text-sm text-[var(--text-secondary)]">
                  Package and service adapters are isolated behind explicit distribution capability checks.
                </p>
              </div>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                {TARGETS.map((target) => (
                  <div key={target} className="flex items-center gap-2 text-sm text-[var(--text-primary)]">
                    <CheckCircle2 className="h-4 w-4 text-emerald-600 dark:text-emerald-400 shrink-0" aria-hidden="true" />
                    <span>{target}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>
      </main>
      <PublicFooter />
    </div>
  );
}
