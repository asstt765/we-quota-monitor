"""PyInstaller standalone entrypoint for WE Quota Monitor."""

from __future__ import annotations

from we_monitor.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
