# Supported Linux Systems & Compatibility Matrix

The Server Agent detects the host distribution via `/etc/os-release` (`server-agent/distro.py`) and selects the appropriate package/service adapters.

| Distribution | Versions | Package Adapter | Service Manager | Status |
| --- | --- | --- | --- | --- |
| Ubuntu Server | 24.04 LTS | `apt` | `systemd` | Target (Phase 2) |
| Debian | 12, 13 | `apt` | `systemd` | Target (Phase 2) |
| AlmaLinux | 9, 10 | `dnf` | `systemd` | Target (Phase 2) |
| Rocky Linux | 9, 10 | `dnf` | `systemd` | Target (Phase 2) |

## Control Plane Development Environment
- **Production / CI Target**: Python 3.12+ with PostgreSQL 16 and Redis 7 (via `docker-compose.yml` or Linux hosts).
- **Local Verification Tested On**: Windows with Python 3.15.2 (SQLite dev/test fallback) and Node.js 24.22.1.
