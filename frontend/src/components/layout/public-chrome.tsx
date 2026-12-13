"use client";

import React from "react";
import Link from "next/link";
import { Layers, Moon, Sun } from "lucide-react";
import { useAuth, useTheme } from "@/components/providers";
import { Button } from "@/components/ui/primitives";

export function BrandMark() {
  const { brand } = useAuth();
  return (
    <Link href="/" className="inline-flex items-center gap-2.5 text-[var(--text-primary)]">
      <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-elevated)]">
        <Layers className="h-4 w-4" aria-hidden="true" />
      </span>
      <span className="text-sm font-semibold tracking-tight">{brand.productName}</span>
    </Link>
  );
}

export function PublicHeader() {
  const { isAuthenticated, isLoading, session } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const consoleHref = session?.active_organization.role_slug === "customer" ? "/cpanel" : "/whm";

  return (
    <header className="sticky top-0 z-40 border-b border-[var(--border-subtle)] bg-[var(--surface-canvas)]/90 backdrop-blur-sm">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
        <div className="flex items-center gap-8">
          <BrandMark />
          <nav className="hidden md:flex items-center gap-6 text-sm text-[var(--text-secondary)]">
            <Link href="/features" className="hover:text-[var(--text-primary)] transition-colors">
              Features
            </Link>
            <Link href="/pricing" className="hover:text-[var(--text-primary)] transition-colors">
              Pricing
            </Link>
            <Link href="/docs" className="hover:text-[var(--text-primary)] transition-colors">
              Documentation
            </Link>
          </nav>
        </div>
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={toggleTheme}
            aria-label="Toggle color theme"
            className="flex h-9 w-9 items-center justify-center rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-elevated)] text-[var(--text-secondary)] hover:text-[var(--text-primary)] cursor-pointer"
          >
            {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>
          {!isLoading && isAuthenticated ? (
            <Link href={consoleHref}>
              <Button size="sm">Open Console</Button>
            </Link>
          ) : (
            <>
              <Link href="/login">
                <Button variant="ghost" size="sm">
                  Sign in
                </Button>
              </Link>
              <Link href="/register">
                <Button size="sm">Create account</Button>
              </Link>
            </>
          )}
        </div>
      </div>
    </header>
  );
}

export function PublicFooter() {
  const { brand } = useAuth();
  return (
    <footer className="border-t border-[var(--border-subtle)] bg-[var(--surface-canvas)]">
      <div className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-10 sm:flex-row sm:items-center sm:justify-between sm:px-6">
        <div className="space-y-1">
          <p className="text-sm font-medium text-[var(--text-primary)]">{brand.productName}</p>
          <p className="text-xs text-[var(--text-muted)]">
            {brand.tagline} · v{brand.version}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-6 text-xs text-[var(--text-secondary)]">
          <Link href="/features" className="hover:text-[var(--text-primary)]">
            Features
          </Link>
          <Link href="/pricing" className="hover:text-[var(--text-primary)]">
            Pricing
          </Link>
          <Link href="/docs" className="hover:text-[var(--text-primary)]">
            Documentation
          </Link>
          <Link href="/legal" className="hover:text-[var(--text-primary)]">
            Terms &amp; Privacy
          </Link>
        </div>
      </div>
    </footer>
  );
}
