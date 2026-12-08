"""Live NIC speed monitor, 60-day usage ledger, quota store, smart alerts, and CSV/JSON export."""

from __future__ import annotations

import contextlib
import json
import os
import threading
import time
from collections.abc import Callable, Iterable
from datetime import datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any

import psutil

from we_monitor.config import data_paths, load_settings

if TYPE_CHECKING:
    from we_monitor.we_api import WeClient

_IGNORED_NICS = ("loopback", "pseudo", "teredo", "isatap", "bluetooth", "npcap")


def _read_physical_net() -> tuple[int, int, str]:
    per = psutil.net_io_counters(pernic=True)
    best_name, best_bytes = "", -1
    total_r = total_s = 0
    for name, counters in per.items():
        low = name.lower()
        if any(bad in low for bad in _IGNORED_NICS):
            continue
        tot = counters.bytes_recv + counters.bytes_sent
        if tot > 0:
            total_r += counters.bytes_recv
            total_s += counters.bytes_sent
            if tot > best_bytes:
                best_bytes, best_name = tot, name
    if total_r == 0 and total_s == 0:
        fallback = psutil.net_io_counters()
        if fallback is None:
            return 0, 0, "Network"
        return fallback.bytes_recv, fallback.bytes_sent, "Network"
    return total_r, total_s, best_name or "Network"


def evaluate_alerts(
    quota_rec: dict[str, Any] | None,
    today_line_gb: float | None,
    settings: dict[str, Any] | None = None,
) -> list[dict[str, str]]:
    """Evaluate bilingual quota threshold and daily budget alerts."""
    if not quota_rec:
        return []

    cfg = settings or {}
    total = float(quota_rec.get("total") or 0.0)
    used = float(quota_rec.get("used") or 0.0)
    remain = float(quota_rec.get("remain") or max(total - used, 0.0))
    raw_pct = quota_rec.get("used_pct")
    used_pct = float(raw_pct) if raw_pct is not None else (round(used / total * 100.0, 1) if total > 0 else 0.0)

    raw_thresholds = cfg.get("alert_thresholds", [80, 90, 100])
    thresholds: list[int] = []
    if isinstance(raw_thresholds, Iterable) and not isinstance(raw_thresholds, (str, bytes)):
        for item in raw_thresholds:
            with contextlib.suppress(TypeError, ValueError):
                val = int(item)
                if 1 <= val <= 100:
                    thresholds.append(val)
    thresholds = sorted(set(thresholds))

    alerts: list[dict[str, str]] = []
    crossed = [t for t in thresholds if used_pct >= t]
    if crossed:
        top_t = crossed[-1]
        if top_t >= 100 or used_pct >= 100.0:
            alerts.append(
                {
                    "level": "critical",
                    "code": f"quota_{top_t}",
                    "message_ar": f"تنبيه حرج: تم استهلاك {used_pct:.1f}% من الباقة (المتبقي {remain:.1f} GB).",
                    "message_en": f"Critical alert: {used_pct:.1f}% of quota used ({remain:.1f} GB remaining).",
                }
            )
        elif top_t >= 90:
            alerts.append(
                {
                    "level": "critical",
                    "code": f"quota_{top_t}",
                    "message_ar": f"تحذير: تخطى استهلاك الباقة {top_t}% ({used_pct:.1f}% مستهلك — المتبقي {remain:.1f} GB).",
                    "message_en": f"Warning: Quota usage exceeded {top_t}% ({used_pct:.1f}% used — {remain:.1f} GB remaining).",
                }
            )
        else:
            alerts.append(
                {
                    "level": "warning",
                    "code": f"quota_{top_t}",
                    "message_ar": f"تنبيه: وصل استهلاك الباقة إلى {used_pct:.1f}% (تخطى حد {top_t}% — المتبقي {remain:.1f} GB).",
                    "message_en": f"Notice: Quota usage reached {used_pct:.1f}% (exceeded {top_t}% threshold — {remain:.1f} GB remaining).",
                }
            )

    if cfg.get("daily_budget_alert", True):
        daily_allow = quota_rec.get("daily_allowance")
        if (
            daily_allow is not None
            and float(daily_allow) > 0
            and today_line_gb is not None
            and float(today_line_gb) > float(daily_allow)
        ):
            alerts.append(
                {
                    "level": "warning",
                    "code": "daily_budget_exceeded",
                    "message_ar": (
                        f"استهلاك اليوم ({float(today_line_gb):.2f} GB) تخطى المعدل اليومي المقترح "
                        f"({float(daily_allow):.2f} GB)."
                    ),
                    "message_en": (
                        f"Today's usage ({float(today_line_gb):.2f} GB) exceeded your daily allowance "
                        f"({float(daily_allow):.2f} GB)."
                    ),
                }
            )
    return alerts


def _normalize_export_rows(days: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for item in days:
        if not isinstance(item, dict):
            continue
        date_str = str(item.get("date") or "")
        pc_gb = round(float(item.get("pc_gb") or 0.0), 3)
        line_raw = item.get("line_gb")
        line_gb = round(float(line_raw), 3) if line_raw is not None else 0.0
        total_raw = item.get("total_used_gb")
        total_gb = round(float(total_raw), 3) if total_raw is not None else round(max(pc_gb, line_gb), 3)
        rows.append(
            {
                "date": date_str,
                "pc_gb": pc_gb,
                "line_gb": line_gb,
                "total_used_gb": total_gb,
            }
        )
    return rows


def export_usage_csv(
    days: Iterable[dict[str, Any]] | int = 60,
    tracker: UsageTracker | None = None,
) -> str:
    """Format daily usage records as UTF-8 BOM CSV (`date,pc_gb,line_gb,total_used_gb`)."""
    if isinstance(days, int):
        src = (tracker or UsageTracker()).get_days(limit=max(1, days), pad_recent=False)
    else:
        src = days
    rows = _normalize_export_rows(src)
    lines = ["\ufeffdate,pc_gb,line_gb,total_used_gb"]
    for r in rows:
        lines.append(f"{r['date']},{r['pc_gb']},{r['line_gb']},{r['total_used_gb']}")
    return "\n".join(lines) + "\n"


def export_usage_json(
    days: Iterable[dict[str, Any]] | int = 60,
    tracker: UsageTracker | None = None,
) -> str:
    """Format daily usage records as structured JSON."""
    if isinstance(days, int):
        src = (tracker or UsageTracker()).get_days(limit=max(1, days), pad_recent=False)
    else:
        src = days
    rows = _normalize_export_rows(src)
    payload = {
        "exported_at": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        "count": len(rows),
        "days": rows,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


class UsageTracker:
    """Persist 60-day per-day PC network bytes and WE line consumption in `usage_log.json`."""

    def __init__(self, data_dir: str | Path | None = None) -> None:
        self.data_dir = data_dir
        self._paths = data_paths(data_dir)
        self.lock = threading.Lock()
        self.data: dict[str, Any] = {"days": {}, "last_line_used": None, "last_line_date": None}
        usage_file = self._paths["usage"]
        if usage_file.exists():
            with contextlib.suppress(Exception):
                loaded = json.loads(usage_file.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    self.data.update(loaded)
        self._dirty_since = time.time()

    @property
    def usage_file(self) -> Path:
        return self._paths["usage"]

    @staticmethod
    def _today() -> str:
        return datetime.now().strftime("%Y-%m-%d")

    def _day(self, key: str) -> dict[str, Any]:
        d = self.data["days"].setdefault(key, {})
        for k, v in (
            ("pc_down", 0),
            ("pc_up", 0),
            ("line_start", None),
            ("line_last", None),
            ("line_carry", 0.0),
            ("line_since", None),
        ):
            d.setdefault(k, v)
        return d

    def add_pc(self, down: int, up: int) -> None:
        with self.lock:
            d = self._day(self._today())
            d["pc_down"] += max(int(down), 0)
            d["pc_up"] += max(int(up), 0)
            if time.time() - self._dirty_since > 25:
                self._save()

    def record_line(self, used: float, is_manual: bool = False) -> None:
        with self.lock:
            today = self._today()
            d = self._day(today)
            if d["line_start"] is None:
                yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
                prev = self.data.get("last_line_used")
                if self.data.get("last_line_date") == yesterday and prev is not None and prev <= used:
                    d["line_start"], d["line_since"] = prev, "00:00"
                else:
                    d["line_start"], d["line_since"] = used, datetime.now().strftime("%H:%M")
            elif d["line_last"] is not None and used < d["line_last"]:
                if is_manual:
                    d["line_start"] = min(d["line_start"], used)
                else:
                    d["line_carry"] += max(d["line_last"] - d["line_start"], 0.0)
                    d["line_start"] = 0.0
            d["line_last"] = used
            self.data["last_line_used"], self.data["last_line_date"] = used, today
            self._save()

    def _line_gb_for_entry(self, entry: dict[str, Any]) -> float | None:
        if entry.get("line_start") is not None and entry.get("line_last") is not None:
            return round(
                max(float(entry["line_carry"]) + float(entry["line_last"]) - float(entry["line_start"]), 0.0),
                2,
            )
        return None

    def get_days(self, limit: int = 7, *, pad_recent: bool = True) -> list[dict[str, Any]]:
        """Return chronological daily usage dicts `[{date, label, pc_gb, line_gb, total_used_gb}]`."""
        with self.lock:
            days_map: dict[str, Any] = self.data.get("days") or {}
            if pad_recent:
                now = datetime.now()
                keys = [(now - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(limit - 1, -1, -1)]
            else:
                keys = sorted(days_map)[-limit:]

            out: list[dict[str, Any]] = []
            for key in keys:
                raw = days_map.get(key)
                if isinstance(raw, dict):
                    pc_gb = round((int(raw.get("pc_down", 0)) + int(raw.get("pc_up", 0))) / 1e9, 2)
                    lt = self._line_gb_for_entry(raw)
                    line_gb = lt if lt is not None else 0.0
                else:
                    pc_gb = 0.0
                    line_gb = 0.0
                out.append(
                    {
                        "date": key,
                        "label": key[5:] if len(key) >= 10 else key,
                        "pc_gb": pc_gb,
                        "line_gb": line_gb,
                        "total_used_gb": round(max(pc_gb, line_gb), 2),
                    }
                )
            return out

    def snapshot(self) -> dict[str, Any]:
        with self.lock:
            today = self._today()
            d = self._day(today)
            line_today = self._line_gb_for_entry(d)
            history: list[dict[str, Any]] = []
            for key in sorted(self.data["days"])[-7:][::-1]:
                x = self._day(key)
                lt = self._line_gb_for_entry(x)
                history.append(
                    {
                        "date": key,
                        "line_gb": lt,
                        "pc_gb": round((x["pc_down"] + x["pc_up"]) / 1e9, 2),
                    }
                )
            return {
                "date": today,
                "line_gb": line_today,
                "line_since": d["line_since"],
                "pc_down_gb": round(d["pc_down"] / 1e9, 3),
                "pc_up_gb": round(d["pc_up"] / 1e9, 3),
                "pc_gb": round((d["pc_down"] + d["pc_up"]) / 1e9, 3),
                "history": history,
            }

    def pc_total(self) -> int:
        with self.lock:
            return sum(
                int(self._day(k)["pc_down"]) + int(self._day(k)["pc_up"]) for k in list(self.data["days"])
            )

    def _save(self) -> None:
        days = self.data["days"]
        for k in sorted(days)[:-60]:
            days.pop(k)
        self.usage_file.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.usage_file.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, self.usage_file)
        self._dirty_since = time.time()

    def flush(self) -> None:
        with self.lock:
            self._save()

    def export_usage_csv(self, days: int = 60) -> str:
        return export_usage_csv(days=days, tracker=self)

    def export_usage_json(self, days: int = 60) -> str:
        return export_usage_json(days=days, tracker=self)


class QuotaStore:
    """Persist and enrich the latest WE quota record with live PC consumption delta and smart alerts."""

    def __init__(
        self,
        data_dir: str | Path | None = None,
        usage_tracker: UsageTracker | None = None,
        we_client: WeClient | None = None,
    ) -> None:
        self.data_dir = data_dir
        self._paths = data_paths(data_dir)
        self.usage_tracker = usage_tracker
        self.we_client = we_client
        self.lock = threading.Lock()

    @property
    def quota_file(self) -> Path:
        return self._paths["quota"]

    def save_record(self, rec: dict[str, Any]) -> dict[str, Any]:
        with self.lock:
            self.quota_file.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.quota_file.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, self.quota_file)
        return self.get()

    def get(self) -> dict[str, Any]:
        auth_state = (
            self.we_client.status()
            if self.we_client is not None
            else {
                "state": "idle",
                "message": "",
                "captcha_image": None,
                "has_saved_session": False,
                "saved_landline": "",
                "masked_landline": "",
                "has_cookies": False,
            }
        )
        with self.lock:
            if not self.quota_file.exists():
                return {
                    "ok": True,
                    "demo": False,
                    "configured": False,
                    "has_data": False,
                    "quota": None,
                    "auth": auth_state,
                    "alerts": [],
                }
            try:
                m = json.loads(self.quota_file.read_text(encoding="utf-8"))
            except Exception:
                return {
                    "ok": True,
                    "demo": False,
                    "configured": False,
                    "has_data": False,
                    "quota": None,
                    "auth": auth_state,
                    "alerts": [],
                }

        total = float(m["total"])
        remain_synced = float(m["remain"])
        pc_now = self.usage_tracker.pc_total() if self.usage_tracker is not None else 0
        since_gb = max(pc_now - int(m.get("pc_bytes_at_sync", 0)), 0) / 1e9
        remain_live = max(remain_synced - since_gb, 0.0)
        used_live = min(total, total - remain_live)
        used_pct = round(used_live / total * 100.0, 1) if total > 0 else 0.0

        days_left = m.get("days_left")
        expires = m.get("expires")
        if expires:
            with contextlib.suppress(ValueError):
                exp_dt = datetime.strptime(str(expires), "%Y-%m-%d") + timedelta(hours=23, minutes=59)
                days_left = round(max((exp_dt - datetime.now()).total_seconds() / 86400.0, 0.0), 1)

        daily = round(remain_live / max(float(days_left), 1.0), 2) if days_left is not None and float(days_left) > 0 else None
        src = m.get("source", "we_api")
        synced_at = m.get("synced_at", "")
        note = f"آخر تحديث من WE: {synced_at}" if src == "we_api" else f"آخر إدخال يدوي: {synced_at}"
        if since_gb >= 0.01:
            note += f" · اتخصم بعدها {since_gb:.2f} GB استهلاك الجهاز ده"

        quota_payload: dict[str, Any] = {
            "source": src,
            "name": m.get("name", ""),
            "offer": m.get("offer") or "باقة WE",
            "offer_en": m.get("offer_en", ""),
            "plan_down_mbps": m.get("plan_down_mbps"),
            "plan_up_mbps": m.get("plan_up_mbps"),
            "renewal_egp": m.get("renewal_egp"),
            "balance": m.get("balance"),
            "total": round(total, 2),
            "used": round(used_live, 2),
            "remain": round(remain_live, 2),
            "remain_synced": round(remain_synced, 2),
            "since_sync_gb": round(since_gb, 3),
            "used_pct": used_pct,
            "renewed": m.get("renewed"),
            "expires": expires,
            "days_left": days_left,
            "daily_allowance": daily,
            "bundles": m.get("bundles") or [],
            "synced_at": synced_at,
            "fetched_note": note,
        }

        today_snap = self.usage_tracker.snapshot() if self.usage_tracker is not None else {}
        effective_today = today_snap.get("line_gb")
        if effective_today is None:
            effective_today = today_snap.get("pc_gb")
        settings = load_settings(self.data_dir)
        alerts = evaluate_alerts(quota_payload, effective_today, settings)

        return {
            "ok": True,
            "demo": False,
            "configured": True,
            "has_data": True,
            "quota": quota_payload,
            "auth": auth_state,
            "alerts": alerts,
        }


class SpeedMonitor(threading.Thread):
    """Lightweight background NIC throughput sampler using `psutil.net_io_counters`."""

    def __init__(
        self,
        usage_tracker: UsageTracker | None = None,
        is_ui_active: Callable[[], bool] | None = None,
    ) -> None:
        super().__init__(daemon=True)
        self.usage_tracker = usage_tracker
        self.is_ui_active = is_ui_active
        _, _, nic = _read_physical_net()
        self.adapter = nic
        self.start_time = time.time()
        self.down_bps = 0.0
        self.up_bps = 0.0
        self.peak_down = 0.0
        self.session_recv = 0
        self.session_sent = 0
        self.history: list[tuple[float, float, float]] = []
        self._stop_event = threading.Event()

    def stop(self) -> None:
        self._stop_event.set()

    def run(self) -> None:
        prev_r, prev_s, _ = _read_physical_net()
        prev_t = time.time()
        while not self._stop_event.is_set():
            active = self.is_ui_active() if self.is_ui_active is not None else True
            if self._stop_event.wait(1.0 if active else 2.0):
                break
            cur_r, cur_s, nic = _read_physical_net()
            t = time.time()
            dt = max(t - prev_t, 1e-6)
            dr = max(cur_r - prev_r, 0)
            ds = max(cur_s - prev_s, 0)
            self.adapter = nic
            self.down_bps = dr / dt
            self.up_bps = ds / dt
            if self.usage_tracker is not None:
                self.usage_tracker.add_pc(dr, ds)
            self.peak_down = max(self.peak_down, self.down_bps)
            self.history = [*self.history[-59:], (t, self.down_bps, self.up_bps)]
            self.session_recv += dr
            self.session_sent += ds
            prev_r, prev_s, prev_t = cur_r, cur_s, t

    def snapshot(self) -> dict[str, Any]:
        today_snap = (
            self.usage_tracker.snapshot()
            if self.usage_tracker is not None
            else {
                "date": datetime.now().strftime("%Y-%m-%d"),
                "line_gb": None,
                "line_since": None,
                "pc_down_gb": 0.0,
                "pc_up_gb": 0.0,
                "pc_gb": 0.0,
                "history": [],
            }
        )
        days = (
            self.usage_tracker.get_days(limit=7, pad_recent=True)
            if self.usage_tracker is not None
            else []
        )
        line_today = today_snap.get("line_gb")
        return {
            "adapter": self.adapter,
            "down_mbps": round(self.down_bps * 8.0 / 1e6, 2),
            "up_mbps": round(self.up_bps * 8.0 / 1e6, 2),
            "down_kbs": round(self.down_bps / 1024.0, 1),
            "up_kbs": round(self.up_bps / 1024.0, 1),
            "down_mbs": round(self.down_bps / 1e6, 2),
            "up_mbs": round(self.up_bps / 1e6, 2),
            "peak_down_mbps": round(self.peak_down * 8.0 / 1e6, 2),
            "session_down_mb": round(self.session_recv / 1e6, 1),
            "session_up_mb": round(self.session_sent / 1e6, 1),
            "uptime_min": round((time.time() - self.start_time) / 60.0, 1),
            "history": [
                {
                    "t": int(ts),
                    "down_mbps": round(d * 8.0 / 1e6, 2),
                    "up_mbps": round(u * 8.0 / 1e6, 2),
                }
                for ts, d, u in self.history
            ],
            "today_pc_gb": round(float(today_snap.get("pc_gb") or 0.0), 2),
            "today_line_gb": round(float(line_today), 2) if line_today is not None else 0.0,
            "days": days,
            "today": today_snap,
        }


UsageLog = UsageTracker
SpeedMeter = SpeedMonitor
