"""Lightweight split-process system tray daemon and on-demand `pywebview` UI child window."""

from __future__ import annotations

import contextlib
import ctypes
import io
import json
import os
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path
from typing import TYPE_CHECKING, Any

import requests

from we_monitor.config import (
    data_paths,
    is_autostart_enabled,
    load_settings,
    set_autostart,
)
from we_monitor.icon_gen import generate_png_bytes

if TYPE_CHECKING:
    from we_monitor.server import AppContext

WINDOW_TITLE = "WE Monitor — باقة الإنترنت والسرعة"


def ensure_std_streams() -> None:
    """Ensure `sys.stdout` and `sys.stderr` are valid streams when frozen with PyInstaller `--windowed`."""
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115


def trim_working_set() -> None:
    """Release unused process pages back to Windows while idling in the system tray."""
    if sys.platform != "win32":
        return
    with contextlib.suppress(Exception):
        handle = ctypes.windll.kernel32.GetCurrentProcess()
        ctypes.windll.kernel32.SetProcessWorkingSetSize(
            handle,
            ctypes.c_size_t(-1),
            ctypes.c_size_t(-1),
        )


def focus_existing_window() -> bool:
    """Bring an existing `pywebview` window to the foreground on Windows."""
    if sys.platform != "win32":
        return False
    with contextlib.suppress(Exception):
        hwnd = ctypes.windll.user32.FindWindowW(None, WINDOW_TITLE)
        if hwnd:
            ctypes.windll.user32.ShowWindow(hwnd, 9)  # SW_RESTORE
            ctypes.windll.user32.SetForegroundWindow(hwnd)
            return True
    return False


def acquire_single_instance(name: str = "WEMonitor_SingleInstance") -> bool:
    """Acquire a Windows named mutex to prevent duplicate tray daemons; returns True on POSIX."""
    if sys.platform != "win32":
        return True
    with contextlib.suppress(Exception):
        ctypes.windll.kernel32.CreateMutexW(None, False, name)
        return ctypes.windll.kernel32.GetLastError() != 183
    return True


def show_already_running_alert() -> None:
    if sys.platform != "win32":
        return
    with contextlib.suppress(Exception):
        ctypes.windll.user32.MessageBoxW(
            None,
            "برنامج WE Monitor شغال بالفعل بس مش بيرد.\nاقفله من Task Manager (WEMonitor.exe) وافتحه تاني.",
            "WE Monitor",
            0x30,
        )


def write_instance_info(data_dir: str | Path | None, url: str, token: str) -> None:
    """Write `instance.json` (`{url, token}`) and `port.txt` into `data_dir` atomically."""
    paths = data_paths(data_dir)
    inst_file = paths["instance"]
    inst_tmp = inst_file.with_suffix(".json.tmp")
    inst_tmp.write_text(
        json.dumps({"url": url, "token": token}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    os.replace(inst_tmp, inst_file)
    paths["port"].write_text(url, encoding="utf-8")


def read_instance_info(data_dir: str | Path | None = None) -> dict[str, str]:
    """Read `{url, token}` from `instance.json` (falling back to `port.txt` for URL if needed)."""
    paths = data_paths(data_dir)
    inst_file = paths["instance"]
    if inst_file.is_file():
        with contextlib.suppress(Exception):
            parsed = json.loads(inst_file.read_text(encoding="utf-8"))
            if isinstance(parsed, dict):
                return {
                    "url": str(parsed.get("url") or ""),
                    "token": str(parsed.get("token") or ""),
                }
    if paths["port"].is_file():
        with contextlib.suppress(Exception):
            return {"url": paths["port"].read_text(encoding="utf-8").strip(), "token": ""}
    return {"url": "", "token": ""}


def run_ui_child(url: str, data_dir: str | Path | None = None) -> int:
    """Launch isolated `pywebview` window and notify daemon `/api/ui_closed` with CSRF headers on close."""
    ensure_std_streams()
    inst = read_instance_info(data_dir)
    target_url = (url or inst.get("url") or "").strip().rstrip("/")
    token = inst.get("token", "")
    if not target_url:
        return 1

    try:
        import webview
    except ImportError:
        webbrowser.open(target_url)
        return 0

    webview.create_window(
        WINDOW_TITLE,
        target_url,
        width=1160,
        height=840,
        min_size=(360, 620),
        background_color="#0b0718",
    )
    webview.start()

    headers: dict[str, str] = {"X-Requested-With": "WEMonitor"}
    if token:
        headers["X-WE-Token"] = token
    with contextlib.suppress(Exception):
        requests.post(f"{target_url}/api/ui_closed", json={}, headers=headers, timeout=2)
    return 0


class DesktopController:
    """Coordinate the lightweight `pystray` background icon and on-demand `pywebview` child process."""

    def __init__(self, url: str = "", data_dir: Path | None = None) -> None:
        self.url = url
        self.data_dir = data_dir
        self.ctx: AppContext | None = None
        self.ui_proc: subprocess.Popen[bytes] | None = None
        self.ui_lock = threading.Lock()
        self.tray: Any = None
        self.quit_flag = False
        self.notified_tray = False
        self.intentional_hide = False
        self.browser_mode = False

    def bind(self, url: str, ctx: AppContext) -> None:
        self.url = url
        self.ctx = ctx
        self.data_dir = ctx.data_dir

    def is_ui_open(self) -> bool:
        if self.browser_mode:
            return True
        proc = self.ui_proc
        return proc is not None and proc.poll() is None

    def _ui_command(self) -> list[str]:
        args: list[str] = []
        if self.data_dir is not None:
            args.extend(["--data-dir", str(self.data_dir)])
        args.extend(["--ui", self.url])
        if getattr(sys, "frozen", False):
            return [sys.executable, *args]
        return [sys.executable, "-m", "we_monitor", *args]

    def show_main_window(self) -> None:
        if not self.url:
            return
        if self.ctx is not None:
            self.ctx.router_client.warmup_async()
        if self.browser_mode:
            webbrowser.open(self.url)
            return

        with self.ui_lock:
            if self.ui_proc is not None and self.ui_proc.poll() is None:
                focus_existing_window()
                return
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            try:
                proc = subprocess.Popen(self._ui_command(), creationflags=flags)
            except Exception:
                webbrowser.open(self.url)
                return
            self.ui_proc = proc

        def _watch_child(p: subprocess.Popen[bytes]) -> None:
            p.wait()
            with self.ui_lock:
                if self.ui_proc is p:
                    self.ui_proc = None
            trim_working_set()
            if not self.quit_flag and not self.notified_tray and self.tray is not None:
                self.notified_tray = True
                with contextlib.suppress(Exception):
                    self.tray.notify(
                        "البرنامج شغال في الخلفية بخفّة بجانب الساعة — اضغط على الأيقونة لفتحه.",
                        "WE Monitor",
                    )

        threading.Thread(target=_watch_child, args=(proc,), daemon=True).start()

    def hide_main_window(self) -> None:
        self.intentional_hide = True
        with self.ui_lock:
            proc = self.ui_proc
        if proc is not None and proc.poll() is None:
            if sys.platform == "win32":
                with contextlib.suppress(Exception):
                    hwnd = ctypes.windll.user32.FindWindowW(None, WINDOW_TITLE)
                    if hwnd:
                        ctypes.windll.user32.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE
                        try:
                            proc.wait(timeout=3)
                        except subprocess.TimeoutExpired:
                            proc.terminate()
                    else:
                        proc.terminate()
            else:
                with contextlib.suppress(Exception):
                    proc.terminate()
        trim_working_set()

    def on_ui_closed(self) -> None:
        was_hide = self.intentional_hide
        self.intentional_hide = False
        if not was_hide and not load_settings(self.data_dir).get("minimize_to_tray", True):
            threading.Timer(0.15, self.quit_app).start()

    def quit_app(self) -> None:
        self.quit_flag = True
        if self.ctx is not None:
            self.ctx.stop_background()
        threading.Timer(0.6, lambda: os._exit(0)).start()
        with contextlib.suppress(Exception):
            self.hide_main_window()
        if self.tray is not None:
            with contextlib.suppress(Exception):
                self.tray.visible = False
                self.tray.stop()
        os._exit(0)

    def run_tray_forever(self, *, start_minimized: bool = False) -> None:
        import pystray
        from PIL import Image

        ensure_std_streams()
        png_bytes = self.ctx.icon_png if self.ctx is not None else generate_png_bytes(size=64)
        img = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
        img.thumbnail((64, 64))

        def _on_refresh(_icon: Any, _item: Any) -> None:
            if self.ctx is not None:
                threading.Thread(
                    target=self.ctx.we_client.refresh_saved,
                    args=(True,),
                    daemon=True,
                ).start()

        items: list[Any] = [
            pystray.MenuItem("فتح WE Monitor", lambda _i, _m: self.show_main_window(), default=True),
            pystray.MenuItem("تحديث الباقة الآن", _on_refresh),
        ]
        if sys.platform == "win32":
            items.extend(
                [
                    pystray.Menu.SEPARATOR,
                    pystray.MenuItem(
                        "تشغيل تلقائي مع ويندوز",
                        lambda _i, _m: set_autostart(not is_autostart_enabled()),
                        checked=lambda _m: is_autostart_enabled(),
                    ),
                ]
            )
        items.extend(
            [
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("إغلاق نهائياً", lambda _i, _m: self.quit_app()),
            ]
        )

        tray = pystray.Icon("WEMonitor", img, "WE Monitor — يعمل في الخلفية", pystray.Menu(*items))
        self.tray = tray

        def _tooltip_loop() -> None:
            while not self.quit_flag:
                time.sleep(5.0)
                if self.ctx is None:
                    continue
                with contextlib.suppress(Exception):
                    q = self.ctx.quota_store.get().get("quota")
                    sp = self.ctx.speed_monitor.snapshot()
                    today_gb = sp.get("today_line_gb") or sp.get("today_pc_gb") or 0.0
                    if q:
                        tip = (
                            f"WE Monitor\nمتبقي: {q['remain']:.1f} GB | اليوم: {today_gb:.2f} GB\n"
                            f"↓ {sp['down_mbps']:.1f}  ↑ {sp['up_mbps']:.1f} Mbps"
                        )
                    else:
                        tip = (
                            f"WE Monitor\nاليوم (الجهاز): {sp.get('today_pc_gb', 0.0):.2f} GB\n"
                            f"↓ {sp['down_mbps']:.1f}  ↑ {sp['up_mbps']:.1f} Mbps"
                        )
                    tray.title = tip[:126]

        threading.Thread(target=_tooltip_loop, daemon=True).start()
        if not start_minimized:
            threading.Timer(0.25, self.show_main_window).start()
        else:
            threading.Timer(1.5, trim_working_set).start()
        tray.run()
