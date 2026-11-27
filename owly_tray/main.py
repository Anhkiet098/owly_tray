"""Application entrypoint with CLI controls (start/stop/restart/status), preflight, and single-instance lock."""

from __future__ import annotations

import argparse
import atexit
import fcntl
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional

from . import APP_TITLE, __version__
from .config import load_config
from .i18n import set_language, t
from .notifications import notify_fallback
from .paths import get_exec_command
from .preflight import check_gtk_and_indicator, check_runtime_binaries, fail_cli


def get_lock_path() -> Path:
    runtime_dir = Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp")
    return runtime_dir / f"owly-tray-{os.getuid()}.lock"


def get_running_pid() -> Optional[int]:
    """Return PID of an active owly-tray instance if the lock is currently held."""
    lock_path = get_lock_path()
    if not lock_path.exists():
        return None
    try:
        with open(lock_path, "r+", encoding="utf-8") as fh:
            try:
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
                return None
            except BlockingIOError:
                raw = fh.read().strip()
                return int(raw) if raw.isdigit() else -1
    except Exception:
        return None


def acquire_single_instance_lock() -> Optional[object]:
    lock_path = get_lock_path()
    fh = open(lock_path, "w", encoding="utf-8")
    try:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        fh.write(str(os.getpid()))
        fh.flush()
        return fh
    except BlockingIOError:
        fh.close()
        return None


def cmd_status() -> int:
    pid = get_running_pid()
    if pid is None:
        print("owly-tray: stopped")
        return 3
    print(f"owly-tray: running (pid={pid})")
    return 0


def cmd_stop() -> int:
    pid = get_running_pid()
    if pid is None:
        print("owly-tray: not running")
        return 0
    if pid > 0:
        try:
            os.kill(pid, signal.SIGINT)
        except ProcessLookupError:
            print("owly-tray: stopped")
            return 0
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            if get_running_pid() is None:
                print("owly-tray: stopped")
                return 0
            time.sleep(0.15)
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    print("owly-tray: stopped")
    return 0


def cmd_start() -> int:
    existing = get_running_pid()
    if existing is not None:
        print(f"owly-tray: already running (pid={existing})")
        return 0

    entry = Path(sys.argv[0]).resolve()
    cmd = ["/usr/bin/python3", str(entry)] if entry.is_file() else ["/usr/bin/python3", "-m", "owly_tray.main"]

    if shutil.which("systemd-run"):
        unit_name = f"owly-tray-{os.getpid()}"
        proc = subprocess.run(
            [
                "systemd-run",
                "--user",
                "--unit",
                unit_name,
                "--description",
                APP_TITLE,
                "--collect",
                "--quiet",
                *cmd,
            ],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            return fail_cli(proc.stderr.strip() or "Failed to launch via systemd-run")
    else:
        subprocess.Popen(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            close_fds=True,
        )

    deadline = time.monotonic() + 4.0
    while time.monotonic() < deadline:
        pid = get_running_pid()
        if pid is not None:
            print(f"owly-tray: started (pid={pid})")
            return 0
        time.sleep(0.15)

    return fail_cli("owly-tray did not stay running; check ~/.cache/owly-tray/owly-tray.log")


def run_tray() -> int:
    cfg = load_config()
    set_language(cfg.get("language", "auto"))

    ok, err = check_gtk_and_indicator()
    if not ok:
        return fail_cli(err)

    import gi

    gi.require_version("Gtk", "3.0")
    from gi.repository import GLib, Gtk

    try:
        from gi.repository import GLibUnix
    except ImportError:
        GLibUnix = None

    missing_bins = check_runtime_binaries()
    if "owly" in missing_bins:
        from .ui.dialogs import show_error_dialog

        show_error_dialog(t("err_owly_missing_title"), t("err_owly_missing_body"))
        return fail_cli("Missing required binary: owly")

    lock_handle = acquire_single_instance_lock()
    if lock_handle is None:
        notify_fallback(APP_TITLE, t("notif_already_running"))
        return 0

    from .ui.app import OwlyTrayApp

    app = OwlyTrayApp()
    atexit.register(app.cleanup)

    if GLibUnix is not None and hasattr(GLibUnix, "signal_add"):
        GLibUnix.signal_add(GLib.PRIORITY_DEFAULT, signal.SIGINT, app.on_quit)
        GLibUnix.signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, app.on_quit)
    else:
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGINT, app.on_quit)
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, app.on_quit)

    Gtk.main()
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="owly-tray",
        description="GNOME top bar tray indicator for Owly AirDrop.",
    )
    parser.add_argument(
        "command",
        nargs="?",
        choices=("run", "start", "stop", "restart", "status"),
        default="run",
        help="Optional control command (default: run in foreground)",
    )
    parser.add_argument(
        "-V",
        "--version",
        action="version",
        version=f"owly-tray {__version__}",
    )
    args = parser.parse_args(argv)

    if args.command == "status":
        return cmd_status()
    if args.command == "stop":
        return cmd_stop()
    if args.command == "start":
        return cmd_start()
    if args.command == "restart":
        cmd_stop()
        return cmd_start()
    return run_tray()


if __name__ == "__main__":
    sys.exit(main())
