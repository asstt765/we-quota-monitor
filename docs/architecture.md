# WE Quota Monitor Architecture

WE Quota Monitor v2.0 is designed around five engineering principles:

1. **100% Local-First Privacy:** Direct HTTPS communication from the user's machine to official ISP endpoints and the local LAN gateway (`192.168.1.1`) — zero cloud proxies, zero telemetry.
2. **Split-Process Featherweight Desktop Runtime:** Background monitoring runs in a lean Python daemon (`~47 MB` RAM, `0%` idle CPU), spawning the WebView window only while the user is actively viewing the dashboard.
3. **Defense-in-Depth Loopback Security:** Per-launch cryptographic CSRF tokens, custom request headers, loopback Origin validation, externalized static assets, and strict DOM escaping prevent cross-site abuse against `127.0.0.1`.
4. **Deterministic Hardware QoS Mapping:** Router bandwidth limits allocate dedicated, unshared Huawei QoS Policers with preserved `inbound`/`outbound` traffic direction.
5. **Bilingual Logical-CSS UI (`0px` Overflow):** Pure CSS Logical Properties allow seamless runtime switching between Arabic (`dir="rtl"`) and English (`dir="ltr"`) across desktop (`1280x850`) and mobile (`390x844` / `360x800`) viewports.

---

## 1. Module Topology

All source code lives under `src/we_monitor/`:

- **`config.py`** — Cross-platform data path resolution (`--data-dir` -> `WE_MONITOR_HOME` -> `%APPDATA%\WEMonitor` on Windows or `~/.config/we-monitor` on Linux/macOS), PyInstaller `_MEIPASS` asset lookup, JSON settings persistence, Windows `HKCU\...\Run` autostart helper (guarded behind `sys.platform == "win32"`), and persistent `device_nicknames` storage.
- **`crypto.py`** — Cross-platform encrypted JSON storage (`save_encrypted_json`, `load_encrypted_json`). Uses Windows Data Protection API (`CryptProtectData` / `CryptUnprotectData` via `ctypes.windll.crypt32`) on `win32`, with atomic `0600` permissioned storage fallback on POSIX platforms so modules import cleanly everywhere.
- **`we_api.py`** — Client for Telecom Egypt's 2026 customer portal (`captcha.te.eg` + `api-my.te.eg`). Handles Arabic-Indic landline normalization, human-entered CAPTCHA flow (`requireInteraction=true`), session token renewal, `queryBalance`, `getSubscribedOfferings`, and multi-bundle `queryFreeUnit` aggregation (`total_gb`, `used_gb`, `remaining_gb`, `days_left`, `daily_allowance`, `renewal_egp`).
- **`router_huawei.py`** — LAN HTTPS adapter for Huawei VDSL gateways (`DN8245V-56` and `DG8045` WE firmware). Parses `getuserdevinfo.asp` connected clients, `wlaninfo.asp` `PacketInfo` `2.4G`/`5G` byte counters, DSL line sync/SNR metrics, WLAN MAC blacklists, and hardware QoS Classification + Policer trees.
- **`telemetry.py`** — `psutil` real-time speed sampler (`SpeedMonitor`), rolling daily PC & line usage store (`UsageTracker`), cached quota store (`QuotaStore`), bilingual threshold alert evaluator (`evaluate_alerts` for `80%`, `90%`, `100%`, and daily budget overrun), and UTF-8 BOM CSV / JSON usage exporters.
- **`demo.py`** — Zero-network deterministic simulation (`DemoWeClient`, `DemoRouterClient`, `DemoTelemetry`) powering `we-monitor --demo` for instant evaluation, automated UI testing, and screenshot verification.
- **`icon_gen.py`** — Procedural WE-purple rounded-square icon generator (`PNG` + multi-size Windows `ICO` via `Pillow`, with a minimal valid `1x1` PNG fallback when `Pillow` is not installed).
- **`server.py`** — Multi-threaded loopback HTTP server (`ThreadingHTTPServer` bound to `127.0.0.1`), serving externalized static assets (`dashboard.html`, `dashboard.css`, `dashboard.js`, `icon.png`) and JSON REST endpoints guarded by CSRF middleware.
- **`tray.py` & `cli.py`** — Command-line entrypoint (`we-monitor`) and split-process desktop supervisor (`pystray` tray icon + on-demand `--ui <url>` `pywebview` child process).

---

## 2. Split-Process Desktop Lifecycle

Traditional embedded-browser desktop apps (Electron or single-process WebView2 wrappers) keep a `180–350 MB` browser engine resident in RAM 24/7 even when minimized to the system tray.

WE Quota Monitor eliminates that overhead on Windows:

```mermaid
sequenceDiagram
    participant User
    participant Daemon as Main Process (pystray + HTTP Server)
    participant UI as Child Process (we-monitor --ui <url>)

    User->>Daemon: Launch WEMonitor.exe
    Daemon->>Daemon: Bind 127.0.0.1:<ephemeral_port> & write instance.json
    Daemon->>UI: Spawn child process (--ui http://127.0.0.1:<port>)
    UI->>Daemon: GET / (renders dashboard in native pywebview window)
    User->>UI: Close window (minimize_to_tray = true)
    UI->>Daemon: POST /api/ui_closed (with X-WE-Token from instance.json)
    UI-->>UI: Child process exits (frees 100% of WebView2 RAM)
    Note over Daemon: Continues quota & speed monitoring at ~47 MB RAM / 0% CPU
    User->>Daemon: Click system tray icon ("Open Dashboard")
    Daemon->>UI: Respawn fresh --ui child window in <400ms
```

If a user launches `WEMonitor.exe` a second time while the tray daemon is already active, `cli.py` reads `instance.json`, sends an authenticated wake signal (`GET /api/show`) to the existing instance, and exits cleanly without port conflicts.

---

## 3. Loopback HTTP Security Model

Even local `127.0.0.1` servers must defend against **Drive-By Localhost CSRF** (where a malicious website visited in the user's browser attempts to send `fetch("http://127.0.0.1:<port>/api/router/device_block", {method: "POST"})`).

`server.py` enforces three layered checks on **every `POST /api/*` endpoint**:

1. **Custom Header Requirement (`X-Requested-With: WEMonitor`):** Forces browsers to execute a CORS preflight `OPTIONS` request before any cross-origin `POST`. Because `server.py` never grants cross-origin `Access-Control-Allow-Origin` headers, the browser blocks the request before sending it.
2. **Per-Launch Cryptographic Token (`X-WE-Token`):** Generated via `secrets.token_urlsafe(32)` on startup and injected into `<meta name="we-csrf-token" content="...">` on `GET /`. Requests missing a constant-time match (`hmac.compare_digest`) receive `HTTP 403`.
3. **Origin Hostname Validation:** Whenever an `Origin` header is present, its parsed hostname must be strictly `127.0.0.1` or `localhost`.

On the frontend (`src/we_monitor/assets/dashboard.js`), all dynamic strings returned by the ISP API or router DHCP table (subscriber names, bundle titles, device hostnames, user nicknames, IPs, MACs) are sanitized through `esc()` before DOM insertion.

---

## 4. Huawei VDSL Router Protocol & QoS Policer Design

Huawei's carrier VDSL web firmware (`DN8245V-56` / `DG8045`) presents three quirks that `router_huawei.py` handles deterministically:

1. **Silent Session Expiry (`240s` idle timeout):** Expired requests sometimes return `HTTP 200` containing `<title>Waiting...</title>`, `var pageName = '/'`, or `top.location.replace(...)` instead of `HTTP 401/403`. `_is_auth_expired()` inspects both HTTP status codes and response bodies, transparently re-authenticating with `Connection: close` and retrying the operation once under a thread lock.
2. **Dedicated Non-Shared QoS Policers:** Sharing a single QoS Policer across multiple Classification rules causes all throttled devices to compete for one combined bandwidth bucket. `HuaweiRouterClient` allocates an independent Policer (`CommittedRate = kbps`, `BurstSize = Rate`) per rule and garbage-collects orphaned Policers when a speed cap is reset to `0` (`Unlimited`).
3. **Traffic Direction Preservation (`inbound` vs `outbound`):** In Huawei's LAN-side QoS model:
   - **Per-device upload/classification rules** and **SSID band download throttling** require distinct `X_HW_Dircetion` (`inbound` vs `outbound`).
   - `_submit_class_locked()` preserves `rule.get("direction") or "inbound"`, while `set_band_speed()` explicitly sets `"direction": "outbound"` so Wi-Fi `2.4G` / `5G` band caps throttle downstream client download bandwidth accurately.

---

## 5. Related Documentation

- User Quickstart & CLI Guide: [../README.md](../README.md) ([العربية](../README.ar.md))
- Security Policy: [../SECURITY.md](../SECURITY.md)
- Contributor Setup: [../CONTRIBUTING.md](../CONTRIBUTING.md)
- Portable Windows Build Script: [../scripts/build_windows.ps1](../scripts/build_windows.ps1)
