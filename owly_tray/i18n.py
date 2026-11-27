"""Lightweight bilingual (English / Vietnamese) localization."""

from __future__ import annotations

import locale
import os
from typing import Dict

SUPPORTED_LANGUAGES = ("auto", "vi", "en")

TRANSLATIONS: Dict[str, Dict[str, str]] = {
    "en": {
        "status_off": "○ AirDrop: Off",
        "status_on": "● AirDrop Receiving: On",
        "status_on_exclusive": "● AirDrop Receiving: On (Wi-Fi paused)",
        "status_receiving": "◐ Receiving from {sender}...",
        "tooltip_off": "Owly AirDrop (Off)",
        "menu_receive": "Receive AirDrop (Everyone)",
        "menu_send_files": "Send Files...",
        "menu_open_dir": "Open Receive Folder",
        "menu_settings": "Settings...",
        "menu_logs": "View Logs...",
        "menu_quit": "Quit",
        "busy_starting": "Starting AirDrop...",
        "busy_stopping": "Stopping AirDrop...",
        "busy_sending": "Sending via AirDrop...",
        "notif_already_running": "Owly AirDrop is already running in the top bar.",
        "notif_receive_on_title": "AirDrop Receiving Enabled ({name})",
        "notif_receive_on_exclusive": "Wi-Fi is temporarily paused while AirDrop is active.",
        "notif_receive_on_shared": "Ready to receive files.",
        "notif_receive_off_title": "AirDrop Disabled",
        "notif_receive_off_exclusive": "Restoring Wi-Fi connection.",
        "notif_dir_error": "Cannot create receive folder",
        "notif_start_error": "Cannot start AirDrop",
        "notif_receive_start_error": "Cannot start owly receive",
        "notif_radio_dropped_title": "AirDrop Disconnected",
        "notif_radio_dropped_body": "owly radio stopped unexpectedly.",
        "notif_receive_dropped_title": "owly receive stopped unexpectedly",
        "notif_see_logs": "Check logs for details.",
        "notif_file_received_title": "Received file via AirDrop",
        "notif_file_received_from_title": "Received file from {sender}",
        "notif_file_received_body": "{filename}\nClick to reveal in Files",
        "notif_files_received_title": "Received {count} files via AirDrop",
        "notif_files_received_from_title": "Received {count} files from {sender}",
        "notif_files_received_body": "{first} and {rest} more\nClick to reveal in Files",
        "notif_receiving_title": "Receiving AirDrop from {sender}",
        "notif_receiving_multi": "{count} files ({first}, ...)",
        "notif_cancelled_title": "AirDrop Transfer Cancelled",
        "notif_cancelled_from": "{sender} cancelled the transfer (or disconnected).",
        "notif_cancelled_unknown": "The sender cancelled the transfer or disconnected.",
        "notif_transfer_failed_title": "AirDrop Receive Failed",
        "action_open_in_files": "Show in Files",
        "notif_send_error_title": "Cannot send via AirDrop",
        "notif_sending_title": "Sending via AirDrop...",
        "notif_sending_body": "Tap Accept on the receiving device{target_suffix}.",
        "notif_send_ok_title": "AirDrop sent successfully",
        "notif_send_fail_title": "AirDrop send failed",
        "notif_send_exit_code": "owly send exited with code {code}",
        "notif_settings_saved_title": "Settings saved",
        "notif_settings_saved_body": "Turn Receive AirDrop off and on again to apply folder/name changes.",
        "dlg_accept_title": "Incoming AirDrop Request",
        "dlg_accept_body": "Accept the incoming file?",
        "btn_decline": "Decline",
        "btn_accept": "Accept",
        "btn_cancel": "Cancel",
        "btn_select": "Select",
        "btn_send": "Send",
        "btn_scan": "Scan...",
        "btn_save": "Save",
        "btn_close": "Close",
        "btn_clear_logs": "Clear Logs",
        "btn_open_log_file": "Open Log File",
        "btn_run_doctor": "Run owly doctor",
        "chooser_send_title": "Select files to send via AirDrop",
        "dlg_send_title": "Send Files via AirDrop",
        "lbl_files": "Files:",
        "lbl_files_multi": "{count} files ({first}, ...)",
        "lbl_target": "Recipient (leave blank to send to the first device found):",
        "ph_target": "e.g. Jane's iPhone (or leave blank)",
        "hint_iphone": "Keep your iPhone unlocked with AirDrop set to Everyone for 10 Minutes.",
        "scan_running": "Scanning for nearby AirDrop devices (~8 s)...",
        "scan_found_hint": "Click a device below to select it:",
        "scan_none": "No devices found. Make sure the iPhone is unlocked with AirDrop on.",
        "scan_radio_err": "Radio error: {err}",
        "scan_err": "Scan error: {err}",
        "dlg_settings_title": "Owly AirDrop Settings",
        "lbl_receive_dir": "Receive folder:",
        "chooser_receive_dir": "Choose receive folder",
        "lbl_device_name": "Device name:",
        "ph_device_name": "Default: {hostname}",
        "lbl_language": "Language:",
        "lang_auto": "Auto (System)",
        "lang_vi": "Tiếng Việt",
        "lang_en": "English",
        "chk_auto_accept": "Automatically accept incoming files (--accept)",
        "chk_autostart": "Start automatically on login (top bar)",
        "dlg_logs_title": "Owly AirDrop Logs",
        "lbl_log_file": "Log file: {path}",
        "err_owly_missing_title": "Owly CLI not found",
        "err_owly_missing_body": (
            "The 'owly' command is not installed or not in PATH.\n\n"
            "Install Owly first from:\nhttps://github.com/t4t5/owly/releases"
        ),
        "warn_gnome_tray_title": "GNOME AppIndicator extension not enabled",
        "warn_gnome_tray_body": (
            "Your GNOME desktop may hide the top bar icon.\n"
            "Enable Ubuntu AppIndicators or 'AppIndicator and KStatusNotifierItem Support'."
        ),
        "err_radio_exited": "owly radio exited before awdl0 came up. Check logs for details.",
        "err_radio_timeout": "Timed out waiting for awdl0 interface.",
        "err_owly_not_found": "Command 'owly' not found in PATH.",
    },
    "vi": {
        "status_off": "○ AirDrop: Đang tắt",
        "status_on": "● Đang bật nhận AirDrop",
        "status_on_exclusive": "● Đang bật nhận AirDrop (Wi-Fi tạm ngắt)",
        "status_receiving": "◐ Đang nhận từ {sender}...",
        "tooltip_off": "Owly AirDrop (Đang tắt)",
        "menu_receive": "Nhận AirDrop (Everyone)",
        "menu_send_files": "Gửi tệp...",
        "menu_open_dir": "Mở thư mục nhận",
        "menu_settings": "Cài đặt...",
        "menu_logs": "Xem nhật ký...",
        "menu_quit": "Thoát",
        "busy_starting": "Đang bật AirDrop...",
        "busy_stopping": "Đang tắt AirDrop...",
        "busy_sending": "Đang gửi tệp qua AirDrop...",
        "notif_already_running": "Owly AirDrop đã chạy sẵn trên thanh top bar.",
        "notif_receive_on_title": "Đã bật nhận AirDrop ({name})",
        "notif_receive_on_exclusive": "Wi-Fi tạm ngắt trong lúc AirDrop đang bật.",
        "notif_receive_on_shared": "Sẵn sàng nhận tệp.",
        "notif_receive_off_title": "Đã tắt AirDrop",
        "notif_receive_off_exclusive": "Đang khôi phục kết nối Wi-Fi.",
        "notif_dir_error": "Không thể tạo thư mục nhận",
        "notif_start_error": "Không thể bật AirDrop",
        "notif_receive_start_error": "Không thể chạy owly receive",
        "notif_radio_dropped_title": "AirDrop đã tự ngắt",
        "notif_radio_dropped_body": "owly radio dừng bất ngờ.",
        "notif_receive_dropped_title": "owly receive đã dừng bất ngờ",
        "notif_see_logs": "Xem nhật ký để biết thêm chi tiết.",
        "notif_file_received_title": "Đã nhận tệp qua AirDrop",
        "notif_file_received_from_title": "Đã nhận tệp từ {sender}",
        "notif_file_received_body": "{filename}\nBấm để mở vị trí tệp trong Files",
        "notif_files_received_title": "Đã nhận {count} tệp qua AirDrop",
        "notif_files_received_from_title": "Đã nhận {count} tệp từ {sender}",
        "notif_files_received_body": "{first} và {rest} tệp khác\nBấm để mở trong Files",
        "notif_receiving_title": "Đang nhận AirDrop từ {sender}",
        "notif_receiving_multi": "{count} tệp ({first}, ...)",
        "notif_cancelled_title": "Đã hủy nhận AirDrop",
        "notif_cancelled_from": "{sender} đã hủy gửi (hoặc ngắt kết nối).",
        "notif_cancelled_unknown": "Thiết bị gửi đã hủy hoặc ngắt kết nối.",
        "notif_transfer_failed_title": "Nhận AirDrop thất bại",
        "action_open_in_files": "Mở trong Files",
        "notif_send_error_title": "Không thể gửi AirDrop",
        "notif_sending_title": "Đang gửi qua AirDrop...",
        "notif_sending_body": "Hãy bấm Chấp nhận trên thiết bị nhận{target_suffix}.",
        "notif_send_ok_title": "Gửi AirDrop thành công",
        "notif_send_fail_title": "Gửi AirDrop không thành công",
        "notif_send_exit_code": "owly send thoát với mã {code}",
        "notif_settings_saved_title": "Đã lưu cài đặt",
        "notif_settings_saved_body": "Tắt và bật lại 'Nhận AirDrop' để áp dụng thư mục/tên mới.",
        "dlg_accept_title": "Có yêu cầu AirDrop đến",
        "dlg_accept_body": "Chấp nhận tệp đang gửi tới?",
        "btn_decline": "Từ chối",
        "btn_accept": "Chấp nhận",
        "btn_cancel": "Hủy",
        "btn_select": "Chọn",
        "btn_send": "Gửi",
        "btn_scan": "Quét...",
        "btn_save": "Lưu",
        "btn_close": "Đóng",
        "btn_clear_logs": "Xóa nhật ký",
        "btn_open_log_file": "Mở file log",
        "btn_run_doctor": "Chạy owly doctor",
        "chooser_send_title": "Chọn tệp để gửi qua AirDrop",
        "dlg_send_title": "Gửi tệp qua AirDrop",
        "lbl_files": "Tệp:",
        "lbl_files_multi": "{count} tệp ({first}, ...)",
        "lbl_target": "Thiết bị nhận (để trống = gửi tới máy đầu tiên tìm thấy):",
        "ph_target": "Ví dụ: iPhone của bạn (hoặc để trống)",
        "hint_iphone": "Mở sáng màn hình iPhone và bật AirDrop → Mọi người trong 10 phút.",
        "scan_running": "Đang quét thiết bị AirDrop xung quanh (~8 giây)...",
        "scan_found_hint": "Bấm vào thiết bị bên dưới nếu muốn đổi máy nhận:",
        "scan_none": "Không thấy thiết bị nào. Đảm bảo iPhone đang mở sáng và bật AirDrop.",
        "scan_radio_err": "Lỗi bật radio: {err}",
        "scan_err": "Lỗi quét: {err}",
        "dlg_settings_title": "Cài đặt Owly AirDrop",
        "lbl_receive_dir": "Thư mục nhận tệp:",
        "chooser_receive_dir": "Chọn thư mục lưu tệp nhận",
        "lbl_device_name": "Tên thiết bị:",
        "ph_device_name": "Mặc định: {hostname}",
        "lbl_language": "Ngôn ngữ:",
        "lang_auto": "Tự động (Hệ thống)",
        "lang_vi": "Tiếng Việt",
        "lang_en": "English",
        "chk_auto_accept": "Tự động chấp nhận tệp đến (--accept)",
        "chk_autostart": "Tự khởi động cùng Ubuntu (hiển thị sẵn trên top bar)",
        "dlg_logs_title": "Nhật ký Owly AirDrop",
        "lbl_log_file": "File log: {path}",
        "err_owly_missing_title": "Chưa cài đặt Owly CLI",
        "err_owly_missing_body": (
            "Không tìm thấy lệnh 'owly' trong PATH.\n\n"
            "Hãy cài Owly trước từ:\nhttps://github.com/t4t5/owly/releases"
        ),
        "warn_gnome_tray_title": "Chưa bật extension AppIndicator trên GNOME",
        "warn_gnome_tray_body": (
            "GNOME có thể ẩn biểu tượng trên thanh top bar.\n"
            "Hãy bật Ubuntu AppIndicators hoặc 'AppIndicator and KStatusNotifierItem Support'."
        ),
        "err_radio_exited": "owly radio thoát trước khi tạo được awdl0. Xem nhật ký để biết chi tiết.",
        "err_radio_timeout": "Hết thời gian chờ awdl0 khởi động.",
        "err_owly_not_found": "Không tìm thấy lệnh 'owly' trong PATH.",
    },
}

_active_lang: str = "en"


def detect_system_language() -> str:
    for var in ("LC_ALL", "LC_MESSAGES", "LANGUAGE", "LANG"):
        val = (os.environ.get(var) or "").lower()
        if val.startswith("vi"):
            return "vi"
        if val and val not in ("c", "posix"):
            break
    try:
        loc = (locale.getlocale()[0] or "").lower()
        if loc.startswith("vi"):
            return "vi"
    except Exception:
        pass
    return "en"


def set_language(pref: str) -> str:
    global _active_lang
    if pref in ("vi", "en"):
        _active_lang = pref
    else:
        _active_lang = detect_system_language()
    return _active_lang


def get_active_language() -> str:
    return _active_lang


def t(key: str, **kwargs: object) -> str:
    table = TRANSLATIONS.get(_active_lang, TRANSLATIONS["en"])
    text = table.get(key) or TRANSLATIONS["en"].get(key, key)
    if kwargs:
        try:
            return text.format(**kwargs)
        except Exception:
            return text
    return text
