#!/usr/bin/env bash
set -euo pipefail

REPO_HOME="${REPO_HOME:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)}"
FETCH_SCRIPT="$REPO_HOME/.config/imapnotify/fetch-emails.py"
NOTIFY_SCRIPT="$REPO_HOME/.config/imapnotify/notify.sh"
IMAPNOTIFY_CONFIG="$REPO_HOME/.config/imapnotify/imapnotify.yaml"
IMAPNOTIFY_SERVICE="$REPO_HOME/.config/systemd/user/goimapnotify.service"

is_git_crypt_locked() {
    [[ -f "$1" ]] && cmp -s -n 10 "$1" <(printf '\0GITCRYPT\0')
}

grep -Fxq 'TimeoutStopSec=10' "$IMAPNOTIFY_SERVICE"
if is_git_crypt_locked "$FETCH_SCRIPT" || is_git_crypt_locked "$NOTIFY_SCRIPT"; then
    printf '%s\n' 'goimapnotify unit timeout passed; private helper checks skipped (git-crypt locked)'
    exit 0
fi

grep -Fq 'IMAP4_SSL(endpoint, timeout=' "$FETCH_SCRIPT"
grep -Fq 'BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)]' "$FETCH_SCRIPT"
if grep -Fq 'BODY.PEEK[]' "$FETCH_SCRIPT"; then
    printf '%s\n' 'fetch-emails must not download complete unread messages' >&2
    exit 1
fi
grep -Fq 'IMAP_FETCH_TIMEOUT_SECONDS' "$NOTIFY_SCRIPT"
grep -Fq 'timeout --kill-after=5' "$NOTIFY_SCRIPT"
grep -Fq 'onChangedMail: ~/.config/imapnotify/notify.sh' "$IMAPNOTIFY_CONFIG"

printf '%s\n' 'goimapnotify timeout tests passed'
