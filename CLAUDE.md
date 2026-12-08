# CLAUDE.md — Project Guide for AI Agents & Contributors

This repository implements **WE Quota Monitor** (`we-quota-monitor` v2.0.0), a local-first bilingual (`العربية RTL` / `English LTR`) desktop and web dashboard for Telecom Egypt (WE) home-internet quota monitoring, bandwidth telemetry, and Huawei VDSL router QoS/device management.

## Repository Map

- `src/we_monitor/__init__.py` & `__main__.py` — Package version (`2.0.0`) and `python -m we_monitor` entrypoint.
- `src/we_monitor/config.py` — Data directory resolution (`--data-dir` -> `WE_MONITOR_HOME` -> `%APPDATA%\WEMonitor` or `~/.config/we-monitor`), PyInstaller `_MEIPASS` asset lookup, settings defaults, and `device_nicknames` persistence.
- `src/we_monitor/crypto.py` — Windows DPAPI (`CryptProtectData`) encrypted JSON session storage with POSIX `0600` atomic fallback (`sys.platform == "win32"` guarded).
- `src/we_monitor/we_api.py` — Official 2026 WE portal client (`captcha.te.eg` + `api-my.te.eg`) with human-entered CAPTCHA flow (`requireInteraction=true`), Arabic-Indic landline normalization, and multi-bundle aggregation.
- `src/we_monitor/router_huawei.py` — Huawei `DN8245V-56` / `DG8045` LAN HTTPS client: automatic session-expiry recovery, DSL metrics, `2.4G`/`5G` `PacketInfo` counters, dedicated non-shared QoS Policers (preserving `outbound` direction for band speed caps), custom nicknames, and dual-band MAC blacklisting.
- `src/we_monitor/telemetry.py` — `SpeedMonitor`, `UsageTracker`, `QuotaStore`, bilingual threshold alerts (`80%`, `90%`, `100%`, daily budget), and UTF-8 BOM CSV / JSON usage exporters.
- `src/we_monitor/demo.py` — Zero-network interactive simulation (`--demo`) for showcases and deterministic UI testing.
- `src/we_monitor/icon_gen.py` — Procedural WE-purple icon generator (`Pillow` with minimal `1x1` PNG fallback).
- `src/we_monitor/server.py` — `ThreadingHTTPServer` bound to `127.0.0.1` with per-launch `X-WE-Token` + `X-Requested-With: WEMonitor` CSRF enforcement on all `POST /api/*` routes.
- `src/we_monitor/tray.py` & `cli.py` — `we-monitor` CLI and split-process desktop controller (`pystray` daemon + on-demand `--ui` `pywebview` child).
- `src/we_monitor/assets/` — Externalized frontend (`dashboard.html`, `dashboard.css`, `dashboard.js`).
- `scripts/pyinstaller_entry.py` & `scripts/build_windows.ps1` — Portable Windows `--onedir` build pipeline (`-BuildOnly` default).
- `tests/test_we_monitor.py` — Offline `unittest` suite covering parsers, DPAPI/POSIX crypto, QoS direction, CSRF `403` enforcement, CLI exports, documentation links/anchors, and zero-PII hygiene.

## Strict Engineering Invariants

1. **Isolate Runtime State in Tests:** Always point `WE_MONITOR_HOME` (or `data_dir`) to a temporary directory during tests, benchmarks, and UI captures. Never touch a user's live `%APPDATA%\WEMonitor`, `%LOCALAPPDATA%\Programs\WEMonitor`, or running `WEMonitor.exe` processes.
2. **Default Build Is Strictly Local (`-BuildOnly`):** Running [scripts/build_windows.ps1](scripts/build_windows.ps1) without `-Install` must only write inside `build/` and `dist/`.
3. **Cross-Platform Import Safety:** Guard all Windows-only modules (`ctypes.windll`, `ctypes.wintypes`, `winreg`, `pywebview`) behind `sys.platform == "win32"` or lazy imports so Linux and macOS runs pass cleanly.
4. **CSRF & XSS Enforcement:** Never add a `POST /api/*` handler outside the CSRF validator, and never interpolate unescaped strings into `innerHTML` without `esc()`.
5. **Human-Only CAPTCHA:** Never introduce automated CAPTCHA solving, OCR, or anti-bot bypass mechanisms.
6. **Logical CSS & Mobile Viewport Zero-Overflow:** Use CSS Logical Properties (`margin-inline`, `padding-inline`, `inset-inline`, `text-align: start`) and maintain `scrollWidth <= innerWidth` across `1280x850`, `390x844`, and `360x800` in both RTL (`ar`) and LTR (`en`).

## Verification Commands

```bash
# Lint Python sources and PyInstaller entrypoint
ruff check src tests scripts/pyinstaller_entry.py

# Run unit, security, link/anchor, and privacy hygiene suite
PYTHONPATH=src python -m unittest discover -s tests -v

# Launch zero-network interactive demo server
PYTHONPATH=src python -m we_monitor --demo --browser
```
