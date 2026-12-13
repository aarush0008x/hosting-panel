# Running the Control Plane 24/7 on a Phone

## 1. Feasibility: Android vs iOS, and Control Plane vs Hosting Node
- **iOS (iPhone / iPad)**: Not viable for 24/7 server hosting. iOS suspends background daemons and restricts listening server processes.
- **Android (via Termux)**: **Viable for running the Control Plane 24/7** (`FastAPI` backend + `Next.js` frontend + `SQLite` or `PostgreSQL` + `Redis`) for home-lab, learning, or managing external Linux servers.
- **Important architectural distinction**:
  - An unrooted Android phone **cannot** natively act as a full multi-tenant Linux web hosting node (`systemd`, `nginx` on ports 80/443, `postfix`/`dovecot`, `ufw`/`firewalld`, `certbot`) because Android uses Bionic/Binder instead of `systemd` and blocks privileged ports `< 1024`.
  - **Recommended setup**: Run the **Control Plane** on your Android phone 24/7, and enroll real Linux VPS/servers (Ubuntu 24.04, Debian 12/13, AlmaLinux 9/10, Rocky Linux 9/10) when Phase 2 `server-agent` is enabled.

---

## 2. Android Hardware, Battery & OS Prerequisites
1. **Use a dedicated Android phone** (ideally 4 GB+ RAM, 32 GB+ storage, Android 10+).
2. **Prevent Android from killing Termux**:
   - **Settings -> Apps -> Termux -> Battery -> Unrestricted** (disable battery optimization).
   - Enable the same for **Termux:Boot** if you want auto-start on reboot.
   - Lock Termux in the recent apps switcher if your OEM (Xiaomi/OnePlus/Samsung) aggressively kills background apps.
3. **24/7 Power & Thermal Safety**:
   - Keep the phone in a cool, ventilated place (never under a pillow or enclosed case).
   - If your phone supports **charging limit / bypass charging** (e.g. 80% cap in Samsung/Asus/Pixel or rooted charge limiter), enable it to avoid Li-ion battery swelling over months of continuous charging.

---

## 3. Step-by-Step Termux Installation
Install **Termux** (and optionally **Termux:Boot**) from **F-Droid** (do **not** use the outdated Google Play Store build).

Inside Termux:
```bash
pkg update -y && pkg install -y git
git clone <your-repo-url> ~/hosting-panel
cd ~/hosting-panel
bash scripts/termux-install.sh
```

Create your Platform Owner account:
```bash
cd ~/hosting-panel/backend
source .venv/bin/activate
python -m app.cli create-owner --email you@example.com --name "Platform Owner"
```

Start the Control Plane 24/7:
```bash
cd ~/hosting-panel
bash scripts/termux-start.sh
```

---

## 4. Networking: LAN vs Public 24/7 Access (Bypassing CGNAT Safely)

### Option A — Local Wi-Fi / LAN Only
1. Check your phone's Wi-Fi IP (`ip addr show wlan0` or `ifconfig`).
2. In `.env`, ensure:
   ```env
   COOKIE_SECURE=false
   BACKEND_CORS_ORIGINS=["http://localhost:3000","http://192.168.1.50:3000"]
   ```
   *(Replace `192.168.1.50` with your phone's LAN IP. `COOKIE_SECURE=false` is required on plain HTTP LAN URLs; browsers reject `Secure` cookies over non-HTTPS non-localhost URLs.)*
3. Access from any device on your Wi-Fi at `http://<phone-lan-ip>:3000`.

### Option B — Private Remote Access (Tailscale)
- Install Tailscale on the phone and your laptop/other devices.
- Visit `http://<phone-tailscale-ip>:3000` (or enable Tailscale Serve for HTTPS).

### Option C — Public HTTPS Domain 24/7 (Cloudflare Tunnel — No Port Forwarding Needed)
Mobile data and most home ISPs use CGNAT and block incoming port 80/443. A **Cloudflare Tunnel** (`cloudflared`) makes an outbound encrypted connection from your phone to Cloudflare and serves your panel over HTTPS:
1. Install `cloudflared` in Termux (`pkg install cloudflared`) and authenticate a tunnel pointing `https://panel.yourdomain.com` -> `http://127.0.0.1:3000`.
2. Update `.env` for HTTPS production cookies:
   ```env
   APP_ENV=production
   COOKIE_SECURE=true
   COOKIE_SAMESITE=lax
   BACKEND_CORS_ORIGINS=["https://panel.yourdomain.com"]
   FRONTEND_URL=https://panel.yourdomain.com
   ```
3. Restart the panel (`bash scripts/termux-stop.sh && bash scripts/termux-start.sh`) and run `cloudflared tunnel run <tunnel-name>` inside a `tmux` session (`panel-tunnel`).

---

## 5. Auto-Start on Phone Reboot (Termux:Boot)
Create `~/.termux/boot/start-hosting-panel.sh`:
```bash
#!/data/data/com.termux/files/usr/bin/sh
termux-wake-lock
bash ~/hosting-panel/scripts/termux-start.sh
```
Make it executable:
```bash
chmod +x ~/.termux/boot/start-hosting-panel.sh
```

---

## 6. Using Termux PostgreSQL Instead of SQLite (Optional)
In `scripts/termux-install.sh`, PostgreSQL is initialized automatically. To use PostgreSQL instead of SQLite:
1. Create a user and database after starting PostgreSQL:
   ```bash
   pg_ctl -D "$PREFIX/var/lib/postgresql" start
   createuser -s panel_user
   createdb -O panel_user hosting_panel
   ```
2. Update `DATABASE_URL` in `.env`:
   ```env
   DATABASE_URL=postgresql+psycopg://panel_user@127.0.0.1:5432/hosting_panel
   ```
3. Run `alembic upgrade head && python -m app.cli seed` inside `backend/`.
