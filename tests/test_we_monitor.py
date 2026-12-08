"""Comprehensive offline unit, security, link/anchor, and privacy hygiene test suite for WE Quota Monitor."""

from __future__ import annotations

import base64
import csv
import inspect
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


def _instantiate_with_data_dir(cls: type[Any], data_dir: Path, **extra: Any) -> Any:
    """Instantiate `cls`, passing `data_dir` and matching keyword arguments supported by its signature."""
    sig = inspect.signature(cls)
    params = sig.parameters
    accepts_varkw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values())
    kwargs: dict[str, Any] = {}
    if "data_dir" in params or accepts_varkw:
        kwargs["data_dir"] = data_dir
    for key, val in extra.items():
        if key in params or accepts_varkw:
            kwargs[key] = val
    return cls(**kwargs)


def _call_with_supported_kwargs(fn: Any, *args: Any, ** candidates: Any) -> Any:
    """Call `fn(*args, **supported)` passing only keyword arguments accepted by `fn`."""
    sig = inspect.signature(fn)
    params = sig.parameters
    accepts_varkw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values())
    kwargs = {k: v for k, v in candidates.items() if k in params or accepts_varkw}
    return fn(*args, **kwargs)


def _make_response(status_code: int = 200, text: str = "", url: str = "https://192.168.1.1/page.asp") -> requests.Response:
    """Construct an in-memory `requests.Response` without performing any network I/O."""
    resp = requests.Response()
    resp.status_code = status_code
    resp.url = url
    resp.encoding = "utf-8"
    resp._content = text.encode("utf-8")
    return resp


def _github_heading_anchors(markdown_text: str) -> set[str]:
    """Compute GitHub-flavored Markdown heading anchor slugs (supporting English and Arabic headings)."""
    without_fences = re.sub(r"(?ms)^```.*?^```", "", markdown_text)
    anchors: set[str] = set()
    counts: dict[str, int] = {}
    for match in re.finditer(r"(?m)^#{1,6}\s+(.+?)\s*$", without_fences):
        heading = re.sub(r"\s+#+\s*$", "", match.group(1)).strip()
        heading = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", heading)
        heading = re.sub(r"[`*_~]", "", heading)
        slug = heading.strip().lower()
        slug = re.sub(r"[^\w\s-]", "", slug, flags=re.UNICODE)
        slug = re.sub(r"\s", "-", slug)
        if not slug:
            continue
        idx = counts.get(slug, 0)
        counts[slug] = idx + 1
        anchors.add(slug if idx == 0 else f"{slug}-{idx}")
    return anchors


class TestWeMonitorSuite(unittest.TestCase):
    """Offline verification tests covering parsers, security, server API, CLI, docs, and zero-PII hygiene."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="we_monitor_test_")
        self.data_dir = Path(self._tmp.name)
        self._prev_home = os.environ.get("WE_MONITOR_HOME")
        os.environ["WE_MONITOR_HOME"] = str(self.data_dir)

    def tearDown(self) -> None:
        if self._prev_home is None:
            os.environ.pop("WE_MONITOR_HOME", None)
        else:
            os.environ["WE_MONITOR_HOME"] = self._prev_home
        self._tmp.cleanup()

    def _isolated_env(self) -> dict[str, str]:
        env = dict(os.environ)
        env["WE_MONITOR_HOME"] = str(self.data_dir)
        env["PYTHONUTF8"] = "1"
        existing_pp = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = f"{SRC_DIR}{os.pathsep}{existing_pp}" if existing_pp else str(SRC_DIR)
        return env

    # ------------------------------------------------------------------
    # 1. Package metadata & isolated configuration
    # ------------------------------------------------------------------
    def test_01_package_version_and_config_isolation(self) -> None:
        import we_monitor
        from we_monitor import config

        self.assertEqual(we_monitor.__version__, "2.0.0")
        self.assertEqual(config.get_data_dir(), self.data_dir.resolve())
        self.assertEqual(config.get_assets_dir().name, "assets")

        defaults = config.load_settings(self.data_dir)
        self.assertEqual(defaults["theme"], "dark")
        self.assertEqual(defaults["lang"], "ar")
        self.assertEqual(defaults["auto_refresh_minutes"], 8)
        self.assertEqual(defaults["alert_thresholds"], [80, 90, 100])
        self.assertTrue(defaults["daily_budget_alert"])

        updated = config.save_settings(
            {"theme": "light", "lang": "en", "auto_refresh_minutes": 15, "alert_thresholds": [90, 100]},
            self.data_dir,
            allow_registry=False,
        )
        self.assertEqual(updated["theme"], "light")
        self.assertEqual(updated["lang"], "en")
        self.assertEqual(updated["auto_refresh_minutes"], 15)
        self.assertEqual(updated["alert_thresholds"], [90, 100])

        nicks = config.set_device_nickname("aa:bb:cc:11:22:01", "Work Laptop", self.data_dir)
        self.assertEqual(nicks["AA:BB:CC:11:22:01"], "Work Laptop")
        nicks_after_clear = config.set_device_nickname("AA:BB:CC:11:22:01", "", self.data_dir)
        self.assertNotIn("AA:BB:CC:11:22:01", nicks_after_clear)

    # ------------------------------------------------------------------
    # 2. Cross-platform encrypted JSON roundtrip
    # ------------------------------------------------------------------
    def test_02_crypto_encrypted_json_roundtrip(self) -> None:
        from we_monitor.crypto import load_encrypted_json, save_encrypted_json

        secret_file = self.data_dir / "we_session_test.bin"
        payload = {
            "landline": "0223456789",
            "csrf_token": "tok_synthetic_998877",
            "note": "جلسة اختبار مشفرة",
        }
        save_encrypted_json(secret_file, payload)
        self.assertTrue(secret_file.is_file())

        raw_bytes = secret_file.read_bytes()
        self.assertTrue(
            raw_bytes.startswith((b"DPAPI1:", b"PLAIN1:")),
            f"Unexpected encrypted header in {raw_bytes[:12]!r}",
        )
        if raw_bytes.startswith(b"DPAPI1:"):
            self.assertNotIn(b"tok_synthetic_998877", raw_bytes)

        restored = load_encrypted_json(secret_file)
        self.assertEqual(restored, payload)

        # Verify POSIX/fallback PLAIN1 decoding works identically across all platforms
        plain_file = self.data_dir / "plain_fallback.bin"
        plain_file.write_bytes(b"PLAIN1:" + base64.b64encode(json.dumps(payload).encode("utf-8")))
        self.assertEqual(load_encrypted_json(plain_file), payload)

        # Missing & corrupted files return None safely
        self.assertIsNone(load_encrypted_json(self.data_dir / "nonexistent.bin"))
        corrupt_file = self.data_dir / "corrupt.bin"
        corrupt_file.write_bytes(b"PLAIN1:not-valid-base64-json!!!")
        self.assertIsNone(load_encrypted_json(corrupt_file))

    # ------------------------------------------------------------------
    # 3. Landline normalization (Arabic-Indic digits, +20 prefix, errors)
    # ------------------------------------------------------------------
    def test_03_normalize_landline(self) -> None:
        from we_monitor.we_api import WeApiError, normalize_landline

        self.assertEqual(normalize_landline("٠٢٢٣٤٥٦٧٨٩"), "0223456789")
        self.assertEqual(normalize_landline("٠٣-٤٥٦-٧٨٩٠"), "034567890")
        self.assertEqual(normalize_landline("+20 2 2345 6789"), "0223456789")
        self.assertEqual(normalize_landline("2034567890"), "034567890")
        self.assertEqual(normalize_landline(" 02 2345 6789 "), "0223456789")

        for invalid in ("", "12345", "9223456789", "0223456789123", "abcdef"):
            with self.subTest(invalid=invalid), self.assertRaises(WeApiError):
                normalize_landline(invalid)

    # ------------------------------------------------------------------
    # 4. WE API parsers & quota enrichment (daily_allowance, used_pct, multi-bundle)
    # ------------------------------------------------------------------
    def test_04_we_api_parsers_and_quota_enrichment(self) -> None:
        from we_monitor import telemetry, we_api

        future_ms = int((time.time() + 14 * 86400) * 1000)
        start_ms = int((time.time() - 16 * 86400) * 1000)

        offerings_json = {
            "header": {"retCode": "0"},
            "body": {
                "offeringList": [
                    {
                        "main": True,
                        "mainOfferingId": "OFFER_SUPER_250",
                        "offerArName": "سوبر 250 جيجا",
                        "offerEnName": "WE Space Super 250 GB",
                        "price": 3300000,  # 330.00 EGP in 1/10000 EGP units
                        "renewable": True,
                        "renewalDate": future_ms,
                        "subscriptionDate": start_ms,
                        "property": [
                            {"id": "C_O_DOWNLOAD_RATE_NORMAL", "value": "30720"},
                            {"id": "C_O_UPLOAD_RATE_NORMAL", "value": "3072"},
                        ],
                    },
                    {
                        "addOn": True,
                        "offerId": "ADDON_ONETIME_20",
                        "price": 500000,
                        "renewable": True,
                        "property": [{"id": "C_O_One_Time_Quota", "value": "Y"}],
                    },
                ]
            },
        }

        offer_meta = we_api.parse_offerings_json(offerings_json)
        self.assertEqual(offer_meta["main_offer_id"], "OFFER_SUPER_250")
        self.assertEqual(offer_meta["plan_down_mbps"], 30.0)
        self.assertEqual(offer_meta["plan_up_mbps"], 3.0)
        self.assertEqual(offer_meta["renewal_egp"], 330.0)

        free_units_json = {
            "header": {"retCode": "0"},
            "body": [
                {
                    "measureUnit": "1109",  # GB
                    "offeringName": "WE Space Super 250 GB",
                    "freeUnitBeanDetailList": [
                        {
                            "originType": "Main Quota",
                            "offeringName": "WE Space Super 250 GB",
                            "initialAmount": 250.0,
                            "currentAmount": 150.0,
                            "measureUnit": "1109",
                            "effectiveTime": start_ms,
                            "expireTime": future_ms,
                        },
                        {
                            "originType": "Extra Quota Add-on",
                            "offeringName": "Extra 20 GB",
                            "initialAmount": 20480.0,  # 20 GB in MB
                            "currentAmount": 7782.4,   # 7.6 GB in MB
                            "measureUnit": "1108",     # MB
                            "effectiveTime": start_ms,
                            "expireTime": future_ms,
                        },
                    ],
                },
                {
                    "measureUnit": "MINUTES",
                    "freeUnitBeanDetailList": [
                        {
                            "originType": "Voice Bonus",
                            "initialAmount": 100,
                            "currentAmount": 80,
                            "measureUnitName": "MINUTES",
                        }
                    ],
                },
            ],
        }

        parsed = we_api.parse_free_units_json(
            free_units_json,
            offer_meta=offer_meta,
            balance_egp=245.5,
            owner_name="Test Subscriber",
        )
        self.assertAlmostEqual(parsed["total"], 270.0, places=1)
        self.assertAlmostEqual(parsed["remain"], 157.6, places=1)
        self.assertAlmostEqual(parsed["used"], 112.4, places=1)
        self.assertEqual(len(parsed["bundles"]), 2)
        self.assertTrue(parsed["bundles"][0]["is_main"])

        quota_store = _instantiate_with_data_dir(telemetry.QuotaStore, self.data_dir)
        saved_view = quota_store.save_record(parsed)
        q = saved_view["quota"]
        self.assertAlmostEqual(q["total"], 270.0, places=1)
        self.assertAlmostEqual(q["used_pct"], 41.6, places=1)
        self.assertIsNotNone(q["daily_allowance"])
        self.assertGreater(q["daily_allowance"], 5.0)

    # ------------------------------------------------------------------
    # 5. Huawei router session expiry detection
    # ------------------------------------------------------------------
    def test_05_router_auth_expiry_detection(self) -> None:
        from we_monitor.router_huawei import HuaweiRouterClient

        self.assertTrue(HuaweiRouterClient._is_auth_expired(_make_response(403, "Forbidden")))
        self.assertTrue(HuaweiRouterClient._is_auth_expired(_make_response(401, "Unauthorized")))
        self.assertTrue(
            HuaweiRouterClient._is_auth_expired(
                _make_response(200, "<html><head><title>Waiting...</title></head></html>")
            )
        )
        self.assertTrue(
            HuaweiRouterClient._is_auth_expired(
                _make_response(200, "<script>top.location.replace('/login.asp');</script>")
            )
        )
        self.assertTrue(
            HuaweiRouterClient._is_auth_expired(
                _make_response(200, "<script>var pageName = '/';</script>")
            )
        )
        valid_qos = _make_response(
            200,
            "var QosSmartList = new Array(null);",
            url="https://192.168.1.1/html/bbsp/qosconfig/qosconfig.asp",
        )
        self.assertFalse(HuaweiRouterClient._is_auth_expired(valid_qos))

    # ------------------------------------------------------------------
    # 6. Huawei router ASP/JS parsers (stUserDevInfo, PacketInfo, QoS, nicknames)
    # ------------------------------------------------------------------
    def test_06_router_parsers_and_device_nicknames(self) -> None:
        from we_monitor import config
        from we_monitor.crypto import save_encrypted_json
        from we_monitor.router_huawei import HuaweiRouterClient

        save_encrypted_json(
            config.data_paths(self.data_dir)["router"],
            {"url": "https://192.168.1.1", "username": "admin", "password": "synthetic-router-pass"},
        )

        udev_asp = """
        var UserDevinfo = new Array(
            new stUserDevInfoPTVDF("Living\\x2dTV","ETH","192.168.1.10","aa:bb:cc:11:22:01","ONLINE","SSID5","1Days,02:15:00","DHCP","0"),
            new stUserDevInfoPTVDF("Kids-Tablet","ETH","192.168.1.11","aa:bb:cc:11:22:02","ONLINE","SSID1","0Days,04:10:00","DHCP","0"),
            new stUserDevInfoPTVDF("Guest-Phone","ETH","192.168.1.12","aa:bb:cc:11:22:03","OFFLINE","SSID1","0Days,00:20:00","DHCP","0"),
            null
        );
        """
        assoc_asp = """
        var AssociatedDevice = new Array(
            new stAssociatedDevice("InternetGatewayDevice.LANDevice.1.WLANConfiguration.5.AssociatedDevice.1","AA:BB:CC:11:22:01","1","433","866","-52","78","1","0","11ac"),
            new stAssociatedDevice("InternetGatewayDevice.LANDevice.1.WLANConfiguration.1.AssociatedDevice.1","AA:BB:CC:11:22:02","1","72","144","-64","65","1","0","11n"),
            null
        );
        """
        wlan_asp = """
        var WlanInfo = new Array(
            new stWlan("InternetGatewayDevice.LANDevice.1.WLANConfiguration.1","1","1","Home_WiFi_2.4G"),
            new stWlan("InternetGatewayDevice.LANDevice.1.WLANConfiguration.5","1","1","Home_WiFi_5G"),
            null
        );
        var PacketInfo = new Array(
            new stPacketInfo("InternetGatewayDevice.LANDevice.1.WLANConfiguration.1","82600000000","1000","9400000000","900"),
            new stPacketInfo("InternetGatewayDevice.LANDevice.1.WLANConfiguration.5","117900000000","2000","14200000000","1500"),
            null
        );
        """
        dsl_asp = """
        var DSLInfoList = new Array(
            new DSLInfo("InternetGatewayDevice.WANDevice.1.WANDSLInterfaceConfig","Up","3100","30400","4200","48500","85","148"),
            null
        );
        """
        qos_asp = """
        var QosSmartRateList = new Array(
            new QosSmartRateItem("InternetGatewayDevice.QueueManagement.Policer.1","4800000","5000000","1"),
            new QosSmartRateItem("InternetGatewayDevice.QueueManagement.Policer.2","7680000","8000000","1"),
            null
        );
        var QosSmartList = new Array(
            new QosSmartItem("InternetGatewayDevice.QueueManagement.Classification.1","outbound","InternetGatewayDevice.LANDevice.1.WLANConfiguration.1","","","","","-1","-1","-1","-1","-1","-1","-1","-1","1","1","",""),
            new QosSmartItem("InternetGatewayDevice.QueueManagement.Classification.2","inbound","","","","","","-1","-1","-1","-1","-1","-1","-1","-1","1","2","","AA:BB:CC:11:22:02"),
            null
        );
        """
        mac_asp = """
        var enableFilter = '1';
        var Mode = '0';
        var MacFilter = new Array(
            new stMacFilter("InternetGatewayDevice.X_HW_Security.WLANMacFilter.1","SSID-1","GuestPhone","AA:BB:CC:11:22:03"),
            null
        );
        """

        router = _instantiate_with_data_dir(HuaweiRouterClient, self.data_dir)
        router.set_device_nickname("aa:bb:cc:11:22:01", "Smart OLED TV")

        with mock.patch.object(
            router,
            "_fetch_overview_pages_locked",
            return_value=(udev_asp, assoc_asp, wlan_asp, dsl_asp, qos_asp, mac_asp),
        ):
            overview = router.get_overview(force=True)

        self.assertTrue(overview["configured"])
        self.assertIsNone(overview["error"])
        data = overview["data"]
        self.assertEqual(data["bands"]["2.4G"]["ssid"], "Home_WiFi_2.4G")
        self.assertAlmostEqual(data["bands"]["2.4G"]["down_gb"], 82.6, places=2)
        self.assertAlmostEqual(data["bands"]["2.4G"]["cap_mbps"], 5.0, places=1)
        self.assertAlmostEqual(data["bands"]["5G"]["down_gb"], 117.9, places=2)
        self.assertAlmostEqual(data["dsl"]["down_mbps"], 30.4, places=1)
        self.assertAlmostEqual(data["dsl"]["snr_down"], 14.8, places=1)

        by_mac = {d["mac"]: d for d in data["devices"]}
        tv = by_mac["AA:BB:CC:11:22:01"]
        self.assertEqual(tv["nickname"], "Smart OLED TV")
        self.assertEqual(tv["hostname"], "Living-TV")
        self.assertEqual(tv["display_name"], "Smart OLED TV")
        self.assertEqual(tv["band"], "5G")

        tablet = by_mac["AA:BB:CC:11:22:02"]
        self.assertAlmostEqual(tablet["speed_limit_mbps"], 8.0, places=1)
        self.assertFalse(tablet["blocked"])

        guest = by_mac["AA:BB:CC:11:22:03"]
        self.assertTrue(guest["blocked"])

    # ------------------------------------------------------------------
    # 7. Dedicated Policer isolation & CRITICAL outbound direction bugfix
    # ------------------------------------------------------------------
    def test_07_router_policer_non_sharing_and_outbound_direction(self) -> None:
        from we_monitor import config
        from we_monitor.crypto import save_encrypted_json
        from we_monitor.router_huawei import HuaweiRouterClient

        creds = {"url": "https://192.168.1.1", "username": "admin", "password": "synthetic-router-pass"}
        save_encrypted_json(config.data_paths(self.data_dir)["router"], creds)

        router = _instantiate_with_data_dir(HuaweiRouterClient, self.data_dir)
        router.logged_in = True
        router.last_ok_ts = time.time()

        # Policer 1 is ALREADY in use by device AA:BB:CC:11:22:02; Policer 2 is UNUSED.
        initial_qos_html = """
        <input type="hidden" id="hwonttoken" value="tok_qos_1234567890abcdef">
        var QosSmartRateList = new Array(
            new QosSmartRateItem("InternetGatewayDevice.QueueManagement.Policer.1","7680000","8000000","1"),
            new QosSmartRateItem("InternetGatewayDevice.QueueManagement.Policer.2","1920000","2000000","1"),
            null
        );
        var QosSmartList = new Array(
            new QosSmartItem("InternetGatewayDevice.QueueManagement.Classification.1","inbound","","","","","","-1","-1","-1","-1","-1","-1","-1","-1","1","1","","AA:BB:CC:11:22:02"),
            null
        );
        """
        updated_qos_html = """
        <input type="hidden" id="hwonttoken" value="tok_qos_1234567890abcdef">
        var QosSmartRateList = new Array(
            new QosSmartRateItem("InternetGatewayDevice.QueueManagement.Policer.1","7680000","8000000","1"),
            new QosSmartRateItem("InternetGatewayDevice.QueueManagement.Policer.2","4800000","5000000","1"),
            null
        );
        var QosSmartList = new Array(
            new QosSmartItem("InternetGatewayDevice.QueueManagement.Classification.1","inbound","","","","","","-1","-1","-1","-1","-1","-1","-1","-1","1","1","","AA:BB:CC:11:22:02"),
            null
        );
        """

        posted_calls: list[tuple[str, dict[str, Any]]] = []

        def fake_post(url: str, data: dict[str, Any] | None = None, **_: Any) -> requests.Response:
            posted_calls.append((url, dict(data or {})))
            return _make_response(200, "var QosSmartList = new Array(null);", url=url)

        qos_reads = iter([initial_qos_html, updated_qos_html])

        with (
            mock.patch.object(router.session, "post", side_effect=fake_post),
            mock.patch.object(router, "_get_authed_locked", side_effect=lambda _p, _c: next(qos_reads, updated_qos_html)),
            mock.patch.object(router, "get_overview", return_value={"configured": True, "error": None, "data": {}}),
        ):
            router.set_band_speed("2.4G", 5.0)

        self.assertGreaterEqual(len(posted_calls), 2)
        policer_url, policer_payload = posted_calls[0]
        # Must update UNUSED Policer.2, NEVER shared Policer.1!
        self.assertIn("Policer.2", policer_url)
        self.assertNotIn("Policer.1", policer_url)
        self.assertEqual(policer_payload["y.PeakRate"], "5000000")
        self.assertEqual(policer_payload["y.PeakBurstSize"], "5000000")
        self.assertEqual(policer_payload["y.CommittedRate"], policer_payload["y.CommittedBurstSize"])

        class_url, class_payload = posted_calls[1]
        self.assertIn("Classification", class_url)
        self.assertEqual(class_payload["x.ClassPolicer"], "2")
        self.assertEqual(
            class_payload["x.ClassInterface"],
            "InternetGatewayDevice.LANDevice.1.WLANConfiguration.1",
        )
        # CRITICAL BUGFIX VERIFICATION: band SSID download cap MUST preserve "outbound" direction!
        self.assertEqual(class_payload["x.X_HW_Dircetion"], "outbound")

        # Also verify _submit_class_locked directly defaults to "inbound" when direction is omitted
        posted_calls.clear()
        with mock.patch.object(router.session, "post", side_effect=fake_post):
            router._submit_class_locked(creds, "tok_test", {"dest_mac": "AA:BB:CC:11:22:05", "policer": "1"})
        self.assertEqual(posted_calls[0][1]["x.X_HW_Dircetion"], "inbound")

    # ------------------------------------------------------------------
    # 8. Telemetry smart quota alerts (80% / 90% / 100% + daily budget)
    # ------------------------------------------------------------------
    def test_08_telemetry_smart_alerts(self) -> None:
        from we_monitor.telemetry import evaluate_alerts

        settings = {"alert_thresholds": [80, 90, 100], "daily_budget_alert": True}

        calm = evaluate_alerts({"used_pct": 42.0, "daily_allowance": 10.0, "remain": 150.0}, 3.2, settings)
        self.assertEqual(calm, [])

        a80 = evaluate_alerts({"used_pct": 81.5, "daily_allowance": 10.0, "remain": 45.0}, 4.0, settings)
        self.assertTrue(any("80" in str(item.get("code", "")) or "80" in str(item.get("message_en", "")) for item in a80))
        for alert in a80:
            self.assertTrue(alert.get("message_ar"))
            self.assertTrue(alert.get("message_en"))
            self.assertIn("level", alert)

        a90 = evaluate_alerts({"used_pct": 92.0, "daily_allowance": 10.0, "remain": 20.0}, 4.0, settings)
        self.assertTrue(any("90" in str(item.get("code", "")) or "90" in str(item.get("message_en", "")) for item in a90))

        a100 = evaluate_alerts({"used_pct": 100.0, "daily_allowance": 0.0, "remain": 0.0}, 1.0, settings)
        self.assertTrue(
            any("100" in str(item.get("code", "")) or "100" in str(item.get("message_en", "")) for item in a100)
        )

        budget_alerts = evaluate_alerts({"used_pct": 50.0, "daily_allowance": 6.0, "remain": 90.0}, 9.5, settings)
        self.assertGreaterEqual(len(budget_alerts), 1)

    # ------------------------------------------------------------------
    # 9. Telemetry usage log & CSV / JSON export
    # ------------------------------------------------------------------
    def test_09_telemetry_usage_export_csv_and_json(self) -> None:
        from we_monitor import telemetry

        tracker = _instantiate_with_data_dir(telemetry.UsageTracker, self.data_dir)
        tracker.add_pc(1_500_000_000, 500_000_000)
        tracker.record_line(45.0, is_manual=False)
        tracker.record_line(48.5, is_manual=False)
        tracker.flush()

        snap = tracker.snapshot()
        days_arg = snap.get("days") or snap.get("history") or []

        if hasattr(telemetry, "export_usage_csv"):
            csv_text = _call_with_supported_kwargs(
                telemetry.export_usage_csv,
                days_arg,
                data_dir=self.data_dir,
            )
        else:
            csv_text = tracker.export_csv()

        clean_csv = csv_text.lstrip("\ufeff")
        reader = list(csv.DictReader(io.StringIO(clean_csv)))
        self.assertIn("date,pc_gb,line_gb,total_used_gb", clean_csv.splitlines()[0])
        self.assertGreaterEqual(len(reader), 1)

        if hasattr(telemetry, "export_usage_json"):
            json_out = _call_with_supported_kwargs(
                telemetry.export_usage_json,
                days_arg,
                data_dir=self.data_dir,
            )
        else:
            json_out = tracker.export_json()

        parsed_json = json.loads(json_out) if isinstance(json_out, str) else json_out
        self.assertTrue(isinstance(parsed_json, (list, dict)))

    # ------------------------------------------------------------------
    # 10. Icon generator (PNG & ICO)
    # ------------------------------------------------------------------
    def test_10_icon_generator(self) -> None:
        from we_monitor.icon_gen import generate_png_bytes, write_icons

        png_bytes = generate_png_bytes(64)
        self.assertTrue(png_bytes.startswith(b"\x89PNG\r\n\x1a\n"))

        ico_path, png_path = write_icons(self.data_dir / "icons")
        self.assertTrue(ico_path.is_file() and ico_path.stat().st_size > 0)
        self.assertTrue(png_path.is_file() and png_path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))

    # ------------------------------------------------------------------
    # 11. Live in-process ephemeral server GET endpoints (--demo)
    # ------------------------------------------------------------------
    def test_11_server_ephemeral_demo_get_endpoints(self) -> None:
        from we_monitor.server import create_server

        httpd, csrf_token, _ctx = create_server(host="127.0.0.1", port=0, demo=True, data_dir=self.data_dir)
        self.assertTrue(isinstance(csrf_token, str) and len(csrf_token) >= 16)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        base_url = f"http://127.0.0.1:{httpd.server_address[1]}"

        sess = requests.Session()
        sess.trust_env = False
        try:
            r_html = sess.get(f"{base_url}/", timeout=5)
            self.assertEqual(r_html.status_code, 200)
            self.assertIn("text/html", r_html.headers.get("Content-Type", ""))
            self.assertIn(csrf_token, r_html.text)
            self.assertNotIn("{{CSRF_TOKEN}}", r_html.text)
            self.assertIn("/assets/dashboard.css", r_html.text)
            self.assertIn("/assets/dashboard.js", r_html.text)

            r_css = sess.get(f"{base_url}/assets/dashboard.css?v=2.0.0", timeout=5)
            self.assertEqual(r_css.status_code, 200)
            self.assertIn("text/css", r_css.headers.get("Content-Type", ""))

            r_js = sess.get(f"{base_url}/assets/dashboard.js?v=2.0.0", timeout=5)
            self.assertEqual(r_js.status_code, 200)
            self.assertIn("javascript", r_js.headers.get("Content-Type", "").lower())

            r_ico = sess.get(f"{base_url}/favicon.ico", timeout=5)
            self.assertEqual(r_ico.status_code, 200)
            self.assertGreater(len(r_ico.content), 20)

            r_quota = sess.get(f"{base_url}/api/quota", timeout=5).json()
            self.assertTrue(r_quota["configured"])
            self.assertAlmostEqual(r_quota["quota"]["total"], 270.0, places=1)
            self.assertGreaterEqual(len(r_quota["quota"]["bundles"]), 2)

            r_speed = sess.get(f"{base_url}/api/speed", timeout=5).json()
            for key in ("down_mbps", "up_mbps", "history", "today_pc_gb", "today_line_gb", "days"):
                self.assertIn(key, r_speed)

            r_router = sess.get(f"{base_url}/api/router", timeout=5).json()
            self.assertTrue(r_router["configured"])
            self.assertEqual(len(r_router["data"]["devices"]), 6)

            r_settings = sess.get(f"{base_url}/api/settings", timeout=5).json()
            self.assertIn("theme", r_settings)
            self.assertIn("lang", r_settings)

            r_csv = sess.get(f"{base_url}/api/export/usage?format=csv", timeout=5)
            self.assertEqual(r_csv.status_code, 200)
            self.assertIn("date,pc_gb,line_gb,total_used_gb", r_csv.text.lstrip("\ufeff"))
        finally:
            sess.close()
            httpd.shutdown()
            httpd.server_close()

    # ------------------------------------------------------------------
    # 12. Server CSRF enforcement & persistent device nickname mutation
    # ------------------------------------------------------------------
    def test_12_server_csrf_enforcement_and_nickname_persistence(self) -> None:
        from we_monitor import config
        from we_monitor.server import create_server

        httpd, csrf_token, _ctx = create_server(host="127.0.0.1", port=0, demo=True, data_dir=self.data_dir)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        base_url = f"http://127.0.0.1:{httpd.server_address[1]}"

        sess = requests.Session()
        sess.trust_env = False
        try:
            # 1. Missing both CSRF headers -> HTTP 403
            r_no_headers = sess.post(f"{base_url}/api/settings", json={"lang": "en"}, timeout=5)
            self.assertEqual(r_no_headers.status_code, 403)

            # 2. Missing X-WE-Token -> HTTP 403
            r_no_tok = sess.post(
                f"{base_url}/api/router/device_nickname",
                headers={"X-Requested-With": "WEMonitor"},
                json={"mac": "AA:BB:CC:11:22:01", "nickname": "Blocked Attempt"},
                timeout=5,
            )
            self.assertEqual(r_no_tok.status_code, 403)

            # 3. Missing X-Requested-With -> HTTP 403
            r_no_xrw = sess.post(
                f"{base_url}/api/router/device_nickname",
                headers={"X-WE-Token": csrf_token},
                json={"mac": "AA:BB:CC:11:22:01", "nickname": "Blocked Attempt"},
                timeout=5,
            )
            self.assertEqual(r_no_xrw.status_code, 403)

            # 4. Cross-origin spoofed Origin header -> HTTP 403
            r_bad_origin = sess.post(
                f"{base_url}/api/settings",
                headers={
                    "X-Requested-With": "WEMonitor",
                    "X-WE-Token": csrf_token,
                    "Origin": "https://malicious.example.org",
                },
                json={"theme": "light"},
                timeout=5,
            )
            self.assertEqual(r_bad_origin.status_code, 403)

            valid_headers = {
                "X-Requested-With": "WEMonitor",
                "X-WE-Token": csrf_token,
                "Origin": base_url,
            }

            # 5. Valid CSRF headers on POST /api/settings -> HTTP 200
            r_ok_settings = sess.post(
                f"{base_url}/api/settings",
                headers=valid_headers,
                json={"lang": "en", "theme": "light"},
                timeout=5,
            )
            self.assertEqual(r_ok_settings.status_code, 200)
            self.assertEqual(config.load_settings(self.data_dir)["lang"], "en")
            self.assertEqual(config.load_settings(self.data_dir)["theme"], "light")

            # 6. Valid CSRF headers on POST /api/router/device_nickname -> HTTP 200 + persisted
            r_ok_nick = sess.post(
                f"{base_url}/api/router/device_nickname",
                headers=valid_headers,
                json={"mac": "AA:BB:CC:11:22:01", "nickname": "Studio Workstation"},
                timeout=5,
            )
            self.assertEqual(r_ok_nick.status_code, 200)
            self.assertEqual(
                config.get_device_nicknames(self.data_dir).get("AA:BB:CC:11:22:01"),
                "Studio Workstation",
            )

            r_router = sess.get(f"{base_url}/api/router", timeout=5).json()
            dev01 = next(d for d in r_router["data"]["devices"] if d["mac"] == "AA:BB:CC:11:22:01")
            self.assertEqual(dev01["nickname"], "Studio Workstation")
            self.assertEqual(dev01["display_name"], "Studio Workstation")
        finally:
            sess.close()
            httpd.shutdown()
            httpd.server_close()

    # ------------------------------------------------------------------
    # 13. CLI --version & --export-csv in isolated WE_MONITOR_HOME
    # ------------------------------------------------------------------
    def test_13_cli_version_and_export_csv(self) -> None:
        env = self._isolated_env()

        ver_proc = subprocess.run(
            [sys.executable, "-X", "utf8", "-m", "we_monitor", "--version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
            check=True,
        )
        self.assertIn("2.0.0", ver_proc.stdout)

        csv_out = self.data_dir / "exported_usage.csv"
        exp_proc = subprocess.run(
            [sys.executable, "-X", "utf8", "-m", "we_monitor", "--demo", "--export-csv", str(csv_out)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
            check=True,
        )
        self.assertEqual(exp_proc.returncode, 0)
        self.assertTrue(csv_out.is_file())
        csv_content = csv_out.read_text(encoding="utf-8").lstrip("\ufeff")
        self.assertIn("date,pc_gb,line_gb,total_used_gb", csv_content.splitlines()[0])

    # ------------------------------------------------------------------
    # 14. Frontend externalized assets, XSS escaping & RTL logical CSS
    # ------------------------------------------------------------------
    def test_14_frontend_assets_security_and_logical_css(self) -> None:
        assets_dir = SRC_DIR / "we_monitor" / "assets"
        html_file = assets_dir / "dashboard.html"
        css_file = assets_dir / "dashboard.css"
        js_file = assets_dir / "dashboard.js"

        for asset in (html_file, css_file, js_file):
            self.assertTrue(asset.is_file(), f"Missing required frontend asset: {asset}")

        html_txt = html_file.read_text(encoding="utf-8")
        self.assertIn('lang="ar"', html_txt)
        self.assertIn('dir="rtl"', html_txt)
        self.assertIn('data-theme="dark"', html_txt)
        self.assertIn('name="we-csrf-token"', html_txt)
        self.assertIn("{{CSRF_TOKEN}}", html_txt)
        self.assertNotIn("<style", html_txt.lower())

        js_txt = js_file.read_text(encoding="utf-8")
        self.assertIn("X-Requested-With", js_txt)
        self.assertIn("X-WE-Token", js_txt)
        self.assertRegex(js_txt, r"\bfunction\s+esc\b|\bconst\s+esc\s*=")

        css_txt = css_file.read_text(encoding="utf-8")
        css_no_comments = re.sub(r"/\*.*?\*/", "", css_txt, flags=re.DOTALL)
        forbidden_physical_css = (
            r"\bmargin-left\s*:",
            r"\bmargin-right\s*:",
            r"\bpadding-left\s*:",
            r"\bpadding-right\s*:",
            r"\btext-align\s*:\s*(?:left|right)\b",
        )
        for pattern in forbidden_physical_css:
            self.assertIsNone(
                re.search(pattern, css_no_comments, flags=re.IGNORECASE),
                f"Physical directional CSS property matched {pattern!r} in dashboard.css; use logical properties.",
            )

    # ------------------------------------------------------------------
    # 15. Build script safety contract (-BuildOnly never touches live install)
    # ------------------------------------------------------------------
    def test_15_build_script_safety_contract(self) -> None:
        entry_py = REPO_ROOT / "scripts" / "pyinstaller_entry.py"
        build_ps1 = REPO_ROOT / "scripts" / "build_windows.ps1"
        self.assertTrue(entry_py.is_file())
        self.assertTrue(build_ps1.is_file())

        ps_txt = build_ps1.read_text(encoding="utf-8")
        self.assertIn("[switch]$BuildOnly", ps_txt)
        self.assertIn("[switch]$Install", ps_txt)
        self.assertIn("WEMonitor-Windows-x64.zip", ps_txt)
        # Ensure Stop-Process only appears after the $ShouldInstall / $Install guard
        install_guard_pos = ps_txt.find("if ($ShouldInstall)")
        if install_guard_pos == -1:
            install_guard_pos = ps_txt.find("if ($Install)")
        stop_pos = ps_txt.find("Stop-Process")
        self.assertNotEqual(install_guard_pos, -1, "Missing explicit -Install guard in build_windows.ps1")
        if stop_pos != -1:
            self.assertGreater(stop_pos, install_guard_pos, "Stop-Process must be strictly guarded behind -Install")

    # ------------------------------------------------------------------
    # 16. Documentation link, screenshot & #anchor integrity test
    # ------------------------------------------------------------------
    def test_16_documentation_links_screenshots_and_anchors_integrity(self) -> None:
        required_docs = [
            REPO_ROOT / "README.md",
            REPO_ROOT / "README.ar.md",
            REPO_ROOT / "docs" / "architecture.md",
            REPO_ROOT / "CONTRIBUTING.md",
            REPO_ROOT / "SECURITY.md",
        ]
        for doc_path in required_docs:
            self.assertTrue(doc_path.is_file(), f"Missing required documentation file: {doc_path}")

        required_screenshots = [
            REPO_ROOT / "docs" / "assets" / "dashboard-dark-ar.png",
            REPO_ROOT / "docs" / "assets" / "dashboard-light-en.png",
            REPO_ROOT / "docs" / "assets" / "router-devices-ar.png",
            REPO_ROOT / "docs" / "assets" / "mobile-dark-ar.png",
        ]
        for shot in required_screenshots:
            self.assertTrue(shot.is_file(), f"Missing required visual evidence screenshot: {shot}")
            header = shot.read_bytes()[:8]
            self.assertEqual(header, b"\x89PNG\r\n\x1a\n", f"Invalid PNG header in screenshot: {shot}")

        optional_docs = [
            REPO_ROOT / "CHANGELOG.md",
            REPO_ROOT / "CODE_OF_CONDUCT.md",
            REPO_ROOT / "CLAUDE.md",
        ]
        all_docs = [p for p in (*required_docs, *optional_docs) if p.is_file()]
        anchor_cache: dict[Path, set[str]] = {
            p.resolve(): _github_heading_anchors(p.read_text(encoding="utf-8")) for p in all_docs
        }

        link_re = re.compile(r"""(?:\]\(|src=["'])([^)"'\s]+)(?:\)|["'])""")

        for doc_path in all_docs:
            raw_txt = doc_path.read_text(encoding="utf-8")
            txt = re.sub(r"(?ms)^```.*?^```", "", raw_txt)
            doc_anchors = anchor_cache[doc_path.resolve()]

            for match in link_re.finditer(txt):
                raw_target = match.group(1).strip()
                if not raw_target or raw_target.startswith(("http://", "https://", "mailto:", "data:")):
                    continue

                if raw_target.startswith("#"):
                    fragment = raw_target[1:]
                    self.assertIn(
                        fragment,
                        doc_anchors,
                        f"Broken heading anchor #{fragment} in {doc_path.name} (available: {sorted(doc_anchors)})",
                    )
                    continue

                path_part, _, fragment = raw_target.partition("#")
                path_part = path_part.split("?", 1)[0]
                resolved = (doc_path.parent / path_part).resolve()
                self.assertTrue(
                    resolved.exists(),
                    f"Broken relative path {raw_target!r} in {doc_path.relative_to(REPO_ROOT)}",
                )

                if fragment and resolved.suffix.lower() == ".md":
                    target_anchors = anchor_cache.get(resolved)
                    if target_anchors is None:
                        target_anchors = _github_heading_anchors(resolved.read_text(encoding="utf-8"))
                        anchor_cache[resolved] = target_anchors
                    self.assertIn(
                        fragment,
                        target_anchors,
                        f"Broken cross-doc anchor {raw_target!r} in {doc_path.relative_to(REPO_ROOT)}",
                    )

    # ------------------------------------------------------------------
    # 17. Zero-PII & secret hygiene gate (dynamic pattern scan, zero PII literals)
    # ------------------------------------------------------------------
    def test_17_zero_pii_and_secret_hygiene_gate(self) -> None:
        skip_dirs = {".git", "__pycache__", ".pytest_cache", ".ruff_cache", ".venv", "build", "dist"}
        binary_suffixes = {".png", ".jpg", ".jpeg", ".webp", ".ico", ".zip", ".pyc", ".pyd", ".exe", ".dll"}
        forbidden_suffixes = {".bin", ".secret", ".pem", ".key", ".pfx", ".db", ".sqlite"}
        forbidden_filenames = {
            "we_quota.json",
            "usage_log.json",
            "settings.json",
            "instance.json",
            "port.txt",
            "error.log",
        }

        allowed_synthetic_phones = {"0223456789", "034567890"}
        allowed_mac_prefixes = ("AA:BB:CC:", "00:00:00:", "FF:FF:FF:", "00:11:22:")

        win_user_path_re = re.compile(r"(?i)\b[a-z]:\\+users\\+(?!public\b|default\b|<|your)[a-z0-9_.-]+")
        egypt_phone_re = re.compile(r"(?<![\d.])0[1-9]\d{7,9}(?!\d)")
        factory_we_ssid_re = re.compile(r"\bWE(?:4024\w*|[0-9A-Fa-f]{6})\b")
        mac_addr_re = re.compile(r"\b(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}\b")

        # Assemble secret markers dynamically so this test file itself stays marker-free
        secret_markers = (
            "-----BEGIN " + "PRIVATE KEY",
            "-----BEGIN RSA " + "PRIVATE KEY",
            "ghp" + "_",
            "github_pat" + "_",
            "sk-ant" + "-api",
            "AIza" + "Sy",
            "AKIA" + "IOSFODNN",
        )

        env_username = os.environ.get("USERNAME", "").strip()
        generic_ci_users = {"runner", "runneradmin", "root", "ubuntu", "admin", "user", "administrator", "system"}
        check_local_user = len(env_username) >= 4 and env_username.lower() not in generic_ci_users

        scanned_files = 0
        for dirpath, dirnames, filenames in os.walk(REPO_ROOT):
            dirnames[:] = [d for d in dirnames if d not in skip_dirs and not d.endswith(".egg-info")]
            for fname in filenames:
                fpath = Path(dirpath) / fname
                rel = fpath.relative_to(REPO_ROOT)
                low_name = fname.lower()

                if fpath.suffix.lower() in forbidden_suffixes or low_name.startswith(".env"):
                    self.fail(f"Forbidden credential/session artifact tracked in repository: {rel}")
                if low_name in forbidden_filenames:
                    self.fail(f"Forbidden runtime state file present in repository: {rel}")
                if fpath.suffix.lower() in binary_suffixes:
                    continue

                txt = fpath.read_text(encoding="utf-8", errors="ignore")
                scanned_files += 1

                m_win = win_user_path_re.search(txt)
                if m_win:
                    self.fail(f"Hardcoded Windows user profile path {m_win.group(0)!r} in {rel}")

                if check_local_user and re.search(rf"(?i)\b{re.escape(env_username)}\b", txt):
                    self.fail(f"Local OS username leaked inside {rel}")

                for m_phone in egypt_phone_re.finditer(txt):
                    phone = m_phone.group(0)
                    if phone not in allowed_synthetic_phones:
                        self.fail(f"Non-synthetic phone number literal {phone!r} found in {rel}")

                m_ssid = factory_we_ssid_re.search(txt)
                if m_ssid:
                    self.fail(f"Personal factory WE router SSID {m_ssid.group(0)!r} found in {rel}")

                for m_mac in mac_addr_re.finditer(txt):
                    mac_up = m_mac.group(0).upper()
                    if not mac_up.startswith(allowed_mac_prefixes):
                        self.fail(f"Non-synthetic hardware MAC address {mac_up!r} found in {rel}")

                for marker in secret_markers:
                    if marker in txt:
                        self.fail(f"Secret/key marker {marker!r} leaked in {rel}")

        self.assertGreater(scanned_files, 5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
