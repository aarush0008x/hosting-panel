"use client";

import React from "react";
import { PublicFooter, PublicHeader } from "@/components/layout/public-chrome";
import { Card, CardContent } from "@/components/ui/primitives";

const SECTIONS = [
  {
    title: "Control Plane Architecture",
    body: "The frontend uses Next.js App Router and communicates with a FastAPI REST API over same-origin HttpOnly cookies. Persistent state is stored in PostgreSQL via SQLAlchemy 2.x and Alembic migrations, while Redis and Celery handle rate limiting and asynchronous jobs.",
  },
  {
    title: "Multi-Tenant Security Model",
    body: "Every user belongs to one or more organizations via organization_members. Access tokens embed the active organization_id and session_id, and every backend query validates both organization membership and role permissions.",
  },
  {
    title: "Server Agent & Linux Support",
    body: "Servers run an independent Python agent exposing only explicitly allowlisted operations through distribution-specific adapters (apt for Ubuntu 24.04 and Debian 12/13; dnf for AlmaLinux 9/10 and Rocky Linux 9/10).",
  },
  {
    title: "API & OpenAPI Reference",
    body: "Interactive OpenAPI documentation is served by the FastAPI backend at /api/v1/docs and /api/v1/openapi.json. All state-changing browser requests require a matching X-CSRF-Token header.",
  },
];

export default function DocsPage() {
  return (
    <div className="min-h-screen flex flex-col bg-[var(--surface-canvas)]">
      <PublicHeader />
      <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-16 sm:px-6 space-y-8">
        <div className="space-y-2">
          <h1 className="text-3xl font-semibold tracking-tight text-[var(--text-primary)]">Documentation</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Architectural overview and operational standards. Full markdown reference files live in the repository root.
          </p>
        </div>

        <div className="space-y-4">
          {SECTIONS.map((sec) => (
            <Card key={sec.title}>
              <CardContent className="space-y-2">
                <h2 className="text-base font-semibold text-[var(--text-primary)]">{sec.title}</h2>
                <p className="text-sm leading-relaxed text-[var(--text-secondary)]">{sec.body}</p>
              </CardContent>
            </Card>
          ))}
        </div>
      </main>
      <PublicFooter />
    </div>
  );
}
