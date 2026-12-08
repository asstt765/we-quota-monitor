"""Command-line interface for `we-monitor` / `python -m we_monitor`."""

from __future__ import annotations

import argparse
import contextlib
import sys
import threading
import time
import traceback
import webbrowser
from pathlib import Path

import requests

from we_monitor import __version__
from we_monitor.config import data_paths, get_data_dir
from we_monitor.demo import DemoTelemetry
from we_monitor.server import create_server
from we_monitor.telemetry import UsageTracker
from we_monitor.tray import (
    DesktopController,
    acquire_single_instance,
    ensure_std_streams,
    read_instance_info,
    run_ui_child,
    show_already_running_alert,
    write_instance_info,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="we-monitor",
        description="WE Quota Monitor — Privacy-first Telecom Egypt (WE) quota, speed & Huawei router dashboard.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"we-quota-monitor {__version__}",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run in zero-network interactive demo mode with simulated WE quota, speed, and Huawei router.",
    )
    parser.add_argument(
        "--browser",
        action="store_true",
        help="Serve the dashboard in your default web browser instead of system tray + pywebview.",
    )
    parser.add_argument(
        "--no-open",
        action="store_true",
        help="Do not automatically launch a browser tab or UI window on startup.",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="Localhost TCP port to bind (default: 8765 in --browser mode, 0 ephemeral in tray mode).",
    )
    parser.add_argument(
        "--data-dir",
        type=str,
        default=None,
        help="Override the application data directory (or set WE_MONITOR_HOME).",
    )
    parser.add_argument(
        "--minimized",
        action="store_true",
        help="Start silently minimized in the system tray.",
    )
    parser.add_argument(
        "--tray",
        action="store_true",
        help="Run in system tray daemon mode.",
    )
    parser.add_argument(
        "--export-csv",
        type=str,
        default=None,
        metavar="FILE",
        help="Export daily usage history to a UTF-8 BOM CSV file ('-' for stdout) and exit.",
    )
    parser.add_argument(
        "--ui",
        nargs="?",
        const="",
        default=None,
        metavar="URL",
        help="Internal flag: launch the isolated on-demand pywebview UI window for URL.",
    )
    return parser


def _handle_export_csv(target: str, *, demo: bool, data_dir: Path) -> int:
    if demo:
        csv_text = DemoTelemetry(data_dir=data_dir).export_usage_csv(days=7)
    else:
        csv_text = UsageTracker(data_dir=data_dir).export_usage_csv(days=60)

    if target.strip() == "-":
        sys.stdout.write(csv_text)
        sys.stdout.flush()
    else:
        out_path = Path(target).expanduser().resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(csv_text, encoding="utf-8")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Run the WE Quota Monitor CLI entry point."""
    ensure_std_streams()
    parser = build_parser()
    args = parser.parse_args(argv)
    resolved_dir = get_data_dir(args.data_dir)

    if args.ui is not None:
        return run_ui_child(args.ui, data_dir=resolved_dir)

    if args.export_csv is not None:
        return _handle_export_csv(args.export_csv, demo=bool(args.demo), data_dir=resolved_dir)

    browser_mode = bool(args.browser)
    start_minimized = bool(args.minimized or args.tray or args.no_open)

    if not browser_mode and not args.demo and args.data_dir is None:
        mutex_name = "WEMonitor_SingleInstance"
        if not acquire_single_instance(mutex_name):
            inst = read_instance_info(resolved_dir)
            existing_url = inst.get("url", "")
            if existing_url:
                with contextlib.suppress(Exception):
                    r = requests.get(f"{existing_url}/api/show", timeout=3)
                    r.raise_for_status()
                    return 0
            show_already_running_alert()
            return 1

    controller = DesktopController(data_dir=resolved_dir)
    controller.browser_mode = browser_mode

    host = "127.0.0.1"
    if args.port is not None:
        server, csrf_token, ctx = create_server(
            host=host,
            port=args.port,
            demo=bool(args.demo),
            data_dir=resolved_dir,
            controller=controller,
        )
    elif browser_mode:
        try:
            server, csrf_token, ctx = create_server(
                host=host,
                port=8765,
                demo=bool(args.demo),
                data_dir=resolved_dir,
                controller=controller,
            )
        except OSError:
            server, csrf_token, ctx = create_server(
                host=host,
                port=0,
                demo=bool(args.demo),
                data_dir=resolved_dir,
                controller=controller,
            )
    else:
        server, csrf_token, ctx = create_server(
            host=host,
            port=0,
            demo=bool(args.demo),
            data_dir=resolved_dir,
            controller=controller,
        )

    actual_port = int(server.server_address[1])
    url = f"http://{host}:{actual_port}"
    controller.bind(url, ctx)
    write_instance_info(resolved_dir, url, csrf_token)
    ctx.start_background()

    if browser_mode:
        ctx.router_client.warmup_async()
        mode_tag = " [DEMO MODE]" if args.demo else ""
        print(f"WE Quota Monitor v{__version__}{mode_tag} running at {url}  (Ctrl+C to stop)", flush=True)
        if not args.no_open:
            threading.Timer(0.6, lambda: webbrowser.open(url)).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            ctx.stop_background()
            server.server_close()
        return 0

    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        controller.run_tray_forever(start_minimized=start_minimized)
    except Exception:
        err_log = data_paths(resolved_dir)["error_log"]
        with contextlib.suppress(OSError):
            err_log.write_text(traceback.format_exc(), encoding="utf-8")
        print(f"WE Quota Monitor fallback browser mode at {url}", flush=True)
        if not args.no_open:
            webbrowser.open(url)
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            pass
    finally:
        ctx.stop_background()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
