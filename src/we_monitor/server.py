"""Localhost ThreadingHTTPServer with strict token + custom-header + Origin CSRF enforcement."""

from __future__ import annotations

import contextlib
import json
import mimetypes
import secrets
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from we_monitor.config import data_paths, get_assets_dir, get_data_dir, load_settings, save_settings
from we_monitor.demo import DemoRouterClient, DemoTelemetry, DemoWeClient
from we_monitor.icon_gen import generate_ico_bytes, generate_png_bytes
from we_monitor.router_huawei import HuaweiRouterClient, RouterError
from we_monitor.telemetry import QuotaStore, SpeedMonitor, UsageTracker
from we_monitor.we_api import WeApiError, WeClient

_ALLOWED_ORIGIN_HOSTS = ("127.0.0.1", "localhost", "::1")

_FALLBACK_HTML = """<!doctype html>
<html lang="ar" dir="rtl" data-theme="dark">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="we-csrf-token" content="{{CSRF_TOKEN}}">
  <title>WE Quota Monitor</title>
  <link rel="icon" href="/assets/icon.png">
  <link rel="stylesheet" href="/assets/dashboard.css?v=2.0.0">
  <script src="/assets/dashboard.js?v=2.0.0" defer></script>
</head>
<body><main id="app">WE Quota Monitor</main></body>
</html>
"""


@dataclass
class AppContext:
    """Application runtime context bound to a specific `ThreadingHTTPServer` instance."""

    data_dir: Path
    demo: bool
    csrf_token: str
    we_client: WeClient | DemoWeClient
    router_client: HuaweiRouterClient | DemoRouterClient
    speed_monitor: SpeedMonitor | DemoTelemetry
    usage_tracker: UsageTracker | DemoTelemetry
    quota_store: QuotaStore | DemoWeClient
    icon_png: bytes
    icon_ico: bytes
    controller: Any = None
    _stop_event: threading.Event | None = None

    def start_background(self) -> None:
        """Start live NIC sampling and periodic WE session refresh loops (no-op network in demo mode)."""
        if self._stop_event is not None:
            return
        self._stop_event = threading.Event()
        if isinstance(self.speed_monitor, SpeedMonitor) and not self.speed_monitor.is_alive():
            self.speed_monitor.start()
        if not self.demo:
            threading.Thread(target=self._refresh_loop, daemon=True).start()

    def stop_background(self) -> None:
        if self._stop_event is not None:
            self._stop_event.set()
        with contextlib.suppress(Exception):
            self.speed_monitor.stop()
        with contextlib.suppress(Exception):
            self.usage_tracker.flush()

    def _refresh_loop(self) -> None:
        assert self._stop_event is not None
        session_file = data_paths(self.data_dir)["session"]
        if not self._stop_event.wait(3.0) and session_file.exists():
            with contextlib.suppress(Exception):
                self.we_client.refresh_saved(allow_captcha_prompt=True)

        last_run = time.time()
        while not self._stop_event.wait(20.0):
            cfg = load_settings(self.data_dir)
            if not cfg.get("auto_refresh_enabled") or not session_file.exists():
                continue
            interval = int(cfg.get("auto_refresh_minutes", 8)) * 60
            if time.time() - last_run >= interval:
                last_run = time.time()
                st = self.we_client.status().get("state")
                if st not in ("need_captcha", "blocked", "bad_creds"):
                    with contextlib.suppress(Exception):
                        self.we_client.refresh_saved(allow_captcha_prompt=True)


class WEHttpServer(ThreadingHTTPServer):
    """ThreadingHTTPServer subclass storing `app_context` and allowing rapid port cleanup."""

    daemon_threads = True
    allow_reuse_address = True
    app_context: AppContext


class WERequestHandler(BaseHTTPRequestHandler):
    """HTTP handler serving externalized assets and CSRF-protected JSON API endpoints."""

    server: WEHttpServer

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    @property
    def ctx(self) -> AppContext:
        return self.server.app_context

    def _send(
        self,
        code: int,
        body: bytes | str | dict[str, Any],
        ctype: str = "application/json; charset=utf-8",
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        if isinstance(body, bytes):
            raw = body
        elif isinstance(body, str):
            raw = body.encode("utf-8")
        else:
            raw = json.dumps(body, ensure_ascii=False).encode("utf-8")

        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        if extra_headers:
            for hk, hv in extra_headers.items():
                self.send_header(hk, hv)
        self.end_headers()
        with contextlib.suppress(BrokenPipeError, ConnectionResetError):
            self.wfile.write(raw)

    def _read_json(self) -> dict[str, Any]:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return {}
        if length <= 0 or length > 1_048_576:
            return {}
        raw = self.rfile.read(length)
        try:
            parsed = json.loads(raw.decode("utf-8"))
            return parsed if isinstance(parsed, dict) else {}
        except Exception:
            return {}

    def _check_csrf(self) -> bool:
        req_with = (self.headers.get("X-Requested-With") or "").strip()
        if req_with != "WEMonitor":
            return False
        token = (self.headers.get("X-WE-Token") or "").strip()
        if not token or not secrets.compare_digest(token, self.ctx.csrf_token):
            return False
        origin = (self.headers.get("Origin") or "").strip()
        if origin:
            host = (urlsplit(origin).hostname or "").lower()
            if host not in _ALLOWED_ORIGIN_HOSTS:
                return False
        return True

    def _serve_index(self) -> None:
        html_file = get_assets_dir() / "dashboard.html"
        template = html_file.read_text(encoding="utf-8") if html_file.is_file() else _FALLBACK_HTML
        rendered = template.replace("{{CSRF_TOKEN}}", self.ctx.csrf_token)
        self._send(200, rendered, "text/html; charset=utf-8")

    def _serve_asset(self, rel_name: str) -> None:
        if rel_name == "icon.png":
            assets_icon = get_assets_dir() / "icon.png"
            data = assets_icon.read_bytes() if assets_icon.is_file() else self.ctx.icon_png
            self._send(200, data, "image/png")
            return

        assets_root = get_assets_dir().resolve()
        candidate = (assets_root / rel_name).resolve()
        if assets_root not in candidate.parents:
            self._send(404, {"ok": False, "error": "not found"})
            return

        if candidate.is_file():
            if candidate.suffix == ".css":
                mime = "text/css; charset=utf-8"
            elif candidate.suffix == ".js":
                mime = "application/javascript; charset=utf-8"
            elif candidate.suffix == ".svg":
                mime = "image/svg+xml"
            else:
                guessed, _ = mimetypes.guess_type(candidate.name)
                mime = guessed or "application/octet-stream"
            self._send(200, candidate.read_bytes(), mime)
            return

        if rel_name == "dashboard.css":
            self._send(200, b"/* dashboard.css */\n", "text/css; charset=utf-8")
            return
        if rel_name == "dashboard.js":
            self._send(200, b"/* dashboard.js */\n", "application/javascript; charset=utf-8")
            return

        self._send(404, {"ok": False, "error": "not found"})

    def do_GET(self) -> None:
        parsed = urlsplit(self.path)
        route = parsed.path
        query = parse_qs(parsed.query)

        if route in ("/", "/index.html"):
            self._serve_index()
            return
        if route == "/favicon.ico":
            self._send(200, self.ctx.icon_ico, "image/x-icon")
            return
        if route == "/icon.png":
            self._send(200, self.ctx.icon_png, "image/png")
            return
        if route.startswith("/assets/"):
            self._serve_asset(route[len("/assets/") :])
            return

        if route == "/api/quota":
            self._send(200, self.ctx.quota_store.get())
        elif route == "/api/speed":
            self._send(200, self.ctx.speed_monitor.snapshot())
        elif route == "/api/settings":
            self._send(200, {**load_settings(self.ctx.data_dir), "demo": self.ctx.demo})
        elif route == "/api/router/status":
            self._send(200, self.ctx.router_client.status())
        elif route == "/api/router":
            force = query.get("force", ["0"])[0].lower() in ("1", "true", "yes")
            self._send(200, self.ctx.router_client.get_overview(force=force))
        elif route == "/api/export/usage":
            fmt = query.get("format", ["csv"])[0].lower()
            days_n = 60
            with contextlib.suppress(TypeError, ValueError):
                days_n = max(1, min(int(query.get("days", ["60"])[0]), 365))
            if fmt == "json":
                payload = self.ctx.usage_tracker.export_usage_json(days=days_n)
                self._send(
                    200,
                    payload,
                    "application/json; charset=utf-8",
                    {"Content-Disposition": 'attachment; filename="we-usage.json"'},
                )
            else:
                csv_text = self.ctx.usage_tracker.export_usage_csv(days=days_n)
                self._send(
                    200,
                    csv_text,
                    "text/csv; charset=utf-8",
                    {"Content-Disposition": 'attachment; filename="we-usage.csv"'},
                )
        elif route == "/api/show":
            if self.ctx.controller is not None and hasattr(self.ctx.controller, "show_main_window"):
                self.ctx.controller.show_main_window()
            self._send(200, {"ok": True})
        else:
            self._send(404, {"ok": False, "error": "not found"})

    def do_POST(self) -> None:
        data = self._read_json()
        if not self._check_csrf():
            self._send(403, {"ok": False, "error": "CSRF validation failed"})
            return

        route = urlsplit(self.path).path

        if route == "/api/login":
            try:
                res = self.ctx.we_client.login_begin(
                    str(data.get("landline", "")),
                    str(data.get("password", "")),
                )
                self._send(200, res)
            except WeApiError as e:
                self.ctx.we_client.set_status(e.kind, str(e))
                self._send(200, {"ok": False, "error": str(e), "kind": e.kind})
        elif route == "/api/captcha":
            try:
                res = self.ctx.we_client.login_submit_captcha(str(data.get("code", "")))
                self._send(200, res)
            except WeApiError as e:
                self._send(200, {"ok": False, "error": str(e), "kind": e.kind})
        elif route == "/api/captcha_reload":
            try:
                self._send(200, self.ctx.we_client.reload_captcha())
            except WeApiError as e:
                self._send(200, {"ok": False, "error": str(e), "kind": e.kind})
        elif route == "/api/refresh":
            self._send(200, self.ctx.we_client.refresh_saved(allow_captcha_prompt=True))
        elif route == "/api/logout":
            self.ctx.we_client.logout()
            self._send(200, {"ok": True})
        elif route == "/api/manual":
            try:
                total = float(data["total"])
                remain = float(data["remain"])
                if total <= 0 or remain < 0 or remain > total:
                    raise ValueError("invalid range")
            except (KeyError, TypeError, ValueError):
                self._send(
                    200,
                    {
                        "ok": False,
                        "error": "اكتب أرقام صح: المتبقي لازم يكون أقل من أو يساوي الإجمالي",
                    },
                )
                return
            used = round(total - remain, 2)
            rec = {
                "source": "manual",
                "name": "",
                "offer": f"باقة WE ({round(total)} GB)",
                "total": round(total, 2),
                "used": used,
                "remain": round(remain, 2),
                "expires": data.get("expires") or None,
                "days_left": None,
                "balance": None,
                "bundles": [],
                "synced_at": datetime.now().strftime("%Y-%m-%d %I:%M %p"),
                "pc_bytes_at_sync": self.ctx.usage_tracker.pc_total(),
            }
            self.ctx.usage_tracker.record_line(used, is_manual=True)
            saved = self.ctx.quota_store.save_record(rec)
            self._send(200, {**saved, "ok": True})
        elif route == "/api/settings":
            updated = save_settings(data, data_dir=self.ctx.data_dir, allow_registry=not self.ctx.demo)
            self._send(200, {"ok": True, **updated, "demo": self.ctx.demo})
        elif route == "/api/router/login":
            try:
                res = self.ctx.router_client.save_credentials(
                    str(data.get("url", "")),
                    str(data.get("username", "")),
                    str(data.get("password", "")),
                )
                self._send(200, {"ok": True, **res})
            except RouterError as e:
                self._send(200, {"ok": False, "error": str(e)})
        elif route == "/api/router/logout":
            self.ctx.router_client.disconnect()
            self._send(200, {"ok": True})
        elif route == "/api/router/band_speed":
            try:
                res = self.ctx.router_client.set_band_speed(
                    str(data.get("band", "")),
                    float(data.get("mbps", 0)),
                )
                self._send(200, {"ok": True, **res})
            except (RouterError, TypeError, ValueError) as e:
                self._send(200, {"ok": False, "error": str(e)})
        elif route == "/api/router/device_speed":
            try:
                res = self.ctx.router_client.set_device_speed(
                    str(data.get("mac", "")),
                    float(data.get("mbps", 0)),
                )
                self._send(200, {"ok": True, **res})
            except (RouterError, TypeError, ValueError) as e:
                self._send(200, {"ok": False, "error": str(e)})
        elif route == "/api/router/device_block":
            try:
                res = self.ctx.router_client.set_device_block(
                    str(data.get("mac", "")),
                    str(data.get("name", "")),
                    bool(data.get("block")),
                )
                self._send(200, {"ok": True, **res})
            except RouterError as e:
                self._send(200, {"ok": False, "error": str(e)})
        elif route == "/api/router/device_nickname":
            try:
                res = self.ctx.router_client.set_device_nickname(
                    str(data.get("mac", "")),
                    str(data.get("nickname", "")),
                )
                self._send(200, {"ok": True, **res})
            except (RouterError, ValueError) as e:
                self._send(200, {"ok": False, "error": str(e)})
        elif route == "/api/hide":
            self._send(200, {"ok": True})
            if self.ctx.controller is not None and hasattr(self.ctx.controller, "hide_main_window"):
                threading.Timer(0.1, self.ctx.controller.hide_main_window).start()
        elif route == "/api/ui_closed":
            self._send(200, {"ok": True})
            if self.ctx.controller is not None and hasattr(self.ctx.controller, "on_ui_closed"):
                self.ctx.controller.on_ui_closed()
        elif route == "/api/quit":
            self._send(200, {"ok": True})
            if self.ctx.controller is not None and hasattr(self.ctx.controller, "quit_app"):
                threading.Timer(0.15, self.ctx.controller.quit_app).start()
        else:
            self._send(404, {"ok": False, "error": "not found"})


def create_server(
    host: str = "127.0.0.1",
    port: int = 0,
    demo: bool = False,
    data_dir: str | Path | None = None,
    controller: Any = None,
) -> tuple[WEHttpServer, str, AppContext]:
    """Create and bind a localhost `WEHttpServer`, returning `(server, csrf_token, app_context)`."""
    resolved_dir = get_data_dir(data_dir)
    csrf_token = secrets.token_urlsafe(32)
    icon_png = generate_png_bytes(size=128)
    icon_ico = generate_ico_bytes()

    if demo:
        demo_tel = DemoTelemetry(data_dir=resolved_dir)
        demo_we = DemoWeClient(data_dir=resolved_dir, telemetry=demo_tel)
        demo_router = DemoRouterClient(data_dir=resolved_dir)
        ctx = AppContext(
            data_dir=resolved_dir,
            demo=True,
            csrf_token=csrf_token,
            we_client=demo_we,
            router_client=demo_router,
            speed_monitor=demo_tel,
            usage_tracker=demo_tel,
            quota_store=demo_we,
            icon_png=icon_png,
            icon_ico=icon_ico,
            controller=controller,
        )
    else:
        usage_tracker = UsageTracker(data_dir=resolved_dir)
        we_client = WeClient(data_dir=resolved_dir, usage_tracker=usage_tracker)
        quota_store = QuotaStore(
            data_dir=resolved_dir,
            usage_tracker=usage_tracker,
            we_client=we_client,
        )
        we_client.quota_store = quota_store
        router_client = HuaweiRouterClient(data_dir=resolved_dir)
        is_ui_active = (
            (lambda: bool(controller.is_ui_open()))
            if (controller is not None and hasattr(controller, "is_ui_open"))
            else None
        )
        speed_monitor = SpeedMonitor(usage_tracker=usage_tracker, is_ui_active=is_ui_active)
        ctx = AppContext(
            data_dir=resolved_dir,
            demo=False,
            csrf_token=csrf_token,
            we_client=we_client,
            router_client=router_client,
            speed_monitor=speed_monitor,
            usage_tracker=usage_tracker,
            quota_store=quota_store,
            icon_png=icon_png,
            icon_ico=icon_ico,
            controller=controller,
        )

    httpd = WEHttpServer((host, port), WERequestHandler)
    httpd.app_context = ctx
    return httpd, csrf_token, ctx
