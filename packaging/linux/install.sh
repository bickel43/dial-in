#!/bin/sh
# Installs Dial-in for the current user (no sudo):
#   app      ~/.local/opt/dial-in
#   command  ~/.local/bin/dial-in
#   menu     ~/.local/share/applications/dial-in.desktop
# Run it again to update. Uninstall with ~/.local/opt/dial-in/uninstall.sh
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
DEST="$HOME/.local/opt/dial-in"
BIN="$HOME/.local/bin"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ICONS="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/256x256/apps"

pkill -x dial-in 2>/dev/null || true
rm -rf "$DEST"
mkdir -p "$DEST" "$BIN" "$APPS" "$ICONS"
cp -R "$HERE/dial-in/." "$DEST/"
cp "$HERE/uninstall.sh" "$DEST/uninstall.sh"
chmod +x "$DEST/dial-in" "$DEST/uninstall.sh"
ln -sf "$DEST/dial-in" "$BIN/dial-in"
cp "$HERE/dial-in.png" "$ICONS/dial-in.png"
sed "s|@BIN@|$DEST/dial-in|" "$HERE/dial-in.desktop" > "$APPS/dial-in.desktop"
chmod +x "$APPS/dial-in.desktop"
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APPS" >/dev/null 2>&1 || true
command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -q "${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor" 2>/dev/null || true

echo "Dial-in is installed. Open it from your app menu, or run: dial-in"
case ":$PATH:" in *":$BIN:"*) ;; *) echo "(Add $BIN to your PATH to use the dial-in command.)" ;; esac
