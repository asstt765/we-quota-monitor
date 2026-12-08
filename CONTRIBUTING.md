# Contributing to WE Quota Monitor

Thank you for your interest in contributing to **WE Quota Monitor**! Community contributions — especially adapters for additional VDSL/FTTH router models, accessibility refinements, and packaging improvements — are very welcome.

## Development Setup

```bash
git clone https://github.com/asstt765/we-quota-monitor.git
cd we-quota-monitor
python -m venv .venv

# Linux / macOS:
source .venv/bin/activate
# Windows PowerShell:
# .\.venv\Scripts\Activate.ps1

pip install -e ".[dev]"
```

On Windows, if you also want to test the native `pystray` system tray icon and `pywebview` desktop window:

```bash
pip install -e ".[desktop,dev]"
```

## Running the Interactive Demo

You can develop and test all UI flows without a Telecom Egypt account or Huawei router using `--demo --browser` with an isolated temporary data folder:

```bash
we-monitor --demo --browser --data-dir ./tmp_dev_profile
```

*(Delete `./tmp_dev_profile` when finished — never commit runtime `.json` or `.bin` files.)*

## Running Tests and Linting

All unit, security, link/anchor, and privacy hygiene tests run offline with zero internet access:

```bash
# Run the full test suite
PYTHONPATH=src python -m unittest discover -s tests -v

# Or with pytest
pytest -v

# Run Ruff linter
ruff check src tests scripts/pyinstaller_entry.py
```

## Engineering Guidelines

1. **Test Isolation (`WE_MONITOR_HOME`):** Automated tests and scripts must always set `WE_MONITOR_HOME` (or pass `data_dir=...`) pointing to a `tempfile.TemporaryDirectory()`. Never read or mutate a developer's real `%APPDATA%\WEMonitor` or `~/.config/we-monitor` profile during tests.
2. **Safe Local Builds (`-BuildOnly`):** When testing Windows PyInstaller packaging via [scripts/build_windows.ps1](scripts/build_windows.ps1), always run with `-BuildOnly` (the default) so builds remain strictly inside `build/` and `dist/`.
3. **Loopback Security & XSS Escaping:**
   - Every `POST /api/*` endpoint in `src/we_monitor/server.py` must pass through the `X-Requested-With: WEMonitor` + `X-WE-Token` CSRF guard.
   - Every dynamic string rendered in `src/we_monitor/assets/dashboard.js` must pass through `esc()`.
4. **Human-Only CAPTCHA Policy:** Never add automated CAPTCHA solvers, OCR bypasses, or third-party scraping workarounds. Whenever `requireInteraction=true`, display the official CAPTCHA modal for human entry.
5. **Bilingual RTL/LTR & Mobile-First CSS:**
   - Add translations to both `ar` and `en` dictionaries in `src/we_monitor/assets/dashboard.js`.
   - Use CSS Logical Properties (`margin-inline`, `padding-inline`, `inset-inline`, `border-inline-start`, `text-align: start`) in `src/we_monitor/assets/dashboard.css`.
   - Verify `0px` horizontal overflow across `1280x850`, `390x844`, and `360x800` in both Dark and Light themes.
6. **Zero PII:** Use only synthetic placeholders (`0223456789`, `034567890`, `02****6789`, `Home_WiFi_2.4G`, `AA:BB:CC:11:22:01`) in code, tests, and documentation.

Please also review our [Code of Conduct](CODE_OF_CONDUCT.md) and [Security Policy](SECURITY.md).
