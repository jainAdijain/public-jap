#!/usr/bin/env sh
# Opens a time-limited window in which coding agents may run commands aimed at live
# (decision 33). For Aditya to run on his Mac; agent-guard.py refuses any agent tool call
# that touches this script, its make targets or the file it writes, so only a person can
# open the window.
#
#   make live-access MINUTES=30    open it for 30 minutes (1 to 240; 60 if not given)
#   make live-access-off           close it now
#   make live-access-status        say whether it is open and until when
#
# The window only lifts the live rule. Secrets files stay unreadable to agents, and the
# window closes by itself: agent-guard.py also caps it at 4 hours from when it was opened.
set -eu
FILE="${JAP_LIVE_ACCESS_FILE:-$HOME/.config/jap/live-access}"

when() { date -r "$1" '+%H:%M' 2>/dev/null || date -d "@$1" '+%H:%M'; }

case "${1:-status}" in
  on)
    minutes="${2:-60}"
    case "$minutes" in '' | *[!0-9]*) echo "MINUTES must be a number" >&2; exit 1 ;; esac
    [ "$minutes" -ge 1 ] && [ "$minutes" -le 240 ] || { echo "MINUTES must be 1 to 240" >&2; exit 1; }
    mkdir -p "$(dirname "$FILE")"
    closes=$(( $(date +%s) + minutes * 60 ))
    (umask 077; echo "$closes" > "$FILE")
    echo "Live window open for $minutes minutes, until $(when "$closes"). Agents may now run live commands."
    echo "Close it early with: make live-access-off"
    ;;
  off)
    rm -f "$FILE"
    echo "Live window closed. Agents are refused anything aimed at live again."
    ;;
  status)
    if [ -f "$FILE" ] && [ "$(cat "$FILE")" -gt "$(date +%s)" ] 2>/dev/null; then
      echo "Live window open until $(when "$(cat "$FILE")")."
    else
      echo "Live window closed."
    fi
    ;;
  *)
    echo "Usage: live-access.sh on [MINUTES] | off | status" >&2
    exit 1
    ;;
esac
