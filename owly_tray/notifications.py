"""Native desktop notifications (org.freedesktop.Notifications) and FileManager1 reveal."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Union

from . import APP_ID, APP_TITLE
from .paths import get_app_icon_path

URGENCY_MAP = {"low": 0, "normal": 1, "critical": 2}


def reveal_in_file_manager(file_paths: Union[Path, Sequence[Path]]) -> None:
    """Open the desktop file manager (e.g. GNOME Files) and highlight one or more files."""
    if isinstance(file_paths, Path):
        targets = [file_paths.resolve()]
    else:
        targets = [Path(p).resolve() for p in file_paths if p]
    if not targets:
        return

    uris = [p.as_uri() for p in targets[:50]]
    try:
        from gi.repository import Gio, GLib

        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        bus.call_sync(
            "org.freedesktop.FileManager1",
            "/org/freedesktop/FileManager1",
            "org.freedesktop.FileManager1",
            "ShowItems",
            GLib.Variant("(ass)", (uris, "")),
            None,
            Gio.DBusCallFlags.NONE,
            3000,
            None,
        )
        return
    except Exception:
        pass

    try:
        subprocess.Popen(
            ["xdg-open", str(targets[0].parent)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except Exception:
        pass


def notify_fallback(title: str, body: str = "", urgency: str = "normal") -> None:
    """Fallback notification via notify-send when D-Bus session loop is unavailable."""
    try:
        cmd = [
            "notify-send",
            "--app-name",
            APP_TITLE,
            "--urgency",
            urgency,
            "--icon",
            get_app_icon_path(),
            title,
        ]
        if body:
            cmd.append(body)
        subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except Exception:
        pass


class NotificationManager:
    """Session D-Bus notifier supporting click actions without blocking subprocesses."""

    def __init__(self) -> None:
        self._bus = None
        self._actions: Dict[int, Callable[[str], None]] = {}
        try:
            from gi.repository import Gio

            self._bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            self._bus.signal_subscribe(
                "org.freedesktop.Notifications",
                "org.freedesktop.Notifications",
                "ActionInvoked",
                "/org/freedesktop/Notifications",
                None,
                Gio.DBusSignalFlags.NONE,
                self._on_action_invoked,
                None,
            )
            self._bus.signal_subscribe(
                "org.freedesktop.Notifications",
                "org.freedesktop.Notifications",
                "NotificationClosed",
                "/org/freedesktop/Notifications",
                None,
                Gio.DBusSignalFlags.NONE,
                self._on_notification_closed,
                None,
            )
        except Exception:
            self._bus = None

    def _on_action_invoked(
        self,
        _conn,
        _sender: str,
        _path: str,
        _iface: str,
        _signal: str,
        params,
        _user_data: object,
    ) -> None:
        notif_id, action_key = params.unpack()
        cb = self._actions.get(notif_id)
        if cb is not None:
            try:
                cb(action_key)
            except Exception:
                pass

    def _on_notification_closed(
        self,
        _conn,
        _sender: str,
        _path: str,
        _iface: str,
        _signal: str,
        params,
        _user_data: object,
    ) -> None:
        notif_id, _reason = params.unpack()
        self._actions.pop(notif_id, None)

    def send(
        self,
        title: str,
        body: str = "",
        urgency: str = "normal",
        actions: Optional[List[str]] = None,
        on_action: Optional[Callable[[str], None]] = None,
    ) -> None:
        from gi.repository import GLib

        GLib.idle_add(self._send_on_main, title, body, urgency, actions, on_action)

    def _send_on_main(
        self,
        title: str,
        body: str,
        urgency: str,
        actions: Optional[List[str]],
        on_action: Optional[Callable[[str], None]],
    ) -> bool:
        if self._bus is None:
            notify_fallback(title, body, urgency)
            return False

        from gi.repository import Gio, GLib

        icon = get_app_icon_path()
        hints = {
            "urgency": GLib.Variant("y", URGENCY_MAP.get(urgency, 1)),
            "desktop-entry": GLib.Variant("s", APP_ID),
        }
        try:
            res = self._bus.call_sync(
                "org.freedesktop.Notifications",
                "/org/freedesktop/Notifications",
                "org.freedesktop.Notifications",
                "Notify",
                GLib.Variant(
                    "(susssasa{sv}i)",
                    (
                        APP_TITLE,
                        0,
                        icon,
                        title,
                        body,
                        actions or [],
                        hints,
                        -1,
                    ),
                ),
                GLib.VariantType("(u)"),
                Gio.DBusCallFlags.NONE,
                3000,
                None,
            )
            notif_id = res.unpack()[0]
            if on_action is not None:
                if len(self._actions) > 100:
                    oldest_key = next(iter(self._actions))
                    self._actions.pop(oldest_key, None)
                self._actions[notif_id] = on_action
        except Exception:
            notify_fallback(title, body, urgency)
        return False
