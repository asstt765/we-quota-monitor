<div align="center">

# WE Quota Monitor

**Local-first bilingual desktop & web dashboard for WE (Telecom Egypt) home internet quota tracking, live bandwidth telemetry, and Huawei VDSL router QoS & device control.**

[![License: MIT](https://img.shields.io/badge/License-MIT-7c3aed.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3b82f6.svg)](https://www.python.org/downloads/)
[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20Linux%20%7C%20macOS-10b981.svg)](#quickstart)
[![Privacy](https://img.shields.io/badge/100%25_Local-DPAPI_Encrypted-0ea5e9.svg)](#security-and-privacy)
[![CI](https://github.com/asstt765/we-quota-monitor/actions/workflows/ci.yml/badge.svg)](https://github.com/asstt765/we-quota-monitor/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/asstt765/we-quota-monitor?color=f59e0b)](https://github.com/asstt765/we-quota-monitor/releases/latest)

**English** | [العربية](README.ar.md)

<br />

<img src="docs/assets/dashboard-dark-ar.png" alt="WE Quota Monitor — Arabic RTL Dark Mode Overview" width="920" />

</div>

---

## Table of Contents

- [Why WE Quota Monitor?](#why-we-quota-monitor)
- [Visual Tour](#visual-tour)
- [Quickstart](#quickstart)
- [Key Capabilities](#key-capabilities)
- [Huawei Router QoS and Device Control](#huawei-router-qos-and-device-control)
- [Architecture](#architecture)
- [Security and Privacy](#security-and-privacy)
- [CLI Reference](#cli-reference)
- [Configuration and Data Paths](#configuration-and-data-paths)
- [Building the Windows Executable](#building-the-windows-executable)
- [Contributing and License](#contributing-and-license)

---

## Why WE Quota Monitor?

Checking remaining home-internet quota or throttling a bandwidth-heavy device usually requires logging into two slow portals (`my.te.eg` and `192.168.1.1`) repeatedly, dealing with expired router sessions, and manually calculating how many gigabytes per day are left until renewal.

**WE Quota Monitor v2.0** unifies both workflows into a fast, `100%` local application with **zero cloud intermediaries** and **ultra-low background memory (`~47 MB` RAM / `0%` idle CPU in tray mode)**:

| Capability | ISP Web Portal | Router Admin Page | **WE Quota Monitor v2.0** |
| :--- | :---: | :---: | :---: |
| **Multi-Bundle Quota & Daily Budget (`GB/day`)** | Partial | No | **Automatic main + add-on sum, days left & daily allowance** |
| **Persistent Encrypted Session (`DPAPI`)** | Manual re-login | Expires every 4 min | **Encrypted local session + automatic router re-auth** |
| **Live PC & Router Bandwidth Sparkline** | No | Basic counters | **Real-time `Mbps`/`KB/s` canvas + 7-day PC vs Line bars** |
| **1-Click `2.4G` / `5G` Wi-Fi Speed Caps** | No | Deep QoS menus | **Dedicated outbound Policer presets (`2`–`15 Mbps` or Unlimited)** |
| **Per-Device Speed Limit, Nickname & MAC Block** | No | Separate pages | **Unified searchable table with custom nicknames & 1-click block** |
| **Smart Threshold Alerts & CSV/JSON Export** | No | No | **`80%` / `90%` / `100%` + daily budget alerts & UTF-8 CSV export** |
| **Bilingual UI (`العربية RTL` / `English LTR`)** | Separate URLs | English only | **Instant 1-click RTL/LTR & Dark/Light toggle (`0px` mobile overflow)** |

---

## Visual Tour

<table>
  <tr>
    <td width="50%" align="center">
      <b>Clean Light Mode — English LTR (<code>Overview</code>)</b><br /><br />
      <img src="docs/assets/dashboard-light-en.png" alt="WE Quota Monitor — Light Mode English Overview" width="440" />
    </td>
    <td width="50%" align="center">
      <b>Huawei Router QoS &amp; Connected Devices (<code>العربية RTL</code>)</b><br /><br />
      <img src="docs/assets/router-devices-ar.png" alt="WE Quota Monitor — Huawei Router and Devices Tab" width="440" />
    </td>
  </tr>
  <tr>
    <td colspan="2" align="center">
      <b>Mobile-First Responsive Layout (<code>390x844</code>, <code>0px</code> Horizontal Overflow)</b><br /><br />
      <img src="docs/assets/mobile-dark-ar.png" alt="WE Quota Monitor — Mobile Responsive Arabic Dark View" width="320" />
    </td>
  </tr>
</table>

---

## Quickstart

### Option A: 10-Second Interactive Demo (No WE Account or Router Needed)

Install from GitHub and launch `--demo --browser` to explore a realistic live simulation (`WE Space Super 250 GB + 20 GB`, animated bandwidth sparkline, and 6 interactive Huawei router devices):

```bash
pip install git+https://github.com/asstt765/we-quota-monitor.git
we-monitor --demo --browser
```

### Option B: Portable Windows Desktop App (Zero Python Required)

1. Download **`WEMonitor-Windows-x64.zip`** from [**GitHub Releases**](https://github.com/asstt765/we-quota-monitor/releases/latest).
2. Verify the archive against `SHA256SUMS.txt` (optional).
3. Extract anywhere and launch **`WEMonitor\WEMonitor.exe`**.

### Option C: Install via `pip` (Windows, Linux, macOS)

**Cross-platform browser & CLI mode (`Windows` / `Linux` / `macOS`):**
```bash
pip install git+https://github.com/asstt765/we-quota-monitor.git
we-monitor --browser
```

**Full Windows native desktop mode (adds `pystray` system tray + `pywebview` native window + `Pillow` icons):**
```bash
pip install "we-quota-monitor[desktop] @ git+https://github.com/asstt765/we-quota-monitor.git"
we-monitor
```

---

## Key Capabilities

- **Official 2026 WE Portal Protocol (`api-my.te.eg`):**
  - Supports Arabic-Indic digits and landline normalization (for example `0223456789` or `034567890`, displayed masked as `02****6789`).
  - Presents official human-interactive CAPTCHAs cleanly inside the UI whenever `requireInteraction=true` — **zero automated CAPTCHA solving or bypass**.
  - Aggregates primary plans and extra add-on bundles automatically, calculating exact remaining gigabytes, renewal date, account balance, VAT-inclusive renewal cost, and dynamic daily allowance (`remaining_gb / days_left`).
  - Includes a **Manual Quota Fallback** modal if the ISP portal is temporarily under maintenance.
- **Live Bandwidth Telemetry & Usage History:**
  - Tracks real-time download/upload throughput (`psutil` network counters) alongside total line consumption.
  - Displays a 7-day PC vs. whole-home line comparison chart and exports full daily history to Excel-ready UTF-8 BOM CSV (`we-monitor --export-csv usage.csv` or 1-click UI download).
- **Split-Process Featherweight Desktop Architecture:**
  - On Windows desktop mode, a tiny `pystray` background daemon hosts the local API and spawns the `pywebview` UI as an on-demand `--ui` child process that exits completely when closed — eliminating persistent WebView2 RAM overhead while monitoring in the background.
- **Anti-Clutter Bilingual & Dual-Theme UX:**
  - Launches in **Arabic (`dir="rtl"`) + WE Dark Purple** by default on first run, with instant header toggles for **English (`dir="ltr"`)** and **Clean Light Mode**.
  - Built strictly with **CSS Logical Properties** (`margin-inline`, `padding-inline`, `inset-inline`, `text-align: start`) and `<bdi dir="ltr">` numeric isolation so units never flip in RTL.

---

## Huawei Router QoS and Device Control

Tested against Telecom Egypt's Huawei VDSL gateways (**`Huawei DN8245V-56`** and **`DG8045`** WE firmware over `https://192.168.1.1`):

1. **Automatic Session Recovery:** Detects firmware `401/403` responses, `<title>Waiting...</title>` interstitials, and `top.location.replace` redirects, transparently re-authenticating without interrupting user actions.
2. **DSL Line Health & Dual-Band Traffic Counters:** Displays downstream/upstream sync rates, SNR margin, attenuation, modulation, and cumulative `2.4G` / `5G` `PacketInfo` gigabyte totals (for example `Home_WiFi_2.4G` and `Home_WiFi_5G`).
3. **Dedicated Hardware QoS Policers (Band & Per-Device):**
   - Allocates a dedicated, non-shared Huawei QoS Policer per rule (`BurstSize = Rate`) so throttling one device or Wi-Fi band never starves unrelated rules.
   - Preserves `outbound` classification direction for Wi-Fi SSID band download caps (`2`, `4`, `5`, `8`, `12`, `15 Mbps`, or `Unlimited`) and per-MAC speed limits.
4. **Custom Device Nicknames & Dual-Band MAC Blacklisting:**
   - Assign friendly persistent labels to devices (such as `Living Room TV` for `AA:BB:CC:11:22:01`) while keeping the original DHCP hostname visible.
   - Block or unblock any device across both `2.4G` and `5G` WLAN MAC blacklists in a single click.

---

## Architecture

```mermaid
flowchart LR
    subgraph UI["Frontend (Zero Inline Blobs)"]
        HTML["dashboard.html + dashboard.css + dashboard.js"]
    end

    subgraph Core["Local Python Runtime (127.0.0.1 Only)"]
        CLI["cli.py / tray.py (Split-Process Controller)"]
        SRV["server.py (ThreadingHTTPServer + Per-Launch CSRF Guard)"]
        TEL["telemetry.py (SpeedMonitor + UsageTracker + Alerts)"]
        WE["we_api.py (WE 2026 Official API Client)"]
        RTR["router_huawei.py (Huawei DN8245V-56 / DG8045 Adapter)"]
        CRY["crypto.py (Windows DPAPI / POSIX 0600 Storage)"]
    end

    UI <-->|"X-Requested-With + X-WE-Token"| SRV
    CLI --> SRV
    SRV --> TEL
    SRV --> WE
    SRV --> RTR
    WE <--> CRY
    RTR <--> CRY
    WE <-->|"HTTPS"| ISP["captcha.te.eg / api-my.te.eg"]
    RTR <-->|"LAN HTTPS"| GW["Huawei Gateway (192.168.1.1)"]
```

For full protocol details, security boundaries, and module responsibilities, read [**docs/architecture.md**](docs/architecture.md).

---

## Security and Privacy

- **Strict Loopback Binding (`127.0.0.1`):** The local dashboard server binds exclusively to `127.0.0.1` by default and never exposes control endpoints to your LAN or the internet.
- **Per-Launch CSRF & Origin Protection:** Every `POST /api/*` request requires a cryptographically random per-launch `X-WE-Token`, `X-Requested-With: WEMonitor`, and loopback `Origin` validation; unauthorized cross-origin browser requests are rejected with `HTTP 403`.
- **DOM XSS Hardening & Zero Inline Scripts:** Frontend assets are served as external static files (`dashboard.css`, `dashboard.js`) and every untrusted string (bundle names, DHCP hostnames, nicknames, MACs, IPs) passes through strict HTML entity escaping (`esc()`).
- **Encryption at Rest (`Windows DPAPI`):** On Windows, `we_session.bin` and `router_session.bin` are encrypted via `CryptProtectData` tied to your Windows user profile (`0600` owner-only file permissions fallback on Linux/macOS).
- **Zero Telemetry & Human-Only CAPTCHA:** No analytics, no third-party servers, and zero automated CAPTCHA bypassing.

See [**SECURITY.md**](SECURITY.md) for vulnerability reporting instructions.

---

## CLI Reference

```bash
# Launch native desktop / system tray mode (falls back to browser if desktop extras are absent)
we-monitor

# Launch interactive demo mode in your default web browser (zero credentials required)
we-monitor --demo --browser

# Start silently in the Windows system tray (ideal for Windows startup)
we-monitor --minimized

# Bind to a fixed localhost port without auto-opening a browser tab
we-monitor --browser --no-open --port 8765

# Use a custom isolated data directory
we-monitor --data-dir ./my-profile --browser

# Export daily PC and line bandwidth history to UTF-8 CSV and exit
we-monitor --export-csv usage_report.csv

# Print version
we-monitor --version
```

---

## Configuration and Data Paths

WE Quota Monitor resolves its runtime state directory in the following priority order:
1. `--data-dir <path>` CLI argument
2. `WE_MONITOR_HOME` environment variable
3. Platform default:
   - **Windows:** `%APPDATA%\WEMonitor`
   - **Linux / macOS:** `~/.config/we-monitor`

| File | Encrypted | Purpose |
| :--- | :---: | :--- |
| `we_session.bin` | **Yes (`DPAPI` / `0600`)** | WE portal session token, cookies, and masked landline metadata |
| `router_session.bin` | **Yes (`DPAPI` / `0600`)** | Local Huawei router URL and admin credentials |
| `we_quota.json` | No | Last fetched quota snapshot for instant offline startup |
| `usage_log.json` | No | Rolling daily PC (`psutil`) and total line GB counters |
| `settings.json` | No | Refresh interval, alert thresholds (`80/90/100%`), `lang`, `theme`, and `device_nicknames` |
| `instance.json` | No | Active loopback URL and per-launch CSRF token for `--ui` child IPC |

---

## Building the Windows Executable

Use [`scripts/build_windows.ps1`](scripts/build_windows.ps1) to build a clean portable Windows x64 archive locally without modifying your system installation:

```powershell
pip install -e ".[desktop,dev]" pyinstaller
powershell -ExecutionPolicy Bypass -File scripts/build_windows.ps1 -BuildOnly
```

Outputs:
- `dist\WEMonitor\WEMonitor.exe` — Standalone `--onedir` windowed executable
- `dist\WEMonitor-Windows-x64.zip` — Ready-to-distribute portable archive

*(Optional)* Pass `-Install` only when you explicitly want to install into `%LOCALAPPDATA%\Programs\WEMonitor` and create Start Menu / Desktop shortcuts.

---

## Contributing and License

Contributions, bug reports, and adapters for additional VDSL/FTTH router models (ZTE, TP-Link, Huawei) are welcome!
- Read [**CONTRIBUTING.md**](CONTRIBUTING.md) for development setup and testing guidelines.
- Review [**CLAUDE.md**](CLAUDE.md) for codebase invariants and [**CODE_OF_CONDUCT.md**](CODE_OF_CONDUCT.md) for community standards.
- Track release history in [**CHANGELOG.md**](CHANGELOG.md).

Released under the [**MIT License**](LICENSE).  
*Disclaimer: WE Quota Monitor is an independent, community-built open-source utility and is not affiliated with, endorsed by, or sponsored by Telecom Egypt (WE) or Huawei.*
