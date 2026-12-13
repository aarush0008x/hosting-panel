# Changelog

## 0.2.0 — Complete Platform Implementation (Phases 2–8) (2026-12-13)
- **Phase 2**: Added server registration, short-lived enrollment tokens, replay-protected agent heartbeats/job execution, multi-distro `server-agent` adapters (`apt`, `dnf`, `systemd`, `nginx`, `mariadb`, `firewall`, `ssl`), and `/dashboard/servers` + `/dashboard/servers/[id]`.
- **Phase 3**: Added hosting packages, hosting accounts, websites with PHP/Nginx vhost rendering, domains, and sandboxed File Manager (`/dashboard/files`) with strict path-traversal enforcement.
- **Phase 4**: Added database/user provisioning and validated DNS zones/records (`A`, `AAAA`, `CNAME`, `MX`, `TXT`, `NS`, `SRV`) + BIND export (`/dashboard/databases`, `/dashboard/dns`).
- **Phase 5**: Added ACME SSL tracking & PEM X.509 inspector, email mailboxes/forwarders/deliverability checks, and SHA-256 verified `.tar.gz` backups with tar-slip-safe restore (`/dashboard/ssl`, `/dashboard/email`, `/dashboard/backups`).
- **Phase 6 & 7**: Added customer & reseller management with quota enforcement, support desk, billing plans/discounts/subscriptions/invoices/refunds, Stripe HMAC-SHA256 webhook verification, and Ed25519 asymmetric commercial licensing (`/dashboard/customers`, `/dashboard/resellers`, `/dashboard/support`, `/dashboard/billing`, `/dashboard/licensing`).
- **Migrations**: Added `5a3f6fbddccb_phase2_to_8_extensions` (`billing_plans`, `discount_codes`, `refunds`, `license_activations`, `backup_schedules`, `email_forwarders`).

## 0.1.0 — Phase 1 & Phase 1B Foundation (2026-12-13)
- Monorepo scaffold, 33 normalized SQLAlchemy models, Alembic migration `8c02df8338c1`, Argon2id + HttpOnly cookies + CSRF + MFA + RBAC + Next.js App Router dashboard.
