#!/usr/bin/env bash
set -euo pipefail

rm -f "$HOME/.local/bin/owly-tray"
rm -f "$HOME/.local/share/applications/owly-tray.desktop"
rm -f "$HOME/.config/autostart/owly-tray.desktop"

echo "Đã gỡ shortcut và autostart của Owly AirDrop Tray."
echo "Thư mục mã nguồn và file cấu hình (~/.config/owly-tray) vẫn được giữ nguyên."
