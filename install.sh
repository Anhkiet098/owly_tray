#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LAUNCHER="$SCRIPT_DIR/bin/owly-tray"
ICON_PATH="$SCRIPT_DIR/icons/owly-app.svg"
USER_BIN="$HOME/.local/bin/owly-tray"

chmod +x "$LAUNCHER"

# Verify system dependencies before installing
if ! /usr/bin/python3 -c "
import sys
sys.path.insert(0, '$SCRIPT_DIR')
from owly_tray.preflight import check_gtk_and_indicator
ok, err = check_gtk_and_indicator()
if not ok:
    print(err, file=sys.stderr)
    sys.exit(1)
"; then
    exit 1
fi

if ! command -v owly >/dev/null 2>&1; then
    echo "Cảnh báo: Chưa tìm thấy lệnh 'owly' trong PATH."
    echo "Hãy cài đặt Owly từ: https://github.com/t4t5/owly/releases"
fi

mkdir -p "$HOME/.local/bin"
ln -sf "$LAUNCHER" "$USER_BIN"

DESKTOP_CONTENT="[Desktop Entry]
Type=Application
Name=Owly AirDrop
Comment=AirDrop top bar tray for Linux (Owly)
Exec=$USER_BIN
Icon=$ICON_PATH
Terminal=false
Categories=Network;FileTransfer;
X-GNOME-Autostart-enabled=true
"

write_atomic() {
    local target="$1"
    local dir
    dir="$(dirname "$target")"
    mkdir -p "$dir"
    if [ -e "$target" ]; then
        rm -f "$target"
        sleep 0.5
    fi
    local tmp
    tmp="$(mktemp "$dir/.owly-tray.XXXXXX")"
    printf "%s" "$DESKTOP_CONTENT" > "$tmp"
    chmod 644 "$tmp"
    mv -f "$tmp" "$target"
}

write_atomic "$HOME/.local/share/applications/owly-tray.desktop"
write_atomic "$HOME/.config/autostart/owly-tray.desktop"

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
fi

echo "Đã cài đặt Owly AirDrop Tray:"
echo "  - Lệnh:      $USER_BIN"
echo "  - App menu:  $HOME/.local/share/applications/owly-tray.desktop"
echo "  - Autostart: $HOME/.config/autostart/owly-tray.desktop"
echo ""
echo "Chạy ngay bằng lệnh: owly-tray & (hoặc mở Owly AirDrop từ menu ứng dụng)"
