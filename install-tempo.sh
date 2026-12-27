#!/bin/bash
set -eu
project="$(cd -- "$(dirname -- "$0")" && pwd)"
desktop="$(xdg-user-dir DESKTOP)"
target="$desktop/Tempo Chess.desktop"
if [[ ! -d "$desktop" || "$desktop" == "$HOME" ]]; then
    echo "No desktop directory configured" >&2
    exit 1
fi
if [[ -L "$target" || -e "$target" ]] && ! grep -Fqx "Exec=/usr/bin/python3 \"$project/launcher.py\"" "$target"; then
    echo "A different launcher already exists at $target" >&2
    exit 1
fi
tmp="$(mktemp)"
trap 'rm -f "$tmp"' EXIT
cat >"$tmp" <<EOF
[Desktop Entry]
Type=Application
Name=Tempo Chess
Comment=Play and review chess with Stockfish
Exec=/usr/bin/python3 "$project/launcher.py"
Path=$project
Icon=$project/tempo.svg
Terminal=false
Categories=Game;BoardGame;
StartupNotify=true
Actions=Stop;

[Desktop Action Stop]
Name=Stop Tempo
Exec=/bin/sh "$project/stop-tempo.sh"
EOF
install -m 755 "$tmp" "$target"
gio set "$target" metadata::trusted true || echo 'Right-click the desktop icon and select Allow Launching.'
echo "Installed $target"
