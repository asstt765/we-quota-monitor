# Changelog

All notable changes to **WE Quota Monitor** are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [2.0.0] - 2026-12-08

### Added
- **Modular Python Package (`src/we_monitor/`):** Restructured into clean, typed, cross-platform modules (`config`, `crypto`, `we_api`, `router_huawei`, `telemetry`, `demo`, `icon_gen`, `server`, `tray`, `cli`) installable via `pip` (`we-monitor` CLI entrypoint).
- **Interactive Zero-Network Demo Mode (`--demo`):** Instant live showcase (`we-monitor --demo --browser`) simulating a `WE Space Super 250 GB + 20 GB` multi-bundle account, real-time animated speed history, 7-day usage chart, and an interactive Huawei `DN8245V-56` router with 6 controllable devices.
- **Bilingual UI (`العربية RTL` & `English LTR`) + Dual Theme (`WE Dark Purple` & `Clean Light Mode`):** Default Arabic RTL Dark Mode on first launch with 1-click header toggles, persistent preferences, `<bdi dir="ltr">` numeric formatting, and pure CSS Logical Properties (`0px` horizontal overflow from `1280x850` down to `360x800`).
- **Anti-Clutter 3-Tab Dashboard:** Dedicated `Overview`, `Router & Devices`, and `Settings & Alerts` tabs with externalized static assets (`dashboard.html`, `dashboard.css`, `dashboard.js`).
- **Smart Quota & Daily Budget Alerts:** Configurable bilingual warning banners at `80%`, `90%`, and `100%` quota consumption plus daily allowance (`GB/day`) overrun detection.
- **Custom Router Device Nicknames:** Persistent friendly labels per MAC address (`POST /api/router/device_nickname`) displayed alongside original DHCP hostnames.
- **Usage History CSV & JSON Export:** 1-click UTF-8 BOM CSV export from the dashboard (`/api/export/usage?format=csv`) and headless CLI export (`we-monitor --export-csv <file>`).
- **Portable Windows Build & Multi-OS CI/CD:** Safe `-BuildOnly` PyInstaller packaging ([scripts/build_windows.ps1](scripts/build_windows.ps1)), GitHub Actions CI across Ubuntu, macOS, and Windows (`Python 3.10–3.12`), and automated GitHub Releases with `SHA256SUMS.txt`.

### Security
- **Loopback CSRF Protection:** Enforced `X-Requested-With: WEMonitor`, per-launch cryptographic `X-WE-Token`, and loopback `Origin` checks on all `POST /api/*` routes (`HTTP 403` on mismatch).
- **DOM XSS Hardening:** Escaped all untrusted ISP bundle and router device strings via `esc()` before rendering.
- **Cross-Platform Credential Storage:** Guarded Windows `ctypes.windll` DPAPI calls behind `sys.platform == "win32"` with atomic `0600` POSIX fallback, fixing Linux and macOS imports.

### Fixed
- **Huawei Router Wi-Fi Band Download QoS Direction:** Fixed `_submit_class_locked` in `router_huawei.py` so `rule.get("direction")` is preserved rather than hardcoded to `"inbound"`, enabling accurate `"outbound"` SSID band download speed caps on `Huawei DN8245V-56` and `DG8045` gateways.
- **PyInstaller Windowed Stdio Guard:** Guarded `sys.stdout` and `sys.stderr` when `None` under `--windowed` builds while preserving piped CLI `--version` output.
