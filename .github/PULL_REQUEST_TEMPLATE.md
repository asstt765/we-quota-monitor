## Summary
Describe what this pull request changes and why.

## Verification Checklist
- [ ] Unit, security, and hygiene tests pass (`python -m unittest discover -s tests -v`)
- [ ] Ruff lint passes with zero warnings (`ruff check src tests scripts/pyinstaller_entry.py`)
- [ ] Security invariants preserved:
  - All `POST /api/*` routes enforce `X-Requested-With: WEMonitor` + `X-WE-Token` CSRF validation
  - All untrusted strings in `dashboard.js` are escaped via `esc()`
  - WE CAPTCHA remains strictly human-entered (no automated solving or bypass)
- [ ] UI changes verified in both **Arabic (`dir="rtl"`, Dark)** and **English (`dir="ltr"`, Light)** with CSS Logical Properties and `0px` horizontal overflow at `1280x850`, `390x844`, and `360x800`
- [ ] Zero PII, hardcoded user paths, `.bin` sessions, or runtime JSON files included
- [ ] Documentation (`README.md`, `README.ar.md`, `CHANGELOG.md`) updated if applicable
