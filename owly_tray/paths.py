"""Path resolution for both development checkouts and system installs (/usr/share)."""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Optional

from . import APP_ID

PACKAGE_DIR = Path(__file__).resolve().parent
REPO_ROOT = PACKAGE_DIR.parent

CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config")) / APP_ID
CONFIG_FILE = CONFIG_DIR / "config.json"

CACHE_DIR = Path(os.environ.get("XDG_CACHE_HOME") or (Path.home() / ".cache")) / APP_ID
LOG_FILE = CACHE_DIR / f"{APP_ID}.log"

AUTOSTART_DIR = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config")) / "autostart"
AUTOSTART_FILE = AUTOSTART_DIR / f"{APP_ID}.desktop"
SYSTEM_AUTOSTART_FILE = Path("/etc/xdg/autostart") / f"{APP_ID}.desktop"

DEFAULT_RECEIVE_DIR = Path.home() / "Downloads" / "AirDrop"

ICON_IDLE = "owly-idle-symbolic"
ICON_ACTIVE = "owly-active"
ICON_BUSY = "owly-busy"
ICON_APP_NAME = "owly-app.svg"


def find_icons_dir() -> Optional[Path]:
    """Locate the icons directory across dev, user, and system install layouts."""
    candidates = []
    env_dir = os.environ.get("OWLY_TRAY_DATA_DIR")
    if env_dir:
        candidates.append(Path(env_dir) / "icons")
    candidates.extend(
        [
            REPO_ROOT / "icons",
            Path("/usr/share") / APP_ID / "icons",
            Path("/usr/local/share") / APP_ID / "icons",
            Path.home() / ".local" / "share" / APP_ID / "icons",
        ]
    )
    for path in candidates:
        if path.is_dir():
            return path
    return None


def get_app_icon_path() -> str:
    """Return absolute path to owly-app.svg or a standard fallback icon name."""
    icons_dir = find_icons_dir()
    if icons_dir is not None:
        candidate = icons_dir / ICON_APP_NAME
        if candidate.exists():
            return str(candidate)
    return "network-wireless"


def get_exec_command() -> str:
    """Return the best Exec= command for .desktop and autostart entries."""
    for candidate in (Path("/usr/bin") / APP_ID, Path.home() / ".local" / "bin" / APP_ID):
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)

    dev_bin = REPO_ROOT / "bin" / APP_ID
    if dev_bin.is_file():
        return f'/usr/bin/python3 "{dev_bin}"'

    found = shutil.which(APP_ID)
    if found:
        return found

    return "/usr/bin/python3 -m owly_tray.main"
