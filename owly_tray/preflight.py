"""Startup dependency & GNOME environment preflight checks."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from typing import List, Optional, Tuple

KNOWN_TRAY_EXTENSIONS = (
    "ubuntu-appindicators@ubuntu.com",
    "appindicatorsupport@rgcjonas.gmail.com",
    "trayIconsReloaded@selfmade.pl",
)


def check_gtk_and_indicator() -> Tuple[bool, str]:
    """Verify PyGObject, GTK 3, and AyatanaAppIndicator3 / AppIndicator3 are importable."""
    try:
        import gi
    except ImportError:
        return (
            False,
            "Missing Python GTK bindings (PyGObject).\n"
            "Install on Ubuntu/Debian:\n"
            "  sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-ayatanaappindicator3-0.1",
        )

    try:
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk  # noqa: F401
    except (ImportError, ValueError):
        return (
            False,
            "Missing GTK 3 typelib.\n"
            "Install on Ubuntu/Debian:\n"
            "  sudo apt install gir1.2-gtk-3.0",
        )

    has_indicator = False
    for ns in ("AyatanaAppIndicator3", "AppIndicator3"):
        try:
            gi.require_version(ns, "0.1")
            has_indicator = True
            break
        except ValueError:
            continue

    if not has_indicator:
        return (
            False,
            "Missing AppIndicator3 typelib (neither AyatanaAppIndicator3 nor AppIndicator3 found).\n"
            "Install on Ubuntu/Debian:\n"
            "  sudo apt install gir1.2-ayatanaappindicator3-0.1",
        )

    return True, ""


def check_runtime_binaries() -> List[str]:
    """Return list of missing external commands required at runtime."""
    missing: List[str] = []
    for binary in ("owly", "ip"):
        if shutil.which(binary) is None:
            missing.append(binary)
    return missing


def is_gnome_tray_extension_missing() -> bool:
    """Return True if running under GNOME Shell and no known tray extension is enabled."""
    desktop = (os.environ.get("XDG_CURRENT_DESKTOP") or "").upper()
    if "GNOME" not in desktop:
        return False
    if shutil.which("gnome-extensions") is None:
        return False
    try:
        out = subprocess.check_output(
            ["gnome-extensions", "list", "--enabled"],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=3,
        )
        enabled = {ln.strip() for ln in out.splitlines() if ln.strip()}
        return not any(ext in enabled for ext in KNOWN_TRAY_EXTENSIONS)
    except Exception:
        return False


def fail_cli(message: str) -> int:
    print(f"owly-tray: {message}", file=sys.stderr)
    return 1
