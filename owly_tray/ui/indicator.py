"""Compatibility wrapper for AyatanaAppIndicator3 with fallback to AppIndicator3."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import gi

gi.require_version("Gtk", "3.0")


def _load_indicator_module():
    last_err: Optional[Exception] = None
    for ns in ("AyatanaAppIndicator3", "AppIndicator3"):
        try:
            gi.require_version(ns, "0.1")
            if ns == "AyatanaAppIndicator3":
                from gi.repository import AyatanaAppIndicator3 as mod
            else:
                from gi.repository import AppIndicator3 as mod
            return mod, ns
        except (ValueError, ImportError) as exc:
            last_err = exc
    raise RuntimeError(f"No AppIndicator3 library available: {last_err}")


_IndicatorMod, INDICATOR_BACKEND = _load_indicator_module()


class TrayIndicator:
    """Thin wrapper normalizing AyatanaAppIndicator3 and AppIndicator3."""

    def __init__(self, app_id: str, icon_name: str, icons_dir: Optional[Path] = None) -> None:
        self._indicator = _IndicatorMod.Indicator.new(
            app_id,
            icon_name,
            _IndicatorMod.IndicatorCategory.APPLICATION_STATUS,
        )
        if icons_dir is not None and icons_dir.is_dir():
            self._indicator.set_icon_theme_path(str(icons_dir))
        self._indicator.set_status(_IndicatorMod.IndicatorStatus.ACTIVE)

    def set_icon(self, icon_name: str, description: str) -> None:
        self._indicator.set_icon_full(icon_name, description)

    def set_menu(self, menu) -> None:
        self._indicator.set_menu(menu)
