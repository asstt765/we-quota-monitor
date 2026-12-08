"""Zero-network interactive `--demo` mode backends for instant UI showcase and automated QA."""

from __future__ import annotations

import copy
import math
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from we_monitor.config import MAC_RE, get_device_nicknames, load_settings, set_device_nickname
from we_monitor.router_huawei import RouterError
from we_monitor.telemetry import evaluate_alerts, export_usage_csv, export_usage_json


class DemoTelemetry:
    """Deterministic, zero-network speed sparkline & 7-day usage simulator for `--demo` mode."""

    def __init__(self, data_dir: str | Path | None = None) -> None:
        self.data_dir = data_dir
        self.start_time = time.time() - 42 * 60
        self._tick = 0
        self._lock = threading.Lock()

    def start(self) -> None:
        pass

    def stop(self) -> None:
        pass

    def flush(self) -> None:
        pass

    def pc_total(self) -> int:
        return int(3.85 * 1e9)

    def record_line(self, used: float, is_manual: bool = False) -> None:
        pass

    def get_days(self, limit: int = 7, *, pad_recent: bool = True) -> list[dict[str, Any]]:
        sample_pairs = [
            (3.12, 7.40),
            (4.05, 8.85),
            (2.90, 6.60),
            (4.78, 10.45),
            (3.64, 9.10),
            (3.95, 8.30),
            (3.85, 7.92),
        ]
        now = datetime.now()
        count = min(max(1, limit), len(sample_pairs))
        selected = sample_pairs[-count:]
        rows: list[dict[str, Any]] = []
        for idx, (pc_gb, line_gb) in enumerate(selected):
            day_dt = now - timedelta(days=count - 1 - idx)
            date_str = day_dt.strftime("%Y-%m-%d")
            rows.append(
                {
                    "date": date_str,
                    "label": date_str[5:],
                    "pc_gb": pc_gb,
                    "line_gb": line_gb,
                    "total_used_gb": round(max(pc_gb, line_gb), 2),
                }
            )
        return rows

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            self._tick += 1
            phase = self._tick

        now_ts = int(time.time())
        history: list[dict[str, Any]] = []
        for i in range(60):
            angle = (i + phase) * 0.24
            down = round(18.4 + 6.8 * math.sin(angle) + 2.3 * math.cos(angle * 1.9), 2)
            up = round(1.85 + 0.65 * math.sin(angle * 1.3 + 0.8) + 0.22 * math.cos(angle * 2.1), 2)
            history.append(
                {
                    "t": now_ts - (59 - i),
                    "down_mbps": max(1.2, down),
                    "up_mbps": max(0.25, up),
                }
            )

        cur = history[-1]
        down_mbps = float(cur["down_mbps"])
        up_mbps = float(cur["up_mbps"])
        down_bps = down_mbps * 1e6 / 8.0
        up_bps = up_mbps * 1e6 / 8.0
        days = self.get_days(limit=7)
        today_entry = days[-1]

        today_detail = {
            "date": today_entry["date"],
            "line_gb": today_entry["line_gb"],
            "line_since": "00:00",
            "pc_down_gb": 3.41,
            "pc_up_gb": 0.44,
            "pc_gb": today_entry["pc_gb"],
            "history": [
                {"date": r["date"], "line_gb": r["line_gb"], "pc_gb": r["pc_gb"]}
                for r in reversed(days)
            ],
        }
        return {
            "adapter": "Wi-Fi 5G (Demo)",
            "down_mbps": down_mbps,
            "up_mbps": up_mbps,
            "down_kbs": round(down_bps / 1024.0, 1),
            "up_kbs": round(up_bps / 1024.0, 1),
            "down_mbs": round(down_bps / 1e6, 2),
            "up_mbs": round(up_bps / 1e6, 2),
            "peak_down_mbps": 29.6,
            "session_down_mb": 1420.5,
            "session_up_mb": 184.2,
            "uptime_min": round((time.time() - self.start_time) / 60.0, 1),
            "history": history,
            "today_pc_gb": today_entry["pc_gb"],
            "today_line_gb": today_entry["line_gb"],
            "days": days,
            "today": today_detail,
        }

    def export_usage_csv(self, days: int = 7) -> str:
        return export_usage_csv(self.get_days(limit=min(max(days, 1), 7)))

    def export_usage_json(self, days: int = 7) -> str:
        return export_usage_json(self.get_days(limit=min(max(days, 1), 7)))


class DemoWeClient:
    """In-memory zero-network WE quota & session simulator (`WE Space Super 250 GB` + `20 GB` add-on)."""

    def __init__(self, data_dir: str | Path | None = None, telemetry: DemoTelemetry | None = None) -> None:
        self.data_dir = data_dir
        self.telemetry = telemetry or DemoTelemetry(data_dir=data_dir)
        self.lock = threading.Lock()
        now = datetime.now()
        renewed_dt = now - timedelta(days=16)
        expires_dt = now + timedelta(days=14)
        self._default_quota: dict[str, Any] = {
            "source": "we_api",
            "name": "أحمد محمد / Demo Subscriber",
            "offer": "WE Space Super 250 GB",
            "offer_en": "WE Space Super 250 GB",
            "plan_down_mbps": 30.0,
            "plan_up_mbps": 3.0,
            "renewal_egp": 330.0,
            "balance": 245.50,
            "total": 270.0,
            "used": 112.4,
            "remain": 157.6,
            "remain_synced": 157.6,
            "since_sync_gb": 0.0,
            "used_pct": 41.6,
            "renewed": renewed_dt.strftime("%Y-%m-%d 12:00 AM"),
            "expires": expires_dt.strftime("%Y-%m-%d"),
            "days_left": 14,
            "daily_allowance": 11.26,
            "bundles": [
                {
                    "name": "WE Space Super 250 GB",
                    "is_main": True,
                    "total": 250.0,
                    "used": 112.4,
                    "remain": 137.6,
                    "expires": expires_dt.strftime("%Y-%m-%d"),
                },
                {
                    "name": "Extra 20 GB Add-on",
                    "is_main": False,
                    "total": 20.0,
                    "used": 0.0,
                    "remain": 20.0,
                    "expires": expires_dt.strftime("%Y-%m-%d"),
                },
            ],
            "synced_at": now.strftime("%Y-%m-%d %I:%M %p"),
            "fetched_note": "وضع المعاينة التفاعلي (Demo Mode — بدون اتصال بالإنترنت)",
        }
        self._quota: dict[str, Any] | None = copy.deepcopy(self._default_quota)

    def status(self) -> dict[str, Any]:
        has_q = self._quota is not None
        return {
            "state": "ok" if has_q else "idle",
            "message": "Demo Mode" if has_q else "",
            "captcha_image": None,
            "has_saved_session": has_q,
            "saved_landline": "02****6789" if has_q else "",
            "masked_landline": "02****6789" if has_q else "",
            "has_cookies": has_q,
        }

    def set_status(self, state: str, message: str = "", captcha_image: str | None = None) -> None:
        pass

    def get_quota_response(self) -> dict[str, Any]:
        with self.lock:
            q = copy.deepcopy(self._quota)
        auth = self.status()
        if q is None:
            return {
                "ok": True,
                "demo": True,
                "configured": False,
                "has_data": False,
                "quota": None,
                "auth": auth,
                "alerts": [],
            }
        settings = load_settings(self.data_dir)
        today_line_gb = self.telemetry.get_days(limit=1)[-1]["line_gb"]
        alerts = evaluate_alerts(q, today_line_gb, settings)
        return {
            "ok": True,
            "demo": True,
            "configured": True,
            "has_data": True,
            "quota": q,
            "auth": auth,
            "alerts": alerts,
        }

    def save_record(self, rec: dict[str, Any]) -> dict[str, Any]:
        total = round(float(rec["total"]), 2)
        remain = round(float(rec["remain"]), 2)
        used = round(max(total - remain, 0.0), 2)
        used_pct = round(used / total * 100.0, 1) if total > 0 else 0.0
        days_left = rec.get("days_left") or 14
        daily = round(remain / max(float(days_left), 1.0), 2)
        with self.lock:
            base = copy.deepcopy(self._default_quota)
            base.update(
                {
                    "source": rec.get("source", "manual"),
                    "offer": rec.get("offer") or f"WE ({round(total)} GB)",
                    "total": total,
                    "used": used,
                    "remain": remain,
                    "remain_synced": remain,
                    "used_pct": used_pct,
                    "expires": rec.get("expires") or base["expires"],
                    "days_left": days_left,
                    "daily_allowance": daily,
                    "bundles": rec.get("bundles") if rec.get("bundles") is not None else [],
                    "synced_at": datetime.now().strftime("%Y-%m-%d %I:%M %p"),
                }
            )
            self._quota = base
        return self.get_quota_response()

    def get(self) -> dict[str, Any]:
        return self.get_quota_response()

    def login_begin(self, landline: str, password: str) -> dict[str, Any]:
        with self.lock:
            self._quota = copy.deepcopy(self._default_quota)
            self._quota["synced_at"] = datetime.now().strftime("%Y-%m-%d %I:%M %p")
        return {"ok": True, "demo": True, "quota": self.get_quota_response()["quota"]}

    def login_submit_captcha(self, code: str) -> dict[str, Any]:
        return self.login_begin("0223456789", "demo")

    def reload_captcha(self) -> dict[str, Any]:
        return self.login_begin("0223456789", "demo")

    def refresh_saved(self, allow_captcha_prompt: bool = True) -> dict[str, Any]:
        with self.lock:
            if self._quota is None:
                self._quota = copy.deepcopy(self._default_quota)
            self._quota["synced_at"] = datetime.now().strftime("%Y-%m-%d %I:%M %p")
        return {"ok": True, "demo": True, "reused_session": True, "quota": self.get_quota_response()["quota"]}

    def logout(self) -> None:
        with self.lock:
            self._quota = None


class DemoRouterClient:
    """In-memory Huawei DN8245V-56 simulator with 6 realistic devices and full QoS/MAC/Nickname mutations."""

    def __init__(self, data_dir: str | Path | None = None) -> None:
        self.data_dir = data_dir
        self.lock = threading.Lock()
        self.configured = True
        self.url = "https://192.168.1.1"
        self.username = "admin"
        self.dsl: dict[str, Any] = {
            "status": "Up",
            "down_mbps": 30.4,
            "up_mbps": 3.1,
            "max_down_mbps": 48.6,
            "max_up_mbps": 12.4,
            "snr_down": 16.8,
            "snr_up": 18.2,
            "snr_db": 16.8,
            "atten_down": 11.4,
            "atten_up": 6.2,
            "modulation": "VDSL2",
        }
        self.bands: dict[str, dict[str, Any]] = {
            "2.4G": {
                "ssid": "Home_WiFi_2.4G",
                "down_gb": 74.8,
                "up_gb": 7.8,
                "rx_gb": 74.8,
                "tx_gb": 7.8,
                "total_gb": 82.6,
                "cap_mbps": 5.0,
                "speed_cap_mbps": 5.0,
                "online_count": 2,
            },
            "5G": {
                "ssid": "Home_WiFi_5G",
                "down_gb": 106.4,
                "up_gb": 11.5,
                "rx_gb": 106.4,
                "tx_gb": 11.5,
                "total_gb": 117.9,
                "cap_mbps": 0.0,
                "speed_cap_mbps": 0.0,
                "online_count": 3,
            },
        }
        self._default_nicknames: dict[str, str] = {
            "AA:BB:CC:11:22:01": "مكتب العمل / Office PC",
            "AA:BB:CC:11:22:02": "تلفزيون الصالة / Smart TV",
            "AA:BB:CC:11:22:04": "تابلت الأولاد / Kids Tablet",
        }
        self._cleared_nicknames: set[str] = set()
        self._devices: list[dict[str, Any]] = [
            {
                "mac": "AA:BB:CC:11:22:01",
                "hostname": "Workstation-PC",
                "ip": "192.168.1.10",
                "online": True,
                "band": "5G",
                "port": "SSID5",
                "online_time": "2d 06h",
                "rssi": -46.0,
                "link_mbps": 866.0,
                "blocked": False,
                "speed_limit_mbps": 0.0,
            },
            {
                "mac": "AA:BB:CC:11:22:02",
                "hostname": "LivingRoom-SmartTV",
                "ip": "192.168.1.14",
                "online": True,
                "band": "5G",
                "port": "SSID5",
                "online_time": "1d 04h",
                "rssi": -54.0,
                "link_mbps": 433.0,
                "blocked": False,
                "speed_limit_mbps": 8.0,
            },
            {
                "mac": "AA:BB:CC:11:22:03",
                "hostname": "Galaxy-S24",
                "ip": "192.168.1.21",
                "online": True,
                "band": "5G",
                "port": "SSID5",
                "online_time": "09h 18m",
                "rssi": -51.0,
                "link_mbps": 780.0,
                "blocked": False,
                "speed_limit_mbps": 0.0,
            },
            {
                "mac": "AA:BB:CC:11:22:04",
                "hostname": "iPad-Air",
                "ip": "192.168.1.25",
                "online": True,
                "band": "2.4G",
                "port": "SSID1",
                "online_time": "05h 42m",
                "rssi": -61.0,
                "link_mbps": 144.0,
                "blocked": False,
                "speed_limit_mbps": 4.0,
            },
            {
                "mac": "AA:BB:CC:11:22:05",
                "hostname": "Smart-Plug-Kitchen",
                "ip": "192.168.1.33",
                "online": True,
                "band": "2.4G",
                "port": "SSID1",
                "online_time": "6d 12h",
                "rssi": -68.0,
                "link_mbps": 72.0,
                "blocked": False,
                "speed_limit_mbps": 0.0,
            },
            {
                "mac": "AA:BB:CC:11:22:06",
                "hostname": "Guest-Phone",
                "ip": "192.168.1.49",
                "online": False,
                "band": "2.4G",
                "port": "SSID1",
                "online_time": "00h 00m",
                "rssi": None,
                "link_mbps": None,
                "blocked": True,
                "speed_limit_mbps": 0.0,
            },
        ]

    def status(self) -> dict[str, Any]:
        return {
            "configured": self.configured,
            "connected": self.configured,
            "has_password": self.configured,
            "url": self.url if self.configured else None,
            "username": self.username if self.configured else None,
            "demo": True,
        }

    def warmup_async(self) -> None:
        pass

    def save_credentials(self, url: str, username: str, password: str) -> dict[str, Any]:
        with self.lock:
            self.configured = True
            if url and url.strip():
                self.url = url.strip().rstrip("/")
            if username and username.strip():
                self.username = username.strip()
        return self.get_overview(force=True)

    def disconnect(self) -> None:
        with self.lock:
            self.configured = False

    def get_overview(self, force: bool = False) -> dict[str, Any]:
        with self.lock:
            if not self.configured:
                return {
                    "configured": False,
                    "connected": False,
                    "has_password": False,
                    "url": None,
                    "username": None,
                    "error": None,
                    "data": None,
                    "dsl": {},
                    "bands": {},
                    "devices": [],
                    "demo": True,
                }

            saved_nicks = get_device_nicknames(self.data_dir)
            devices_out: list[dict[str, Any]] = []
            for d in self._devices:
                item = copy.deepcopy(d)
                mac = item["mac"]
                if mac in saved_nicks:
                    nick = saved_nicks[mac]
                elif mac in self._cleared_nicknames:
                    nick = ""
                else:
                    nick = self._default_nicknames.get(mac, "")
                hostname = item["hostname"]
                display_name = nick or hostname or mac
                item["nickname"] = nick
                item["display_name"] = display_name
                item["name"] = display_name
                devices_out.append(item)

            devices_out.sort(key=lambda x: (not x["online"], not x["blocked"], str(x["display_name"]).lower()))
            bands_out = copy.deepcopy(self.bands)
            bands_out["2.4G"]["online_count"] = sum(
                1 for x in devices_out if x["online"] and x["band"] == "2.4G"
            )
            bands_out["5G"]["online_count"] = sum(
                1 for x in devices_out if x["online"] and x["band"] == "5G"
            )

            result: dict[str, Any] = {
                "model": "Huawei DN8245V-56",
                "url": self.url,
                "username": self.username,
                "dsl": copy.deepcopy(self.dsl),
                "bands": bands_out,
                "mac_filter_mode": "blacklist",
                "online_count": sum(1 for x in devices_out if x["online"]),
                "total_count": len(devices_out),
                "devices": devices_out,
                "updated_at": datetime.now().strftime("%I:%M:%S %p"),
            }
            return {
                "configured": True,
                "connected": True,
                "has_password": True,
                "url": self.url,
                "username": self.username,
                "demo": True,
                "error": None,
                "data": result,
                **result,
            }

    def set_band_speed(self, band: str, mbps: float) -> dict[str, Any]:
        if band not in ("2.4G", "5G"):
            raise RouterError("اختر شبكة 2.4G أو 5G.")
        cap = round(max(float(mbps), 0.0), 1)
        with self.lock:
            self.bands[band]["cap_mbps"] = cap
            self.bands[band]["speed_cap_mbps"] = cap
        return self.get_overview(force=True)

    def set_device_speed(self, mac: str, mbps: float) -> dict[str, Any]:
        clean_mac = (mac or "").strip().upper()
        if not MAC_RE.fullmatch(clean_mac):
            raise RouterError("عنوان MAC غير صالح.")
        cap = round(max(float(mbps), 0.0), 1)
        with self.lock:
            for d in self._devices:
                if d["mac"] == clean_mac:
                    d["speed_limit_mbps"] = cap
                    break
        return self.get_overview(force=True)

    def set_device_block(self, mac: str, name: str, block: bool) -> dict[str, Any]:
        clean_mac = (mac or "").strip().upper()
        if not MAC_RE.fullmatch(clean_mac):
            raise RouterError("عنوان MAC غير صالح.")
        with self.lock:
            for d in self._devices:
                if d["mac"] == clean_mac:
                    d["blocked"] = bool(block)
                    if block:
                        d["online"] = False
                    break
        return self.get_overview(force=True)

    def set_device_nickname(self, mac: str, nickname: str) -> dict[str, Any]:
        clean_mac = (mac or "").strip().upper()
        if not MAC_RE.fullmatch(clean_mac):
            raise RouterError("عنوان MAC غير صالح.")
        clean_nick = (nickname or "").strip()[:48]
        with self.lock:
            if clean_nick:
                self._cleared_nicknames.discard(clean_mac)
            else:
                self._cleared_nicknames.add(clean_mac)
        set_device_nickname(clean_mac, clean_nick, data_dir=self.data_dir)
        return self.get_overview(force=True)
