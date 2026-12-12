#!/bin/sh
# Store the restricted runtime key via Keychain Access, not in shell history.
set -eu
umask 077
PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin
export PATH
case "${1:-}" in doctor|run) action=$1 ;; *) echo 'Usage: tunnel.sh doctor|run' >&2; exit 2 ;; esac
CONTROL_PLANE_API_KEY=$(/usr/bin/security find-generic-password -s mcp-local-tunnel -a "$(/usr/bin/id -un)" -w)
[ -n "$CONTROL_PLANE_API_KEY" ] || exit 1
export CONTROL_PLANE_API_KEY
if [ "$action" = doctor ]; then
  exec tunnel-client doctor --profile mcp-local --explain
else
  exec tunnel-client run --profile mcp-local --health.listen-addr 127.0.0.1:0 --health.url-file "$HOME/.mcp-local/tunnel-health.url"
fi
