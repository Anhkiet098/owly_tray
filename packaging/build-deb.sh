#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

PKG_NAME="owly-tray"
PKG_REV="${PKG_REV:-1}"
PKG_VERSION="$(/usr/bin/python3 -c "
import sys
sys.path.insert(0, '$REPO_ROOT')
from owly_tray import __version__
print(__version__)
")"
FULL_VERSION="${PKG_VERSION}-${PKG_REV}"

DIST_DIR="$REPO_ROOT/dist"
OUT_DEB="$DIST_DIR/${PKG_NAME}_${FULL_VERSION}_all.deb"

STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT

echo "Building ${PKG_NAME} ${FULL_VERSION}..."

# 1. Directory tree
install -d -m 0755 \
    "$STAGE/DEBIAN" \
    "$STAGE/usr/bin" \
    "$STAGE/usr/lib/python3/dist-packages/owly_tray/ui" \
    "$STAGE/usr/share/owly-tray/icons" \
    "$STAGE/usr/share/icons/hicolor/scalable/apps" \
    "$STAGE/usr/share/applications" \
    "$STAGE/usr/share/doc/owly-tray" \
    "$STAGE/etc/xdg/autostart"

# 2. Executable launcher
install -m 0755 "$REPO_ROOT/bin/owly-tray" "$STAGE/usr/bin/owly-tray"

# 3. Python package sources (excluding any __pycache__)
install -m 0644 "$REPO_ROOT"/owly_tray/*.py "$STAGE/usr/lib/python3/dist-packages/owly_tray/"
install -m 0644 "$REPO_ROOT"/owly_tray/ui/*.py "$STAGE/usr/lib/python3/dist-packages/owly_tray/ui/"

# 4. Icons
install -m 0644 "$REPO_ROOT"/icons/*.svg "$STAGE/usr/share/owly-tray/icons/"
install -m 0644 "$REPO_ROOT/icons/owly-app.svg" "$STAGE/usr/share/icons/hicolor/scalable/apps/owly-tray.svg"

# 5. Desktop entry & XDG autostart
DESKTOP_CONTENT="[Desktop Entry]
Type=Application
Name=Owly AirDrop
Comment=AirDrop top bar tray for Linux (Owly)
Exec=/usr/bin/owly-tray
Icon=owly-tray
Terminal=false
Categories=Network;FileTransfer;
X-GNOME-Autostart-enabled=true
"
printf "%s" "$DESKTOP_CONTENT" > "$STAGE/usr/share/applications/owly-tray.desktop"
chmod 0644 "$STAGE/usr/share/applications/owly-tray.desktop"

printf "%s" "$DESKTOP_CONTENT" > "$STAGE/etc/xdg/autostart/owly-tray.desktop"
chmod 0644 "$STAGE/etc/xdg/autostart/owly-tray.desktop"

if command -v desktop-file-validate >/dev/null 2>&1; then
    desktop-file-validate "$STAGE/usr/share/applications/owly-tray.desktop"
fi

# 6. Docs
install -m 0644 "$REPO_ROOT/README.md" "$STAGE/usr/share/doc/owly-tray/README.md"
install -m 0644 "$REPO_ROOT/ARCHITECTURE.md" "$STAGE/usr/share/doc/owly-tray/ARCHITECTURE.md"
install -m 0644 "$REPO_ROOT/LICENSE" "$STAGE/usr/share/doc/owly-tray/copyright"

# 7. DEBIAN metadata & maintainer scripts
INSTALLED_SIZE="$(du -sk "$STAGE/usr" "$STAGE/etc" | awk '{sum += $1} END {print sum}')"

cat > "$STAGE/DEBIAN/control" <<EOF
Package: ${PKG_NAME}
Version: ${FULL_VERSION}
Section: net
Priority: optional
Architecture: all
Installed-Size: ${INSTALLED_SIZE}
Maintainer: Anhkiet098 <https://github.com/Anhkiet098/owly_tray>
Depends: python3 (>= 3.10), python3-gi, gir1.2-gtk-3.0, gir1.2-ayatanaappindicator3-0.1 | gir1.2-appindicator3-0.1, iproute2, xdg-utils
Recommends: owly
Homepage: https://github.com/Anhkiet098/owly_tray
Description: GNOME top bar AirDrop tray indicator for Owly
 Lightweight Ubuntu GNOME top bar indicator wrapping the Owly AirDrop CLI.
 Supports one-click receive toggle, real-time transfer and cancel
 notifications, clicking notifications to reveal received files in GNOME
 Files, multi-file sending with device discovery, and bilingual
 English/Vietnamese UI.
EOF

cat > "$STAGE/DEBIAN/conffiles" <<'EOF'
/etc/xdg/autostart/owly-tray.desktop
EOF

cat > "$STAGE/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e

if [ "$1" = "configure" ]; then
    python3 -m compileall -q /usr/lib/python3/dist-packages/owly_tray 2>/dev/null || true
    if command -v update-desktop-database >/dev/null 2>&1; then
        update-desktop-database -q /usr/share/applications 2>/dev/null || true
    fi
    if command -v gtk-update-icon-cache >/dev/null 2>&1; then
        gtk-update-icon-cache -q -f -t /usr/share/icons/hicolor 2>/dev/null || true
    fi
    echo "  Owly AirDrop Tray installed."
    echo "  Open 'Owly AirDrop' from your app menu or run: owly-tray start"
    echo "  Make sure Owly is installed (https://github.com/t4t5/owly) and run 'owly doctor'."
fi

exit 0
EOF

cat > "$STAGE/DEBIAN/prerm" <<'EOF'
#!/bin/sh
set -e

if [ "$1" = "remove" ] || [ "$1" = "upgrade" ]; then
    find /usr/lib/python3/dist-packages/owly_tray -name '__pycache__' -type d -exec rm -rf {} + 2>/dev/null || true
fi

exit 0
EOF

cat > "$STAGE/DEBIAN/postrm" <<'EOF'
#!/bin/sh
set -e

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database -q /usr/share/applications 2>/dev/null || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q -f -t /usr/share/icons/hicolor 2>/dev/null || true
fi

exit 0
EOF

chmod 0755 "$STAGE/DEBIAN/postinst" "$STAGE/DEBIAN/prerm" "$STAGE/DEBIAN/postrm"
chmod 0644 "$STAGE/DEBIAN/control" "$STAGE/DEBIAN/conffiles"
find "$STAGE" -type d -exec chmod 0755 {} +

# 8. Build .deb
mkdir -p "$DIST_DIR"
dpkg-deb --build --root-owner-group "$STAGE" "$OUT_DEB"

echo ""
echo "=== Package Info ==="
dpkg-deb --info "$OUT_DEB"
echo ""
echo "=== Package Contents ==="
dpkg-deb --contents "$OUT_DEB"
echo ""
echo "Done: $OUT_DEB"
