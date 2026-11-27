"""User configuration and XDG autostart management."""

from __future__ import annotations

import json
import re
from typing import Any, Dict, Optional, Tuple

from . import APP_TITLE
from .paths import (
    AUTOSTART_DIR,
    AUTOSTART_FILE,
    CONFIG_DIR,
    CONFIG_FILE,
    DEFAULT_RECEIVE_DIR,
    SYSTEM_AUTOSTART_FILE,
    get_app_icon_path,
    get_exec_command,
)

# Matches `owly browse` lines such as:
#   de:f0:a5:a7:01:39 "Jane's iPhone" ([fe80::dcf0:a5ff:fea7:139%36]:8770)
BROWSE_QUOTED_RE = re.compile(r'^\s*(\S+)\s+"([^"]+)"(?:\s+\(([^)]+)\))?')
BROWSE_MAC_RE = re.compile(r"^\s*([0-9a-fA-F]{2}(?::[0-9a-fA-F]{2}){5})\b")


def parse_browse_line(line: str) -> Optional[Tuple[str, str]]:
    """Return (target_for_owly_send, display_label) for a single `owly browse` line."""
    text = line.strip()
    if not text:
        return None
    low = text.lower()
    if low.startswith(("browsing", "looking for", "trying awdl", "no ", "owly:")):
        return None

    m = BROWSE_QUOTED_RE.match(text)
    if m:
        ident, name = m.group(1), m.group(2).strip()
        if name:
            return name, f"{name}  ({ident})"

    m_mac = BROWSE_MAC_RE.match(text)
    if m_mac:
        mac = m_mac.group(1)
        return mac, mac

    return None


def sanitize_target(raw: str) -> str:
    """Extract a clean device name/MAC if raw looks like an unparsed `owly browse` line."""
    text = (raw or "").strip()
    if not text:
        return ""
    parsed = parse_browse_line(text)
    if parsed is not None:
        return parsed[0]
    return text


def load_config() -> Dict[str, Any]:
    defaults: Dict[str, Any] = {
        "receive_dir": str(DEFAULT_RECEIVE_DIR),
        "device_name": "",
        "auto_accept": True,
        "last_target": "",
        "language": "auto",
    }
    if CONFIG_FILE.exists():
        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                defaults.update(data)
        except Exception:
            pass

    if defaults.get("language") not in ("auto", "vi", "en"):
        defaults["language"] = "auto"

    cleaned_target = sanitize_target(str(defaults.get("last_target", "")))
    if cleaned_target != defaults.get("last_target", ""):
        defaults["last_target"] = cleaned_target
        try:
            save_config(defaults)
        except Exception:
            pass
    return defaults


def save_config(cfg: Dict[str, Any]) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(
        json.dumps(cfg, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def desktop_entry_contents() -> str:
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Name={APP_TITLE}\n"
        "Comment=AirDrop top bar tray for Linux (Owly)\n"
        f"Exec={get_exec_command()}\n"
        f"Icon={get_app_icon_path()}\n"
        "Terminal=false\n"
        "Categories=Network;FileTransfer;\n"
        "X-GNOME-Autostart-enabled=true\n"
    )


def is_autostart_enabled() -> bool:
    if AUTOSTART_FILE.exists():
        try:
            content = AUTOSTART_FILE.read_text(encoding="utf-8")
            lines = {ln.strip().lower() for ln in content.splitlines()}
            if "hidden=true" in lines or "x-gnome-autostart-enabled=false" in lines:
                return False
            return True
        except Exception:
            return True
    return SYSTEM_AUTOSTART_FILE.exists()


def set_autostart_enabled(enabled: bool) -> None:
    if enabled:
        AUTOSTART_DIR.mkdir(parents=True, exist_ok=True)
        AUTOSTART_FILE.write_text(desktop_entry_contents(), encoding="utf-8")
    elif SYSTEM_AUTOSTART_FILE.exists():
        AUTOSTART_DIR.mkdir(parents=True, exist_ok=True)
        AUTOSTART_FILE.write_text(
            "[Desktop Entry]\n"
            "Type=Application\n"
            f"Name={APP_TITLE}\n"
            "Hidden=true\n"
            "X-GNOME-Autostart-enabled=false\n",
            encoding="utf-8",
        )
    else:
        AUTOSTART_FILE.unlink(missing_ok=True)
