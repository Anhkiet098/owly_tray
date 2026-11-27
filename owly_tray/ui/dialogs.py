"""GTK 3 dialogs and windows used by Owly Tray."""

from __future__ import annotations

import os
import socket
import subprocess
import threading
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

from ..config import is_autostart_enabled, sanitize_target, set_autostart_enabled
from ..i18n import t
from ..logging_utils import LogStore
from ..paths import DEFAULT_RECEIVE_DIR, LOG_FILE


def show_error_dialog(title: str, body: str) -> None:
    dlg = Gtk.MessageDialog(
        transient_for=None,
        flags=0,
        message_type=Gtk.MessageType.ERROR,
        buttons=Gtk.ButtonsType.OK,
        text=title,
    )
    dlg.format_secondary_text(body)
    dlg.run()
    dlg.destroy()


def prompt_accept_dialog(info: str) -> bool:
    dlg = Gtk.MessageDialog(
        transient_for=None,
        flags=0,
        message_type=Gtk.MessageType.QUESTION,
        buttons=Gtk.ButtonsType.NONE,
        text=t("dlg_accept_title"),
    )
    dlg.format_secondary_text(info or t("dlg_accept_body"))
    dlg.add_button(t("btn_decline"), Gtk.ResponseType.NO)
    accept_btn = dlg.add_button(t("btn_accept"), Gtk.ResponseType.YES)
    accept_btn.get_style_context().add_class("suggested-action")
    dlg.set_default_response(Gtk.ResponseType.YES)
    dlg.set_keep_above(True)
    resp = dlg.run()
    dlg.destroy()
    return resp == Gtk.ResponseType.YES


def choose_files_dialog() -> List[str]:
    chooser = Gtk.FileChooserNative.new(
        t("chooser_send_title"),
        None,
        Gtk.FileChooserAction.OPEN,
        t("btn_select"),
        t("btn_cancel"),
    )
    chooser.set_select_multiple(True)
    resp = chooser.run()
    files = chooser.get_filenames() if resp == Gtk.ResponseType.ACCEPT else []
    chooser.destroy()
    return files


def prompt_send_target_dialog(
    summary: str,
    initial_target: str,
    browse_fn: Callable[[], Tuple[bool, List[Tuple[str, str]], str]],
) -> Optional[str]:
    dlg = Gtk.Dialog(title=t("dlg_send_title"), flags=0)
    dlg.add_button(t("btn_cancel"), Gtk.ResponseType.CANCEL)
    send_btn = dlg.add_button(t("btn_send"), Gtk.ResponseType.OK)
    send_btn.get_style_context().add_class("suggested-action")
    dlg.set_default_response(Gtk.ResponseType.OK)
    dlg.set_default_size(430, -1)

    box = dlg.get_content_area()
    box.set_spacing(10)
    box.set_border_width(14)

    summary_lbl = Gtk.Label(xalign=0)
    summary_lbl.set_markup(
        f"<b>{GLib.markup_escape_text(t('lbl_files'))}</b> {GLib.markup_escape_text(summary)}"
    )
    summary_lbl.set_line_wrap(True)
    box.pack_start(summary_lbl, False, False, 0)

    target_lbl = Gtk.Label(label=t("lbl_target"), xalign=0)
    box.pack_start(target_lbl, False, False, 0)

    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    entry = Gtk.Entry()
    entry.set_text(sanitize_target(initial_target))
    entry.set_placeholder_text(t("ph_target"))
    entry.set_activates_default(True)

    scan_btn = Gtk.Button(label=t("btn_scan"))
    row.pack_start(entry, True, True, 0)
    row.pack_start(scan_btn, False, False, 0)
    box.pack_start(row, False, False, 0)

    devices_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    box.pack_start(devices_box, False, False, 0)

    scan_status = Gtk.Label(label=t("hint_iphone"), xalign=0)
    scan_status.set_line_wrap(True)
    scan_status.get_style_context().add_class("dim-label")
    box.pack_start(scan_status, False, False, 2)

    closed = {"value": False}

    def populate_devices(found: List[Tuple[str, str]]) -> bool:
        if closed["value"]:
            return False
        for child in devices_box.get_children():
            devices_box.remove(child)
        if found:
            entry.set_text(found[0][0])
            scan_status.set_text(t("scan_found_hint"))
            for target_val, label in found:
                btn = Gtk.Button(label=label)
                btn.set_halign(Gtk.Align.FILL)
                btn.connect("clicked", lambda _b, v=target_val: entry.set_text(v))
                devices_box.pack_start(btn, False, False, 0)
            devices_box.show_all()
        else:
            scan_status.set_text(t("scan_none"))
        return False

    def on_scan(_btn: Gtk.Button) -> None:
        scan_btn.set_sensitive(False)
        scan_status.set_text(t("scan_running"))

        def worker() -> None:
            ok, found, err = browse_fn()
            if not closed["value"]:
                if not ok:
                    GLib.idle_add(scan_status.set_text, t("scan_radio_err", err=err))
                else:
                    GLib.idle_add(populate_devices, found)
                GLib.idle_add(scan_btn.set_sensitive, True)

        threading.Thread(target=worker, daemon=True).start()

    scan_btn.connect("clicked", on_scan)
    dlg.show_all()

    resp = dlg.run()
    closed["value"] = True
    target = sanitize_target(entry.get_text())
    dlg.destroy()

    if resp != Gtk.ResponseType.OK:
        return None
    return target


def open_settings_dialog(cfg: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    dlg = Gtk.Dialog(title=t("dlg_settings_title"), flags=0)
    dlg.add_button(t("btn_cancel"), Gtk.ResponseType.CANCEL)
    save_btn = dlg.add_button(t("btn_save"), Gtk.ResponseType.OK)
    save_btn.get_style_context().add_class("suggested-action")
    dlg.set_default_response(Gtk.ResponseType.OK)
    dlg.set_default_size(450, -1)

    box = dlg.get_content_area()
    box.set_spacing(12)
    box.set_border_width(14)

    grid = Gtk.Grid(column_spacing=12, row_spacing=10)

    # Receive folder
    grid.attach(Gtk.Label(label=t("lbl_receive_dir"), xalign=0), 0, 0, 1, 1)
    dir_btn = Gtk.FileChooserButton(
        title=t("chooser_receive_dir"),
        action=Gtk.FileChooserAction.SELECT_FOLDER,
    )
    cur_dir = Path(os.path.expanduser(cfg["receive_dir"]))
    cur_dir.mkdir(parents=True, exist_ok=True)
    dir_btn.set_filename(str(cur_dir))
    dir_btn.set_hexpand(True)
    grid.attach(dir_btn, 1, 0, 1, 1)

    # Device name
    grid.attach(Gtk.Label(label=t("lbl_device_name"), xalign=0), 0, 1, 1, 1)
    name_entry = Gtk.Entry()
    name_entry.set_text(cfg.get("device_name", ""))
    name_entry.set_placeholder_text(t("ph_device_name", hostname=socket.gethostname()))
    name_entry.set_hexpand(True)
    grid.attach(name_entry, 1, 1, 1, 1)

    # Language selector
    grid.attach(Gtk.Label(label=t("lbl_language"), xalign=0), 0, 2, 1, 1)
    lang_combo = Gtk.ComboBoxText()
    lang_options = [
        ("auto", t("lang_auto")),
        ("vi", t("lang_vi")),
        ("en", t("lang_en")),
    ]
    for code, label in lang_options:
        lang_combo.append(code, label)
    lang_combo.set_active_id(cfg.get("language", "auto"))
    lang_combo.set_hexpand(True)
    grid.attach(lang_combo, 1, 2, 1, 1)

    # Auto accept
    auto_accept_chk = Gtk.CheckButton(label=t("chk_auto_accept"))
    auto_accept_chk.set_active(bool(cfg.get("auto_accept", True)))
    grid.attach(auto_accept_chk, 0, 3, 2, 1)

    # Autostart
    autostart_chk = Gtk.CheckButton(label=t("chk_autostart"))
    autostart_chk.set_active(is_autostart_enabled())
    grid.attach(autostart_chk, 0, 4, 2, 1)

    box.pack_start(grid, True, True, 0)
    dlg.show_all()

    resp = dlg.run()
    updated: Optional[Dict[str, Any]] = None
    if resp == Gtk.ResponseType.OK:
        updated = dict(cfg)
        updated["receive_dir"] = dir_btn.get_filename() or str(DEFAULT_RECEIVE_DIR)
        updated["device_name"] = name_entry.get_text().strip()
        updated["language"] = lang_combo.get_active_id() or "auto"
        updated["auto_accept"] = auto_accept_chk.get_active()
        set_autostart_enabled(autostart_chk.get_active())

    dlg.destroy()
    return updated


class LogViewerWindow:
    """Non-modal live log viewer window."""

    def __init__(
        self,
        log_store: LogStore,
        on_run_doctor: Callable[[], None],
        on_close: Callable[[], None],
    ) -> None:
        self._log_store = log_store
        self._on_close = on_close

        self.window = Gtk.Window(title=t("dlg_logs_title"))
        self.window.set_default_size(680, 420)
        self.window.set_border_width(10)

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)

        path_lbl = Gtk.Label(label=t("lbl_log_file", path=LOG_FILE), xalign=0)
        path_lbl.set_selectable(True)
        path_lbl.get_style_context().add_class("dim-label")
        vbox.pack_start(path_lbl, False, False, 0)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)

        self._tv = Gtk.TextView()
        self._tv.set_editable(False)
        self._tv.set_monospace(True)
        self._tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        buf = self._tv.get_buffer()
        lines = log_store.snapshot()
        buf.set_text("\n".join(lines) + ("\n" if lines else ""))
        scrolled.add(self._tv)
        vbox.pack_start(scrolled, True, True, 0)

        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        doctor_btn = Gtk.Button(label=t("btn_run_doctor"))
        open_log_btn = Gtk.Button(label=t("btn_open_log_file"))
        clear_btn = Gtk.Button(label=t("btn_clear_logs"))
        close_btn = Gtk.Button(label=t("btn_close"))

        doctor_btn.connect("clicked", lambda _b: on_run_doctor())
        open_log_btn.connect(
            "clicked",
            lambda _b: subprocess.Popen(
                ["xdg-open", str(LOG_FILE)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            ),
        )
        clear_btn.connect("clicked", self._on_clear)
        close_btn.connect("clicked", lambda _b: self.window.destroy())

        btn_box.pack_start(doctor_btn, False, False, 0)
        btn_box.pack_start(open_log_btn, False, False, 0)
        btn_box.pack_start(clear_btn, False, False, 0)
        btn_box.pack_end(close_btn, False, False, 0)
        vbox.pack_start(btn_box, False, False, 0)

        self.window.add(vbox)
        self.window.connect("destroy", self._handle_destroy)
        self._log_store.add_listener(self._on_log_entry)
        self.window.show_all()

    def present(self) -> None:
        self.window.present()

    def _on_log_entry(self, entry: str) -> None:
        GLib.idle_add(self._append_on_main, entry)

    def _append_on_main(self, entry: str) -> bool:
        buf = self._tv.get_buffer()
        buf.insert(buf.get_end_iter(), entry + "\n")
        mark = buf.create_mark(None, buf.get_end_iter(), False)
        self._tv.scroll_to_mark(mark, 0.0, False, 0.0, 1.0)
        return False

    def _on_clear(self, _btn: Gtk.Button) -> None:
        self._log_store.clear()
        self._tv.get_buffer().set_text("")

    def _handle_destroy(self, _widget: Gtk.Widget) -> None:
        self._log_store.remove_listener(self._on_log_entry)
        self._on_close()
