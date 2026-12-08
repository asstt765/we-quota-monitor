"""Configuration paths, persistent settings, device nicknames, and Windows autostart helpers."""

from __future__ import annotations

import contextlib
import json
import os
import re
import sys
import threading
from pathlib import Path
from typing import Any

if sys.platform == "win32":
    import winreg
else:
    winreg = None  # type: ignore[assignment]

RUN_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_REG_NAME = "WEMonitor"

MAC_RE = re.compile(r"^([0-9A-F]{2}:){5}[0-9A-F]{2}$")

DEFAULT_SETTINGS: dict[str, Any] = {
    "auto_refresh_enabled": True,
    "auto_refresh_minutes": 8,
    "minimize_to_tray": True,
    "alert_thresholds": [80, 90, 100],
    "daily_budget_alert": True,
    "theme": "dark",
    "lang": "ar",
}

_SETTINGS_LOCK = threading.RLock()


def get_data_dir(override: str | Path | None = None) -> Path:
    """Resolve and create the application data directory.

    Precedence:
    1. Explicit `override` path
    2. `WE_MONITOR_HOME` environment variable
    3. `%APPDATA%\\WEMonitor` on Windows, else `~/.config/we-monitor`
    """
    if override is not None and str(override).strip():
        target = Path(override).expanduser().resolve()
    elif os.environ.get("WE_MONITOR_HOME", "").strip():
        target = Path(os.environ["WE_MONITOR_HOME"]).expanduser().resolve()
    elif sys.platform == "win32":
        appdata = os.environ.get("APPDATA")
        base = Path(appdata) if appdata else (Path.home() / "AppData" / "Roaming")
        target = base / "WEMonitor"
    else:
        target = Path.home() / ".config" / "we-monitor"

    target.mkdir(parents=True, exist_ok=True)
    return target


def get_assets_dir() -> Path:
    """Resolve static frontend assets directory in both standard Python and PyInstaller bundles."""
    pkg_assets = Path(__file__).resolve().parent / "assets"
    if pkg_assets.is_dir():
        return pkg_assets
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        bundled = Path(meipass) / "we_monitor" / "assets"
        if bundled.is_dir():
            return bundled
        flat = Path(meipass) / "assets"
        if flat.is_dir():
            return flat
    return pkg_assets


def data_paths(data_dir: str | Path | None = None) -> dict[str, Path]:
    """Return canonical file paths inside the active data directory."""
    base = get_data_dir(data_dir)
    return {
        "base": base,
        "session": base / "we_session.bin",
        "router": base / "router_session.bin",
        "quota": base / "we_quota.json",
        "usage": base / "usage_log.json",
        "settings": base / "settings.json",
        "instance": base / "instance.json",
        "port": base / "port.txt",
        "error_log": base / "error.log",
    }


def _read_raw_settings_unlocked(settings_file: Path) -> dict[str, Any]:
    if not settings_file.exists():
        return {}
    try:
        data = json.loads(settings_file.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _write_raw_settings_unlocked(settings_file: Path, payload: dict[str, Any]) -> None:
    settings_file.parent.mkdir(parents=True, exist_ok=True)
    tmp = settings_file.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, settings_file)


def _normalize_thresholds(val: Any) -> list[int]:
    if not isinstance(val, list):
        return list(DEFAULT_SETTINGS["alert_thresholds"])
    cleaned: set[int] = set()
    for item in val:
        with contextlib.suppress(TypeError, ValueError):
            num = int(item)
            if 1 <= num <= 100:
                cleaned.add(num)
    return sorted(cleaned)


def _normalize_nicknames(raw: Any) -> dict[str, str]:
    if not isinstance(raw, dict):
        return {}
    out: dict[str, str] = {}
    for k, v in raw.items():
        mac = str(k or "").strip().upper()
        nick = str(v or "").strip()[:48]
        if MAC_RE.fullmatch(mac) and nick:
            out[mac] = nick
    return out


def load_settings(data_dir: str | Path | None = None) -> dict[str, Any]:
    """Load user settings merged with `DEFAULT_SETTINGS` and `device_nicknames`."""
    settings_file = data_paths(data_dir)["settings"]
    with _SETTINGS_LOCK:
        raw = _read_raw_settings_unlocked(settings_file)

    if "auto_sync_enabled" in raw and "auto_refresh_enabled" not in raw:
        raw["auto_refresh_enabled"] = raw["auto_sync_enabled"]

    merged: dict[str, Any] = {
        "auto_refresh_enabled": bool(raw.get("auto_refresh_enabled", DEFAULT_SETTINGS["auto_refresh_enabled"])),
        "auto_refresh_minutes": DEFAULT_SETTINGS["auto_refresh_minutes"],
        "minimize_to_tray": bool(raw.get("minimize_to_tray", DEFAULT_SETTINGS["minimize_to_tray"])),
        "alert_thresholds": (
            _normalize_thresholds(raw["alert_thresholds"])
            if "alert_thresholds" in raw
            else list(DEFAULT_SETTINGS["alert_thresholds"])
        ),
        "daily_budget_alert": bool(raw.get("daily_budget_alert", DEFAULT_SETTINGS["daily_budget_alert"])),
        "theme": raw.get("theme") if raw.get("theme") in ("dark", "light") else DEFAULT_SETTINGS["theme"],
        "lang": raw.get("lang") if raw.get("lang") in ("ar", "en") else DEFAULT_SETTINGS["lang"],
        "device_nicknames": _normalize_nicknames(raw.get("device_nicknames")),
        "autostart": is_autostart_enabled(),
    }
    with contextlib.suppress(TypeError, ValueError):
        merged["auto_refresh_minutes"] = max(3, min(int(raw.get("auto_refresh_minutes", 8)), 120))
    return merged


def save_settings(
    patch: dict[str, Any],
    data_dir: str | Path | None = None,
    *,
    allow_registry: bool = True,
) -> dict[str, Any]:
    """Persist partial settings updates atomically and return the updated settings dictionary."""
    settings_file = data_paths(data_dir)["settings"]
    is_custom_home = data_dir is not None or bool(os.environ.get("WE_MONITOR_HOME", "").strip())

    if "autostart" in patch and allow_registry and not is_custom_home:
        set_autostart(bool(patch["autostart"]))

    with _SETTINGS_LOCK:
        cur = load_settings(data_dir)
        for bool_key in ("auto_refresh_enabled", "minimize_to_tray", "daily_budget_alert"):
            if bool_key in patch:
                cur[bool_key] = bool(patch[bool_key])

        if "auto_refresh_minutes" in patch:
            with contextlib.suppress(TypeError, ValueError):
                cur["auto_refresh_minutes"] = max(3, min(int(patch["auto_refresh_minutes"]), 120))

        if "alert_thresholds" in patch and isinstance(patch["alert_thresholds"], list):
            cur["alert_thresholds"] = _normalize_thresholds(patch["alert_thresholds"])
        else:
            thresholds_set = set(cur["alert_thresholds"])
            changed = False
            for t in (80, 90, 100):
                key = f"alert_{t}"
                if key in patch:
                    changed = True
                    if patch[key]:
                        thresholds_set.add(t)
                    else:
                        thresholds_set.discard(t)
            if changed:
                cur["alert_thresholds"] = sorted(thresholds_set)

        if "theme" in patch and patch["theme"] in ("dark", "light"):
            cur["theme"] = patch["theme"]

        if "lang" in patch and patch["lang"] in ("ar", "en"):
            cur["lang"] = patch["lang"]

        if "device_nicknames" in patch and isinstance(patch["device_nicknames"], dict):
            cur["device_nicknames"] = _normalize_nicknames(patch["device_nicknames"])

        to_store = {k: cur[k] for k in (*DEFAULT_SETTINGS.keys(), "device_nicknames")}
        _write_raw_settings_unlocked(settings_file, to_store)

    cur["autostart"] = (
        bool(patch["autostart"])
        if ("autostart" in patch and (not allow_registry or is_custom_home))
        else is_autostart_enabled()
    )
    return cur


def get_device_nicknames(data_dir: str | Path | None = None) -> dict[str, str]:
    """Return uppercase MAC -> nickname mapping from persistent settings."""
    return dict(load_settings(data_dir).get("device_nicknames") or {})


def set_device_nickname(mac: str, nickname: str, data_dir: str | Path | None = None) -> dict[str, str]:
    """Set or clear a persistent nickname for a device MAC address."""
    clean_mac = (mac or "").strip().upper()
    if not MAC_RE.fullmatch(clean_mac):
        raise ValueError("Invalid MAC address format")
    clean_nick = (nickname or "").strip()[:48]
    settings_file = data_paths(data_dir)["settings"]

    with _SETTINGS_LOCK:
        cur = load_settings(data_dir)
        nicknames = dict(cur.get("device_nicknames") or {})
        if clean_nick:
            nicknames[clean_mac] = clean_nick
        else:
            nicknames.pop(clean_mac, None)
        cur["device_nicknames"] = nicknames
        to_store = {k: cur[k] for k in (*DEFAULT_SETTINGS.keys(), "device_nicknames")}
        _write_raw_settings_unlocked(settings_file, to_store)
    return nicknames


def _autostart_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --minimized'
    py = Path(sys.executable)
    pyw = py.with_name("pythonw.exe")
    exe = pyw if pyw.exists() else py
    return f'"{exe}" -m we_monitor --minimized'


def is_autostart_enabled() -> bool:
    """Return True if WE Monitor is registered in Windows HKCU Run."""
    if sys.platform != "win32" or winreg is None:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_REG_PATH, 0, winreg.KEY_READ) as k:
            val, _ = winreg.QueryValueEx(k, RUN_REG_NAME)
            return bool(val)
    except OSError:
        return False


def set_autostart(enabled: bool) -> None:
    """Enable or disable Windows startup registration under HKCU Run."""
    if sys.platform != "win32" or winreg is None:
        return
    with (
        contextlib.suppress(OSError),
        winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_REG_PATH, 0, winreg.KEY_SET_VALUE) as k,
    ):
        if enabled:
            winreg.SetValueEx(k, RUN_REG_NAME, 0, winreg.REG_SZ, _autostart_command())
        else:
            with contextlib.suppress(FileNotFoundError):
                winreg.DeleteValue(k, RUN_REG_NAME)
