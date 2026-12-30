#!/bin/bash
set -euo pipefail

root=$(cd -- "$(dirname -- "$0")" && pwd)
config=${HERDR_APP_HOME:-${XDG_CONFIG_HOME:-"$HOME/.config"}/herdr-app}
mod=herdr-tab-move
dest="$config/mods/$mod"

mkdir -p "$dest"
for file in move.py main.js mod.json; do
    temp=$(mktemp "$dest/.install.XXXXXX")
    trap 'rm -f "$temp"' EXIT
    install -m 644 "$root/$mod/$file" "$temp"
    mv -f "$temp" "$dest/$file"
    trap - EXIT
done

printf 'Installed %s\nOpen the Herdr command palette and choose "Move tab to space".\n' "$dest"
