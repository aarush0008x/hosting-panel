# Server Agent Architecture

The independent Linux server agent lives in `server-agent/`.

## Security Principles
1. **No Arbitrary Shell Execution**: The agent never accepts raw shell strings or unrestricted root commands.
2. **Allowlisted Operations Only**: Package and service adapters validate every operation against explicit allowlists (`APPROVED_APT_PACKAGES`, `APPROVED_DNF_PACKAGES`, `APPROVED_SERVICES`).
3. **Authenticated Control-Plane Enrollment (Phase 2)**:
   - Short-lived enrollment token issued by control plane.
   - Server identity verification and credential rotation.
   - Mutually authenticated HTTPS communication and replay protection.

## Directory Layout
```
server-agent/
├── main.py          # Lightweight FastAPI agent service (/health)
├── distro.py        # /etc/os-release parser and compatibility checks
└── adapters/
    ├── base.py      # Common abstract interfaces (Package, Service, WebServer, DB, Firewall, SSL)
    ├── apt/         # Ubuntu 24.04 & Debian 12/13 adapter
    ├── dnf/         # AlmaLinux 9/10 & Rocky Linux 9/10 adapter
    ├── systemd/     # Service control adapter
    ├── nginx/       # Vhost & nginx -t adapter
    ├── mariadb/     # Database engine adapter
    ├── firewall/    # UFW / firewalld adapter
    └── ssl/         # ACME / Certbot adapter
```
