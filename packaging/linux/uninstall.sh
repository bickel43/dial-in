#!/bin/sh
# Removes Dial-in. Your data (~/.local/share/dial-in) is kept unless you pass --purge.
set -eu
pkill -x dial-in 2>/dev/null || true
rm -rf "$HOME/.local/opt/dial-in"
rm -f "$HOME/.local/bin/dial-in"
rm -f "${XDG_DATA_HOME:-$HOME/.local/share}/applications/dial-in.desktop"
rm -f "${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/256x256/apps/dial-in.png"
if [ "${1:-}" = "--purge" ]; then
  rm -rf "${XDG_DATA_HOME:-$HOME/.local/share}/dial-in"
  echo "Dial-in and its data were removed."
else
  echo "Dial-in was removed. Your printers, history and preset backups are still in ${XDG_DATA_HOME:-$HOME/.local/share}/dial-in (run with --purge to delete them)."
fi
