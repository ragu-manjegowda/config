#!/usr/bin/env bash
set -euo pipefail

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
source "$script_dir/bootstrap/lib.sh"

overlay=$(mktemp)
trap 'rm -f "$overlay"' EXIT
python3 "$script_dir/bootstrap/login-keymap.py" > "$overlay"
loadkeys --unicode --bkeymap us "$overlay" > /dev/null
sudo install -Dm644 "$overlay" /usr/local/share/kbd/keymaps/greetd-colemak-dh.inc
check_copy "$MISC_DIR/etc/systemd/system/greetd.service.d/20-keyboard.conf" \
    /etc/systemd/system/greetd.service.d/20-keyboard.conf
hint=/etc/tuigreet/config.toml
if [[ -e "$hint" ]] && ! cmp -s "$hint" "$MISC_DIR$hint"; then
    log_warn "Keeping $hint; merge the [display] greeting from $MISC_DIR$hint."
else
    check_copy "$MISC_DIR$hint" "$hint"
fi
sudo systemctl daemon-reload
log_ok "Keyboard layouts installed for the next boot. No session was restarted."
