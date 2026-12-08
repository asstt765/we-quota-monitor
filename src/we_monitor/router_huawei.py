"""Huawei DN8245V-56 / DG8045 (WE firmware) router client for connected devices, QoS caps & MAC blocking."""

from __future__ import annotations

import base64
import contextlib
import re
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import requests
import urllib3

from we_monitor.config import MAC_RE, data_paths, get_device_nicknames, set_device_nickname
from we_monitor.crypto import load_encrypted_json, save_encrypted_json

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class RouterError(Exception):
    """Raised when Huawei router authentication, scraping, or QoS/MAC mutation fails."""


def _to_float(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _unescape_hw(s: str) -> str:
    return re.sub(r"\\x([0-9a-fA-F]{2})", lambda m: chr(int(m.group(1), 16)), s or "")


def _parse_js_args(raw: str) -> list[str]:
    return [_unescape_hw(m.group(1)) for m in re.finditer(r'"((?:[^"\\]|\\.)*)"', raw)]


def _extract_onttoken(html: str) -> str:
    m = re.search(r'id="hwonttoken"[^>]*value="([^"]+)"', html) or re.search(
        r'name="onttoken"[^>]*value="([^"]+)"', html
    )
    return m.group(1) if m else ""


class HuaweiRouterClient:
    """Direct client for Huawei DN8245V-56 / DG8045 routers running Telecom Egypt firmware."""

    BAND_IFACE: dict[str, str] = {
        "2.4G": "InternetGatewayDevice.LANDevice.1.WLANConfiguration.1",
        "5G": "InternetGatewayDevice.LANDevice.1.WLANConfiguration.5",
    }

    def __init__(self, data_dir: str | Path | None = None) -> None:
        self.data_dir = data_dir
        self._paths = data_paths(data_dir)
        self.lock = threading.Lock()
        self.session = self._new_session()
        self.logged_in = False
        self.last_cache: dict[str, Any] | None = None
        self.last_cache_ts: float = 0.0
        self.last_ok_ts: float = 0.0

    @staticmethod
    def _new_session() -> requests.Session:
        s = requests.Session()
        s.verify = False
        s.headers["Connection"] = "close"
        return s

    @property
    def router_file(self) -> Path:
        return self._paths["router"]

    def _creds(self) -> dict[str, Any] | None:
        return load_encrypted_json(self.router_file)

    def status(self) -> dict[str, Any]:
        creds = self._creds()
        if not creds:
            return {
                "configured": False,
                "connected": False,
                "has_password": False,
                "url": None,
                "username": None,
            }
        return {
            "configured": True,
            "connected": self.logged_in,
            "has_password": bool(creds.get("password")),
            "url": creds.get("url") or "https://192.168.1.1",
            "username": creds.get("username") or "admin",
        }

    def warmup_async(self) -> None:
        if self.router_file.exists():
            threading.Thread(target=self.get_overview, kwargs={"force": False}, daemon=True).start()

    def save_credentials(self, url: str, username: str, password: str) -> dict[str, Any]:
        saved = self._creds() or {}
        clean_url = (url or saved.get("url") or "https://192.168.1.1").strip().rstrip("/")
        if not clean_url.startswith("http"):
            clean_url = "https://" + clean_url
        clean_user = (username or saved.get("username") or "admin").strip()
        clean_pwd = password if password else str(saved.get("password") or "")
        if not clean_pwd:
            raise RouterError("اكتب كلمة سر الراوتر.")
        creds = {"url": clean_url, "username": clean_user, "password": clean_pwd}
        with self.lock:
            self._login_locked(creds)
            save_encrypted_json(self.router_file, creds)
        return self.get_overview(force=True)

    def disconnect(self) -> None:
        with self.lock:
            self.logged_in = False
            self.last_cache = None
            self.last_cache_ts = 0.0
            self.last_ok_ts = 0.0
            with contextlib.suppress(Exception):
                self.session.close()
            self.session = self._new_session()
            if self.router_file.exists():
                with contextlib.suppress(OSError):
                    self.router_file.unlink()

    @staticmethod
    def _is_auth_expired(r: requests.Response) -> bool:
        """Detect Huawei DN8245V session expiry (`401`/`403`, `Waiting...`, JS redirects to login)."""
        if r.status_code in (401, 403):
            return True
        txt = r.text or ""
        if not txt.strip():
            return True
        if (
            "LoginSubmit" in txt
            or "txt_Username" in txt
            or "<title>Waiting...</title>" in txt
            or "top.location.replace" in txt
            or "var pageName = '/'" in txt
            or 'var pageName = "/"' in txt
        ):
            return True
        final_url = (r.url or "").split("?", 1)[0].rstrip("/").lower()
        return final_url.endswith(("/index.asp", "/login.asp", "/login.html"))

    def _login_locked(self, creds: dict[str, Any]) -> None:
        base = str(creds["url"])
        self.logged_in = False
        s = self._new_session()
        try:
            s.get(base + "/", timeout=8)
            cnt = s.post(base + "/asp/GetRandCount.asp", timeout=8).text.strip().lstrip("\ufeff")
            if not cnt or len(cnt) < 16:
                raise RouterError("تعذّر الحصول على رمز الدخول من الراوتر.")
            host = re.sub(r"^https?://", "", base).split("/")[0].split(":")[0]
            s.cookies.set("Cookie", "body:Language:english:id=-1", domain=host, path="/")
            s.post(
                base + "/login.cgi",
                data={
                    "UserName": creds["username"],
                    "PassWord": base64.b64encode(str(creds["password"]).encode("utf-8")).decode("ascii"),
                    "Language": "english",
                    "x.X_HW_Token": cnt,
                },
                allow_redirects=True,
                timeout=10,
            )
            chk = s.get(base + "/html/bbsp/qosconfig/qosconfig.asp", timeout=10)
            if chk.status_code != 200 or "QosSmartList" not in chk.text:
                raise RouterError("فشل تسجيل الدخول للراوتر — راجع اسم المستخدم وكلمة السر.")
        except RouterError:
            s.close()
            raise
        except requests.RequestException as e:
            s.close()
            raise RouterError(f"الراوتر غير متاح على {base} ({e})") from e

        with contextlib.suppress(Exception):
            self.session.close()
        self.session = s
        self.logged_in = True
        self.last_ok_ts = time.time()

    def _get_authed_locked(self, path: str, creds: dict[str, Any]) -> str:
        base = str(creds["url"])
        if not self.logged_in or (time.time() - self.last_ok_ts > 240):
            self._login_locked(creds)
        try:
            r = self.session.get(base + path, timeout=10)
        except requests.RequestException:
            self._login_locked(creds)
            r = self.session.get(base + path, timeout=10)
        if self._is_auth_expired(r):
            self._login_locked(creds)
            r = self.session.get(base + path, timeout=10)
            if self._is_auth_expired(r):
                self.logged_in = False
                raise RouterError("انتهت جلسة الراوتر وتعذّر إعادة الاتصال تلقائياً — جرب التحديث مرة أخرى.")
        self.last_ok_ts = time.time()
        return r.text

    def _ensure_token_locked(self, path: str, html: str, creds: dict[str, Any]) -> tuple[str, str]:
        tok = _extract_onttoken(html)
        if not tok:
            self._login_locked(creds)
            html = self._get_authed_locked(path, creds)
            tok = _extract_onttoken(html)
            if not tok:
                raise RouterError("تعذّر الحصول على رمز التأكيد من الراوتر — أعد المحاولة.")
        return tok, html

    def _fetch_overview_pages_locked(
        self, creds: dict[str, Any]
    ) -> tuple[str, str, str, str, str, str]:
        paths = (
            "/html/bbsp/userdevinfo/getuserdevinfo.asp",
            "/html/amp/wlaninfo/getassociateddeviceinfo.asp",
            "/html/amp/wlaninfo/wlaninfo.asp",
            "/html/ssmp/deviceinfo/dslinfo.asp",
            "/html/bbsp/qosconfig/qosconfig.asp",
            "/html/bbsp/wlanmacfilter/wlanmacfilter.asp",
        )
        pages = [self._get_authed_locked(p, creds) for p in paths]
        if "QosSmartList" not in pages[4] or "stWlan" not in pages[2]:
            self._login_locked(creds)
            pages = [self._get_authed_locked(p, creds) for p in paths]
            if "QosSmartList" not in pages[4]:
                self.logged_in = False
                raise RouterError("تعذّر قراءة بيانات الراوتر بعد إعادة الدخول التلقائي — جرب التحديث.")
        return pages[0], pages[1], pages[2], pages[3], pages[4], pages[5]

    def _parse_qos(self, qos_html: str) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
        policers: dict[str, dict[str, Any]] = {}
        for m in re.finditer(r"new\s+QosSmartRateItem\(([^)]+)\)", qos_html):
            a = _parse_js_args(m.group(1))
            if len(a) >= 4 and a[0].startswith("InternetGatewayDevice."):
                pid = a[0].rsplit(".", 1)[-1]
                peak = _to_float(a[2]) or 0.0
                comm = _to_float(a[1]) or 0.0
                policers[pid] = {
                    "id": pid,
                    "domain": a[0],
                    "committed_bps": int(comm),
                    "peak_bps": int(peak),
                    "mbps": round(peak / 1_000_000.0, 1) if peak > 0 else 0.0,
                    "enabled": a[3] == "1",
                }

        rules: list[dict[str, Any]] = []
        for m in re.finditer(r"new\s+QosSmartItem\(([^)]+)\)", qos_html):
            a = _parse_js_args(m.group(1))
            if len(a) >= 19 and a[0].startswith("InternetGatewayDevice."):
                rules.append(
                    {
                        "domain": a[0],
                        "direction": a[1],
                        "iface": a[2],
                        "dest_ip": a[3],
                        "dest_mask": a[4],
                        "src_ip": a[5],
                        "src_mask": a[6],
                        "protocol": a[7],
                        "dest_port": a[8],
                        "dest_port_max": a[9],
                        "src_port": a[10],
                        "src_port_max": a[11],
                        "dscp": a[12],
                        "vlan": a[13],
                        "eth_prio": a[14],
                        "queue": a[15],
                        "policer": a[16],
                        "src_mac": a[17].upper(),
                        "dest_mac": a[18].upper(),
                    }
                )
        return policers, rules

    def _parse_mac_filter(self, mac_html: str) -> tuple[bool, str, list[dict[str, str]]]:
        en_m = re.search(r"var\s+enableFilter\s*=\s*'(\d+)'", mac_html)
        mode_m = re.search(r"var\s+Mode\s*=\s*'(\d+)'", mac_html)
        enabled = (en_m.group(1) == "1") if en_m else False
        mode = mode_m.group(1) if mode_m else "0"
        entries: list[dict[str, str]] = []
        for m in re.finditer(r"new\s+stW?MacFilter\(([^)]+)\)", mac_html):
            a = _parse_js_args(m.group(1))
            if len(a) >= 4 and a[0].startswith("InternetGatewayDevice."):
                entries.append(
                    {
                        "domain": a[0],
                        "ssid": a[1],
                        "name": a[2],
                        "mac": a[3].upper(),
                    }
                )
        return enabled, mode, entries

    def _apply_nicknames(self, devices: list[dict[str, Any]]) -> None:
        nicknames = get_device_nicknames(self.data_dir)
        for dev in devices:
            mac = str(dev["mac"]).upper()
            hostname = str(dev.get("hostname") or "")
            nickname = nicknames.get(mac, "")
            display_name = nickname or hostname or mac
            dev["nickname"] = nickname
            dev["hostname"] = hostname
            dev["display_name"] = display_name
            dev["name"] = display_name

    def _build_overview_payload(
        self,
        creds: dict[str, Any],
        udev_txt: str,
        assoc_txt: str,
        wlan_txt: str,
        dsl_txt: str,
        qos_txt: str,
        mac_txt: str,
    ) -> dict[str, Any]:
        sta_by_mac: dict[str, dict[str, Any]] = {}
        for m in re.finditer(r"new\s+stAssociatedDevice\(([^)]+)\)", assoc_txt):
            a = _parse_js_args(m.group(1))
            if len(a) >= 10:
                mac = a[1].upper()
                sta_by_mac[mac] = {
                    "rx_rate": _to_float(a[3]),
                    "tx_rate": _to_float(a[4]),
                    "rssi": _to_float(a[5]),
                    "mode": a[9],
                }

        policers, rules = self._parse_qos(qos_txt)
        band_caps: dict[str, float] = {"2.4G": 0.0, "5G": 0.0}
        dev_caps: dict[str, float] = {}
        for r in rules:
            pol = policers.get(r["policer"])
            if not pol or not pol["enabled"] or pol["mbps"] <= 0:
                continue
            if r["src_mac"] or r["dest_mac"]:
                target_mac = r["dest_mac"] or r["src_mac"]
                dev_caps[target_mac] = float(pol["mbps"])
            elif r["iface"] == self.BAND_IFACE["2.4G"]:
                band_caps["2.4G"] = float(pol["mbps"])
            elif r["iface"] == self.BAND_IFACE["5G"]:
                band_caps["5G"] = float(pol["mbps"])

        mac_enabled, mac_mode, mac_entries = self._parse_mac_filter(mac_txt)
        blocked_macs = {e["mac"] for e in mac_entries} if (mac_enabled and mac_mode == "0") else set()

        ssid_names: dict[str, str] = {}
        for m in re.finditer(r"new\s+stWlan\(([^)]+)\)", wlan_txt):
            a = _parse_js_args(m.group(1))
            if len(a) >= 4:
                ssid_names[a[0]] = a[3]

        bands: dict[str, dict[str, Any]] = {
            "2.4G": {
                "ssid": ssid_names.get(self.BAND_IFACE["2.4G"], "2.4G"),
                "down_gb": 0.0,
                "up_gb": 0.0,
                "rx_gb": 0.0,
                "tx_gb": 0.0,
                "total_gb": 0.0,
                "cap_mbps": band_caps["2.4G"],
                "speed_cap_mbps": band_caps["2.4G"],
                "online_count": 0,
            },
            "5G": {
                "ssid": ssid_names.get(self.BAND_IFACE["5G"], "5G"),
                "down_gb": 0.0,
                "up_gb": 0.0,
                "rx_gb": 0.0,
                "tx_gb": 0.0,
                "total_gb": 0.0,
                "cap_mbps": band_caps["5G"],
                "speed_cap_mbps": band_caps["5G"],
                "online_count": 0,
            },
        }
        for m in re.finditer(r"new\s+stPacketInfo\(([^)]+)\)", wlan_txt):
            a = _parse_js_args(m.group(1))
            if len(a) >= 5:
                sent_gb = round((_to_float(a[1]) or 0.0) / 1e9, 3)
                recv_gb = round((_to_float(a[3]) or 0.0) / 1e9, 3)
                total_gb = round(sent_gb + recv_gb, 3)
                if a[0] == self.BAND_IFACE["2.4G"]:
                    bands["2.4G"].update(
                        {"down_gb": sent_gb, "up_gb": recv_gb, "rx_gb": sent_gb, "tx_gb": recv_gb, "total_gb": total_gb}
                    )
                elif a[0] == self.BAND_IFACE["5G"]:
                    bands["5G"].update(
                        {"down_gb": sent_gb, "up_gb": recv_gb, "rx_gb": sent_gb, "tx_gb": recv_gb, "total_gb": total_gb}
                    )

        dsl: dict[str, Any] = {}
        dm = re.search(r"new\s+(?:st)?DSLInfo\(([^)]+)\)", dsl_txt)
        if dm:
            a = _parse_js_args(dm.group(1))
            if len(a) >= 8:
                snr_down = round((_to_float(a[7]) or 0.0) / 10.0, 1)
                snr_up = round((_to_float(a[6]) or 0.0) / 10.0, 1)
                dsl = {
                    "status": a[1],
                    "up_mbps": round((_to_float(a[2]) or 0.0) / 1000.0, 2),
                    "down_mbps": round((_to_float(a[3]) or 0.0) / 1000.0, 2),
                    "max_up_mbps": round((_to_float(a[4]) or 0.0) / 1000.0, 1),
                    "max_down_mbps": round((_to_float(a[5]) or 0.0) / 1000.0, 1),
                    "snr_up": snr_up,
                    "snr_down": snr_down,
                    "snr_db": snr_down,
                    "atten_up": round((_to_float(a[8]) or 0.0) / 10.0, 1) if len(a) > 8 else None,
                    "atten_down": round((_to_float(a[9]) or 0.0) / 10.0, 1) if len(a) > 9 else None,
                    "modulation": a[10] if len(a) > 10 and a[10] else "VDSL2",
                }

        devices: list[dict[str, Any]] = []
        seen_macs: set[str] = set()
        for m in re.finditer(r"new\s+stUserDevInfo(?:PTVDF)?\(([^)]+)\)", udev_txt):
            a = _parse_js_args(m.group(1))
            if len(a) < 9:
                continue
            mac = a[3].upper()
            if not MAC_RE.fullmatch(mac) or mac in seen_macs:
                continue
            seen_macs.add(mac)
            hostname = a[0].strip() if a[0].strip() not in ("", "--") else ""
            port = a[5].upper()
            if any(tag in port for tag in ("SSID5", "SSID6", "SSID7", "SSID8")):
                band = "5G"
            elif "SSID" in port:
                band = "2.4G"
            else:
                band = "LAN"
            online = a[4].upper() == "ONLINE"
            sta = sta_by_mac.get(mac, {})
            devices.append(
                {
                    "hostname": hostname,
                    "nickname": "",
                    "display_name": hostname or mac,
                    "name": hostname or mac,
                    "ip": a[2],
                    "mac": mac,
                    "online": online,
                    "band": band,
                    "port": port,
                    "online_time": a[6].replace("Days,", "d ").replace("0d ", ""),
                    "rssi": sta.get("rssi"),
                    "link_mbps": sta.get("tx_rate") or sta.get("rx_rate"),
                    "blocked": mac in blocked_macs,
                    "speed_limit_mbps": dev_caps.get(mac, 0.0),
                }
            )

        self._apply_nicknames(devices)
        devices.sort(key=lambda d: (not d["online"], not d["blocked"], str(d["display_name"]).lower()))

        bands["2.4G"]["online_count"] = sum(1 for d in devices if d["online"] and d["band"] == "2.4G")
        bands["5G"]["online_count"] = sum(1 for d in devices if d["online"] and d["band"] == "5G")

        return {
            "model": "Huawei DN8245V-56",
            "url": creds["url"],
            "username": creds.get("username") or "admin",
            "dsl": dsl,
            "bands": bands,
            "mac_filter_mode": "blacklist" if mac_mode == "0" else "whitelist",
            "online_count": sum(1 for d in devices if d["online"]),
            "total_count": len(devices),
            "devices": devices,
            "updated_at": datetime.now().strftime("%I:%M:%S %p"),
        }

    def get_overview(self, force: bool = False) -> dict[str, Any]:
        creds = self._creds()
        if not creds:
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
            }
        base_meta: dict[str, Any] = {
            "configured": True,
            "connected": True,
            "has_password": bool(creds.get("password")),
            "url": creds["url"],
            "username": creds.get("username") or "admin",
        }
        with self.lock:
            if not force and self.last_cache and (time.time() - self.last_cache_ts) < 12:
                self._apply_nicknames(self.last_cache.get("devices") or [])
                return {**base_meta, "error": None, "data": self.last_cache, **self.last_cache}
            try:
                pages = self._fetch_overview_pages_locked(creds)
            except Exception as e:
                fallback = self.last_cache or {"dsl": {}, "bands": {}, "devices": []}
                return {
                    **base_meta,
                    "connected": False,
                    "error": str(e),
                    "data": self.last_cache,
                    **fallback,
                }

            result = self._build_overview_payload(creds, *pages)
            self.last_cache = result
            self.last_cache_ts = time.time()
            return {**base_meta, "error": None, "data": result, **result}

    def _ensure_policer_locked(
        self, creds: dict[str, Any], qos_html: str, mbps: float
    ) -> tuple[str, str]:
        """Allocate a dedicated, unshared hardware QoS Policer with `BurstSize = Rate`."""
        policers, rules = self._parse_qos(qos_html)
        peak_bps = int(round(mbps * 1_000_000))
        comm_bps = int(round(mbps * 960_000))
        used_pids = {r["policer"] for r in rules if r["policer"] not in ("", "-1", "0")}

        for pid, pol in policers.items():
            if pid not in used_pids:
                if pol["enabled"] and abs(pol["peak_bps"] - peak_bps) <= 100_000:
                    return pid, qos_html
                tok, qos_html = self._ensure_token_locked("/html/bbsp/qosconfig/qosconfig.asp", qos_html, creds)
                r = self.session.post(
                    f"{creds['url']}/html/bbsp/qosconfig/set.cgi?y={pol['domain']}&RequestFile=html/bbsp/qosconfig/qosconfig.asp",
                    data={
                        "y.CommittedRate": str(comm_bps),
                        "y.CommittedBurstSize": str(comm_bps),
                        "y.PeakRate": str(peak_bps),
                        "y.PeakBurstSize": str(peak_bps),
                        "y.PolicerEnable": "1",
                        "x.X_HW_Token": tok,
                    },
                    timeout=10,
                )
                if self._is_auth_expired(r):
                    self.logged_in = False
                    raise RouterError("انتهت جلسة الراوتر أثناء التعديل — أعد المحاولة الآن.")
                fresh = self._get_authed_locked("/html/bbsp/qosconfig/qosconfig.asp", creds)
                return pid, fresh

        if len(policers) >= 16:
            raise RouterError("تم الوصول للحد الأقصى لعدد سرعات QoS في الراوتر (16 سرعة).")

        tok, qos_html = self._ensure_token_locked("/html/bbsp/qosconfig/qosconfig.asp", qos_html, creds)
        self.session.post(
            f"{creds['url']}/html/bbsp/qosconfig/add.cgi?y=InternetGatewayDevice.QueueManagement.Policer&RequestFile=html/bbsp/qosconfig/qosconfig.asp",
            data={
                "y.CommittedRate": str(comm_bps),
                "y.CommittedBurstSize": str(comm_bps),
                "y.PeakRate": str(peak_bps),
                "y.PeakBurstSize": str(peak_bps),
                "y.PolicerEnable": "1",
                "x.X_HW_Token": tok,
            },
            timeout=10,
        )
        fresh = self._get_authed_locked("/html/bbsp/qosconfig/qosconfig.asp", creds)
        p2, _ = self._parse_qos(fresh)
        for pid, pol in sorted(p2.items(), key=lambda kv: int(kv[0]), reverse=True):
            if pid not in used_pids and abs(pol["peak_bps"] - peak_bps) <= 100_000:
                return pid, fresh
        raise RouterError("تعذّر إنشاء قاعدة السرعة الجديدة على الراوتر.")

    def _submit_class_locked(
        self,
        creds: dict[str, Any],
        tok: str,
        rule: dict[str, Any],
        domain: str | None = None,
    ) -> None:
        """Create or update a QoS Classification rule, preserving `direction` (`outbound` vs `inbound`)."""
        direction = str(rule.get("direction") or "inbound")
        payload = {
            "x.X_HW_Dircetion": direction,
            "x.ClassInterface": rule.get("iface", ""),
            "x.SourceMACAddress": rule.get("src_mac", ""),
            "x.DestMACAddress": rule.get("dest_mac", ""),
            "x.DestIP": rule.get("dest_ip", ""),
            "x.DestMask": rule.get("dest_mask", ""),
            "x.SourceIP": rule.get("src_ip", ""),
            "x.SourceMask": rule.get("src_mask", ""),
            "x.Protocol": rule.get("protocol", "-1") or "-1",
            "x.DestPort": rule.get("dest_port", "-1") or "-1",
            "x.DestPortRangeMax": rule.get("dest_port_max", "-1") or "-1",
            "x.SourcePort": rule.get("src_port", "-1") or "-1",
            "x.SourcePortRangeMax": rule.get("src_port_max", "-1") or "-1",
            "x.DSCPMark": rule.get("dscp", "-1") or "-1",
            "x.EthernetPriorityMark": rule.get("eth_prio", "-1") or "-1",
            "x.X_HW_OutHardwareQueue": rule.get("queue", "1") or "1",
            "x.ClassPolicer": str(rule.get("policer", "-1")),
            "x.X_HW_Token": tok,
        }
        if domain:
            url = f"{creds['url']}/html/bbsp/qosconfig/set.cgi?x={domain}&RequestFile=html/bbsp/qosconfig/qosconfig.asp"
        else:
            url = f"{creds['url']}/html/bbsp/qosconfig/add.cgi?x=InternetGatewayDevice.QueueManagement.Classification&RequestFile=html/bbsp/qosconfig/qosconfig.asp"
        r = self.session.post(url, data=payload, timeout=10)
        if self._is_auth_expired(r):
            self.logged_in = False
            raise RouterError("انتهت جلسة الراوتر أثناء التعديل — أعد المحاولة الآن.")

    def set_band_speed(self, band: str, mbps: float) -> dict[str, Any]:
        """Set or clear hardware QoS download speed cap on `2.4G` or `5G` using `outbound` WLAN direction."""
        if band not in self.BAND_IFACE:
            raise RouterError("اختر شبكة 2.4G أو 5G.")
        creds = self._creds()
        if not creds:
            raise RouterError("سجّل دخول الراوتر الأول.")
        iface = self.BAND_IFACE[band]
        with self.lock:
            qos_html = self._get_authed_locked("/html/bbsp/qosconfig/qosconfig.asp", creds)
            policers, rules = self._parse_qos(qos_html)
            target_rule = next(
                (r for r in rules if r["iface"] == iface and not r["src_mac"] and not r["dest_mac"]),
                None,
            )
            if mbps <= 0:
                if target_rule:
                    tok, qos_html = self._ensure_token_locked("/html/bbsp/qosconfig/qosconfig.asp", qos_html, creds)
                    upd = dict(target_rule, policer="-1", direction="outbound")
                    self._submit_class_locked(creds, tok, upd, target_rule["domain"])
            else:
                cur_pid = target_rule["policer"] if target_rule else "-1"
                shared_elsewhere = any(
                    r["policer"] == cur_pid and r["domain"] != (target_rule["domain"] if target_rule else "")
                    for r in rules
                )
                if cur_pid in policers and not shared_elsewhere and target_rule is not None:
                    tok, qos_html = self._ensure_token_locked("/html/bbsp/qosconfig/qosconfig.asp", qos_html, creds)
                    peak_bps = int(round(mbps * 1_000_000))
                    comm_bps = int(round(mbps * 960_000))
                    r = self.session.post(
                        f"{creds['url']}/html/bbsp/qosconfig/set.cgi?y={policers[cur_pid]['domain']}&RequestFile=html/bbsp/qosconfig/qosconfig.asp",
                        data={
                            "y.CommittedRate": str(comm_bps),
                            "y.CommittedBurstSize": str(comm_bps),
                            "y.PeakRate": str(peak_bps),
                            "y.PeakBurstSize": str(peak_bps),
                            "y.PolicerEnable": "1",
                            "x.X_HW_Token": tok,
                        },
                        timeout=10,
                    )
                    if self._is_auth_expired(r):
                        self.logged_in = False
                        raise RouterError("انتهت جلسة الراوتر أثناء التعديل — أعد المحاولة الآن.")
                    if target_rule.get("direction") != "outbound":
                        qos_html = self._get_authed_locked("/html/bbsp/qosconfig/qosconfig.asp", creds)
                        tok, qos_html = self._ensure_token_locked(
                            "/html/bbsp/qosconfig/qosconfig.asp", qos_html, creds
                        )
                        upd = dict(target_rule, policer=cur_pid, direction="outbound")
                        self._submit_class_locked(creds, tok, upd, target_rule["domain"])
                else:
                    pid, qos_html = self._ensure_policer_locked(creds, qos_html, mbps)
                    tok, qos_html = self._ensure_token_locked("/html/bbsp/qosconfig/qosconfig.asp", qos_html, creds)
                    if target_rule:
                        upd = dict(target_rule, policer=pid, direction="outbound")
                        self._submit_class_locked(creds, tok, upd, target_rule["domain"])
                    else:
                        self._submit_class_locked(
                            creds,
                            tok,
                            {"direction": "outbound", "iface": iface, "policer": pid, "queue": "1"},
                        )
        return self.get_overview(force=True)

    def set_device_speed(self, mac: str, mbps: float) -> dict[str, Any]:
        """Set or clear hardware QoS download speed cap for a specific device MAC address."""
        clean_mac = (mac or "").strip().upper()
        if not MAC_RE.fullmatch(clean_mac):
            raise RouterError("عنوان MAC غير صالح.")
        creds = self._creds()
        if not creds:
            raise RouterError("سجّل دخول الراوتر الأول.")
        with self.lock:
            qos_html = self._get_authed_locked("/html/bbsp/qosconfig/qosconfig.asp", creds)
            _, rules = self._parse_qos(qos_html)
            existing = [r for r in rules if r["dest_mac"] == clean_mac or r["src_mac"] == clean_mac]
            if mbps <= 0:
                if existing:
                    tok, qos_html = self._ensure_token_locked("/html/bbsp/qosconfig/qosconfig.asp", qos_html, creds)
                    data = {r["domain"]: "" for r in existing}
                    data["x.X_HW_Token"] = tok
                    self.session.post(
                        f"{creds['url']}/html/bbsp/qosconfig/del.cgi?RequestFile=html/bbsp/qosconfig/qosconfig.asp",
                        data=data,
                        timeout=10,
                    )
            else:
                if existing:
                    tok, qos_html = self._ensure_token_locked("/html/bbsp/qosconfig/qosconfig.asp", qos_html, creds)
                    ddata = {r["domain"]: "" for r in existing}
                    ddata["x.X_HW_Token"] = tok
                    self.session.post(
                        f"{creds['url']}/html/bbsp/qosconfig/del.cgi?RequestFile=html/bbsp/qosconfig/qosconfig.asp",
                        data=ddata,
                        timeout=10,
                    )
                    qos_html = self._get_authed_locked("/html/bbsp/qosconfig/qosconfig.asp", creds)
                pid, qos_html = self._ensure_policer_locked(creds, qos_html, mbps)
                tok, qos_html = self._ensure_token_locked("/html/bbsp/qosconfig/qosconfig.asp", qos_html, creds)
                self._submit_class_locked(
                    creds,
                    tok,
                    {"direction": "inbound", "dest_mac": clean_mac, "policer": pid, "queue": "1"},
                )
        return self.get_overview(force=True)

    def set_device_block(self, mac: str, name: str, block: bool) -> dict[str, Any]:
        """Block or unblock a device across both `SSID-1` (`2.4G`) and `SSID-5` (`5G`) in Blacklist mode."""
        clean_mac = (mac or "").strip().upper()
        if not MAC_RE.fullmatch(clean_mac):
            raise RouterError("عنوان MAC غير صالح.")
        creds = self._creds()
        if not creds:
            raise RouterError("سجّل دخول الراوتر الأول.")
        with self.lock:
            mac_html = self._get_authed_locked("/html/bbsp/wlanmacfilter/wlanmacfilter.asp", creds)
            _, mode, entries = self._parse_mac_filter(mac_html)
            if mode != "0":
                raise RouterError(
                    "فلتر الواي فاي في الراوتر مضبوط على Whitelist — مش هنعدل عليه تلقائياً عشان ما نفصلش باقي الأجهزة."
                )
            matching = [e for e in entries if e["mac"] == clean_mac]
            if not block:
                if matching:
                    tok, mac_html = self._ensure_token_locked(
                        "/html/bbsp/wlanmacfilter/wlanmacfilter.asp", mac_html, creds
                    )
                    data = {e["domain"]: "" for e in matching}
                    data["x.X_HW_Token"] = tok
                    self.session.post(
                        f"{creds['url']}/html/bbsp/wlanmacfilter/del.cgi?x=InternetGatewayDevice.X_HW_Security.WLANMacFilter&RequestFile=html/bbsp/wlanmacfilter/wlanmacfilter.asp",
                        data=data,
                        timeout=10,
                    )
            else:
                safe_name = re.sub(r"[^A-Za-z0-9_-]", "", (name or "Device"))[:20] or "Device"
                for ssid in ("SSID-1", "SSID-5"):
                    if any(e["ssid"].upper() == ssid for e in matching):
                        continue
                    mac_html = self._get_authed_locked("/html/bbsp/wlanmacfilter/wlanmacfilter.asp", creds)
                    tok, mac_html = self._ensure_token_locked(
                        "/html/bbsp/wlanmacfilter/wlanmacfilter.asp", mac_html, creds
                    )
                    self.session.post(
                        f"{creds['url']}/html/bbsp/wlanmacfilter/add.cgi?x=InternetGatewayDevice.X_HW_Security.WLANMacFilter&RequestFile=html/bbsp/wlanmacfilter/wlanmacfilter.asp",
                        data={
                            "x.SourceMACAddress": clean_mac,
                            "x.SSIDName": ssid,
                            "x.DeviceName": safe_name,
                            "x.Enable": "1",
                            "x.X_HW_Token": tok,
                        },
                        timeout=10,
                    )
        return self.get_overview(force=True)

    def set_device_nickname(self, mac: str, nickname: str) -> dict[str, Any]:
        """Persist a custom user nickname for a device MAC address and merge into cached devices."""
        clean_mac = (mac or "").strip().upper()
        if not MAC_RE.fullmatch(clean_mac):
            raise RouterError("عنوان MAC غير صالح.")
        try:
            nicknames = set_device_nickname(clean_mac, nickname, data_dir=self.data_dir)
        except ValueError as e:
            raise RouterError(str(e)) from e

        with self.lock:
            if self.last_cache and isinstance(self.last_cache.get("devices"), list):
                self._apply_nicknames(self.last_cache["devices"])

        if self._creds():
            return self.get_overview(force=False)
        return {
            "configured": False,
            "connected": False,
            "mac": clean_mac,
            "nickname": nicknames.get(clean_mac, ""),
            "device_nicknames": nicknames,
        }
