#!/usr/bin/env bash
# 06-desktop.sh - AwesomeWM, greetd, darkman, polkit, symlinks

log_step "Desktop Environment"
require_package xorg-xinit
mkdir -p "${HOME}/.local/state/awesome"
chmod u+x "${MISC_DIR}/usr/local/libexec/awesome-session"
check_symlink ../../.config/misc/usr/local/libexec/awesome-session "${HOME}/.local/bin/awesome-session"
_rendered_session="$(mktemp)"
render_user_config "${HOME}/.local/share/xsessions/awesome.desktop" "$_rendered_session"
install -m644 "$_rendered_session" "${HOME}/.local/share/xsessions/awesome.desktop"
rm -f "$_rendered_session"
unset _rendered_session

log_info "Desktop-only Awesome configuration variant..."
_config_pull="${HOME}/.config/awesome/utilities/desktop/config-pull"
_machine_profile="${AWESOME_MACHINE_PROFILE:-}"
if [[ -z "$_machine_profile" ]]; then
    _machine_profile="$(/usr/bin/python3 "$_config_pull" --profile)"
fi
case "$_machine_profile" in
    imac|desktop|lenovo)
        /usr/bin/python3 "$_config_pull" --apply-profile "$_machine_profile"
        log_ok "Applied desktop profile; cpulla restores its variant after upstream pulls"
        ;;
esac

bash "${HOME}/.config/scripts/check-awesome-session.sh"

log_info "Greetd config..."
check_copy "${MISC_DIR}/etc/greetd/sessions/terminal.desktop" \
    /etc/greetd/sessions/terminal.desktop
_validate_greetd() {
    python -c '
import sys
import tomllib

with open(sys.argv[1], "rb") as config_file:
    config = tomllib.load(config_file)
command = config.get("default_session", {}).get("command", "")
if not command.startswith("tuigreet "):
    raise SystemExit("default_session.command must launch tuigreet")
' "$1"
}
_rendered_greetd="$(mktemp)"
render_user_config "${MISC_DIR}/etc/greetd/config.toml" "$_rendered_greetd"
install_validated_admin_config \
    "$_rendered_greetd" /etc/greetd/config.toml _validate_greetd
rm -f "$_rendered_greetd"
bash "${HOME}/.config/scripts/setup-login-keymaps.sh"

log_info "Login and lockscreen media keys..."
check_copy "${MISC_DIR}/usr/local/libexec/login-media-keys" \
    /usr/local/libexec/login-media-keys
check_copy "${MISC_DIR}/etc/systemd/system/login-media-keys.service" \
    /etc/systemd/system/login-media-keys.service
enable_system_service login-media-keys.service

log_info "Polkit rules..."
check_copy "${MISC_DIR}/etc/polkit-1/rules.d/00-early-checks.rules" \
    /etc/polkit-1/rules.d/00-early-checks.rules

log_info "Darkman symlinks..."
check_symlink "${HOME}/.config/darkman/light-mode.d" "${HOME}/.local/share/light-mode.d"
check_symlink "${HOME}/.config/darkman/dark-mode.d" "${HOME}/.local/share/dark-mode.d"

log_info "Battery widget symlink..."
check_symlink \
    "${HOME}/.config/awesome/library/battery/src/awesome-battery_widget/init.lua" \
    "${HOME}/.config/awesome/library/battery/init.lua"

log_info "Font cache..."
/usr/bin/python3 "${HOME}/.config/scripts/toolkit-cursor.py"
if systemctl --user is-active --quiet xsettingsd.service; then
    systemctl --user reload xsettingsd.service
fi
fc-cache &>/dev/null || true
log_ok "Font cache updated"

unset -f _validate_greetd
unset _config_pull _machine_profile
