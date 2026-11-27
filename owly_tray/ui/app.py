"""Main GNOME top bar tray application orchestrating UI and OwlyService."""

from __future__ import annotations

import os
import socket
import subprocess
import threading
from pathlib import Path
from typing import List, Optional

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

from .. import APP_ID, __version__
from ..config import load_config, save_config
from ..i18n import set_language, t
from ..logging_utils import LogStore
from ..notifications import NotificationManager, reveal_in_file_manager
from ..owly_service import OwlyService
from ..paths import ICON_ACTIVE, ICON_BUSY, ICON_IDLE, LOG_FILE, find_icons_dir
from ..preflight import is_gnome_tray_extension_missing
from .dialogs import (
    LogViewerWindow,
    choose_files_dialog,
    open_settings_dialog,
    prompt_accept_dialog,
    prompt_send_target_dialog,
)
from .indicator import INDICATOR_BACKEND, TrayIndicator


class OwlyTrayApp:
    def __init__(self) -> None:
        self.cfg = load_config()
        set_language(self.cfg.get("language", "auto"))

        self.logs = LogStore()
        self.notifier = NotificationManager()
        self.service = OwlyService(
            log_store=self.logs,
            on_radio_dropped=self._handle_radio_dropped,
            on_receive_dropped=self._handle_receive_dropped,
            on_accept_prompt=self._handle_accept_prompt,
            on_transfer_started=self._handle_transfer_started,
            on_files_received=self._handle_files_received,
            on_transfer_cancelled=self._handle_transfer_cancelled,
        )

        self.busy_key: Optional[str] = None
        self.receiving_from: Optional[str] = None
        self._updating_ui: bool = False
        self._log_viewer: Optional[LogViewerWindow] = None

        icons_dir = find_icons_dir()
        self.indicator = TrayIndicator(APP_ID, ICON_IDLE, icons_dir=icons_dir)

        self._build_menu()
        self._update_ui()

        self.logs.append(
            f"Started Owly Tray v{__version__} (backend={INDICATOR_BACKEND}, icons={icons_dir}, log={LOG_FILE})"
        )
        self._run_doctor_async()
        self._check_gnome_tray_async()

    # ------------------------------------------------------------------
    # Menu & UI state
    # ------------------------------------------------------------------
    def _build_menu(self) -> None:
        menu = Gtk.Menu()

        self.status_item = Gtk.MenuItem(label=t("status_off"))
        self.status_item.set_sensitive(False)
        menu.append(self.status_item)

        menu.append(Gtk.SeparatorMenuItem())

        self.receive_item = Gtk.CheckMenuItem(label=t("menu_receive"))
        self.receive_item.connect("toggled", self.on_toggle_receive)
        menu.append(self.receive_item)

        menu.append(Gtk.SeparatorMenuItem())

        self.send_file_item = Gtk.MenuItem(label=t("menu_send_files"))
        self.send_file_item.connect("activate", self.on_send_files)
        menu.append(self.send_file_item)

        menu.append(Gtk.SeparatorMenuItem())

        open_dir_item = Gtk.MenuItem(label=t("menu_open_dir"))
        open_dir_item.connect("activate", self.on_open_receive_dir)
        menu.append(open_dir_item)

        settings_item = Gtk.MenuItem(label=t("menu_settings"))
        settings_item.connect("activate", self.on_open_settings)
        menu.append(settings_item)

        logs_item = Gtk.MenuItem(label=t("menu_logs"))
        logs_item.connect("activate", self.on_open_logs)
        menu.append(logs_item)

        menu.append(Gtk.SeparatorMenuItem())

        quit_item = Gtk.MenuItem(label=t("menu_quit"))
        quit_item.connect("activate", self.on_quit)
        menu.append(quit_item)

        menu.show_all()
        self.indicator.set_menu(menu)

    def _update_ui(self) -> bool:
        self._updating_ui = True
        try:
            self.receive_item.set_active(self.service.receive_enabled)
            is_busy = self.busy_key is not None
            self.send_file_item.set_sensitive(not is_busy)
            self.receive_item.set_sensitive(not is_busy)

            if self.busy_key:
                label = t(self.busy_key)
                self.status_item.set_label(f"◐ {label}")
                self.indicator.set_icon(ICON_BUSY, label)
            elif self.service.receive_enabled and self.receiving_from:
                text = t("status_receiving", sender=self.receiving_from)
                self.status_item.set_label(text)
                self.indicator.set_icon(ICON_BUSY, text)
            elif self.service.receive_enabled:
                text = (
                    t("status_on_exclusive")
                    if self.service.exclusive_mode
                    else t("status_on")
                )
                self.status_item.set_label(text)
                self.indicator.set_icon(ICON_ACTIVE, text)
            else:
                self.status_item.set_label(t("status_off"))
                self.indicator.set_icon(ICON_IDLE, t("tooltip_off"))
        finally:
            self._updating_ui = False
        return False

    def _run_doctor_async(self) -> None:
        def worker() -> None:
            self.service.run_doctor()
            GLib.idle_add(self._update_ui)

        threading.Thread(target=worker, daemon=True).start()

    def _check_gnome_tray_async(self) -> None:
        def worker() -> None:
            if is_gnome_tray_extension_missing():
                self.logs.append("[preflight] GNOME AppIndicator extension appears disabled.")
                self.notifier.send(
                    t("warn_gnome_tray_title"),
                    t("warn_gnome_tray_body"),
                    urgency="normal",
                )

        threading.Thread(target=worker, daemon=True).start()

    # ------------------------------------------------------------------
    # OwlyService event callbacks (called from worker threads)
    # ------------------------------------------------------------------
    def _handle_radio_dropped(self, last_line: str) -> None:
        self.receiving_from = None
        GLib.idle_add(self._update_ui)
        self.notifier.send(
            t("notif_radio_dropped_title"),
            last_line or t("notif_radio_dropped_body"),
            urgency="critical",
        )

    def _handle_receive_dropped(self) -> None:
        self.receiving_from = None
        GLib.idle_add(self._update_ui)
        self.notifier.send(
            t("notif_receive_dropped_title"),
            t("notif_see_logs"),
            urgency="critical",
        )

    def _handle_transfer_started(self, sender: str, items: List[str]) -> None:
        self.receiving_from = sender
        GLib.idle_add(self._update_ui)

        if len(items) == 1:
            body = items[0]
        elif len(items) > 1:
            body = t("notif_receiving_multi", count=len(items), first=items[0])
        else:
            body = ""

        self.notifier.send(t("notif_receiving_title", sender=sender), body)

    def _handle_files_received(self, sender: Optional[str], paths: List[Path]) -> None:
        self.receiving_from = None
        GLib.idle_add(self._update_ui)

        if not paths:
            return

        action_label = t("action_open_in_files")
        if len(paths) == 1:
            title = (
                t("notif_file_received_from_title", sender=sender)
                if sender
                else t("notif_file_received_title")
            )
            body = t("notif_file_received_body", filename=paths[0].name)
        else:
            title = (
                t("notif_files_received_from_title", count=len(paths), sender=sender)
                if sender
                else t("notif_files_received_title", count=len(paths))
            )
            body = t(
                "notif_files_received_body",
                first=paths[0].name,
                rest=len(paths) - 1,
            )

        targets = list(paths)
        self.notifier.send(
            title,
            body,
            actions=["default", action_label, "show", action_label],
            on_action=lambda _key, files=targets: reveal_in_file_manager(files),
        )

    def _handle_transfer_cancelled(
        self,
        sender: Optional[str],
        is_cancel: bool,
        reason: str,
    ) -> None:
        self.receiving_from = None
        GLib.idle_add(self._update_ui)

        if is_cancel:
            body = (
                t("notif_cancelled_from", sender=sender)
                if sender
                else t("notif_cancelled_unknown")
            )
            self.notifier.send(t("notif_cancelled_title"), body)
        else:
            body = f"{sender}: {reason}" if sender else reason
            self.notifier.send(t("notif_transfer_failed_title"), body, urgency="critical")

    def _handle_accept_prompt(
        self,
        proc: subprocess.Popen,
        info: str,
        sender: Optional[str],
        items: List[str],
    ) -> None:
        def ask_on_main() -> bool:
            accepted = prompt_accept_dialog(info)
            ans = b"y\n" if accepted else b"n\n"
            try:
                if proc.poll() is None and proc.stdin is not None:
                    proc.stdin.write(ans)
                    proc.stdin.flush()
            except Exception as exc:
                self.logs.append(f"[receive] Failed to send prompt answer: {exc}")
                return False

            if accepted and sender:
                self._handle_transfer_started(sender, items)
            return False

        GLib.idle_add(ask_on_main)

    # ------------------------------------------------------------------
    # Receive start / stop
    # ------------------------------------------------------------------
    def _start_receive_flow(self) -> None:
        def worker() -> None:
            self.busy_key = "busy_starting"
            self.receiving_from = None
            GLib.idle_add(self._update_ui)

            receive_dir = Path(os.path.expanduser(self.cfg["receive_dir"]))
            try:
                receive_dir.mkdir(parents=True, exist_ok=True)
            except Exception as exc:
                self.busy_key = None
                GLib.idle_add(self._update_ui)
                self.notifier.send(t("notif_dir_error"), str(exc), urgency="critical")
                return

            device_name = (self.cfg.get("device_name") or "").strip()
            ok, err = self.service.start_receive(
                receive_dir=receive_dir,
                auto_accept=bool(self.cfg.get("auto_accept", True)),
                device_name=device_name,
            )
            self.busy_key = None

            if not ok:
                GLib.idle_add(self._update_ui)
                self.notifier.send(t("notif_start_error"), err, urgency="critical")
                return

            GLib.idle_add(self._update_ui)

            display_name = device_name or socket.gethostname()
            note = (
                t("notif_receive_on_exclusive")
                if self.service.exclusive_mode
                else t("notif_receive_on_shared")
            )
            self.notifier.send(t("notif_receive_on_title", name=display_name), note)

        threading.Thread(target=worker, daemon=True).start()

    def _stop_receive_flow(self) -> None:
        def worker() -> None:
            self.busy_key = "busy_stopping"
            self.receiving_from = None
            GLib.idle_add(self._update_ui)

            self.service.stop_receive()

            self.busy_key = None
            GLib.idle_add(self._update_ui)
            note = t("notif_receive_off_exclusive") if self.service.exclusive_mode else ""
            self.notifier.send(t("notif_receive_off_title"), note)

        threading.Thread(target=worker, daemon=True).start()

    # ------------------------------------------------------------------
    # Menu Handlers
    # ------------------------------------------------------------------
    def on_toggle_receive(self, widget: Gtk.CheckMenuItem) -> None:
        if self._updating_ui:
            return
        if widget.get_active():
            self._start_receive_flow()
        else:
            self._stop_receive_flow()

    def on_open_receive_dir(self, _widget: Gtk.MenuItem) -> None:
        receive_dir = Path(os.path.expanduser(self.cfg["receive_dir"]))
        receive_dir.mkdir(parents=True, exist_ok=True)
        subprocess.Popen(
            ["xdg-open", str(receive_dir)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    def on_send_files(self, _widget: Gtk.MenuItem) -> None:
        files = choose_files_dialog()
        if not files:
            return

        summary = (
            Path(files[0]).name
            if len(files) == 1
            else t("lbl_files_multi", count=len(files), first=Path(files[0]).name)
        )
        target = prompt_send_target_dialog(
            summary=summary,
            initial_target=self.cfg.get("last_target", ""),
            browse_fn=lambda: self.service.browse(seconds=8),
        )
        if target is None:
            threading.Thread(target=self.service.stop_radio_if_unused, daemon=True).start()
            return

        self.cfg["last_target"] = target
        save_config(self.cfg)
        self._run_send_worker(files=files, target=target)

    def _run_send_worker(self, files: List[str], target: str) -> None:
        def worker() -> None:
            self.busy_key = "busy_sending"
            GLib.idle_add(self._update_ui)

            target_suffix = f" ({target})" if target else ""
            self.notifier.send(
                t("notif_sending_title"),
                t("notif_sending_body", target_suffix=target_suffix),
            )

            device_name = (self.cfg.get("device_name") or "").strip()
            ok, detail = self.service.send_files(
                files=files,
                target=target,
                device_name=device_name,
            )

            self.busy_key = None
            GLib.idle_add(self._update_ui)

            if ok:
                self.notifier.send(t("notif_send_ok_title"), detail)
            else:
                self.notifier.send(t("notif_send_fail_title"), detail, urgency="critical")

        threading.Thread(target=worker, daemon=True).start()

    def on_open_settings(self, _widget: Gtk.MenuItem) -> None:
        old_lang = self.cfg.get("language", "auto")
        old_dir = self.cfg.get("receive_dir")
        old_name = self.cfg.get("device_name")

        updated = open_settings_dialog(self.cfg)
        if updated is None:
            return

        self.cfg = updated
        save_config(self.cfg)

        if self.cfg.get("language") != old_lang:
            set_language(self.cfg.get("language", "auto"))
            self._build_menu()
            self._update_ui()

        if self.service.receive_enabled and (
            self.cfg.get("receive_dir") != old_dir or self.cfg.get("device_name") != old_name
        ):
            self.notifier.send(
                t("notif_settings_saved_title"),
                t("notif_settings_saved_body"),
            )

    def on_open_logs(self, _widget: Gtk.MenuItem) -> None:
        if self._log_viewer is not None:
            self._log_viewer.present()
            return
        self._log_viewer = LogViewerWindow(
            log_store=self.logs,
            on_run_doctor=self._run_doctor_async,
            on_close=self._clear_log_viewer_ref,
        )

    def _clear_log_viewer_ref(self) -> None:
        self._log_viewer = None

    # ------------------------------------------------------------------
    # Shutdown
    # ------------------------------------------------------------------
    def cleanup(self) -> None:
        self.service.shutdown()

    def on_quit(self, *_args) -> bool:
        self.cleanup()
        Gtk.main_quit()
        return False
