#!/usr/bin/env bash
# ads_remote.sh - run a PowerShell snippet on the Windows ADS server over SSH, with the ADS
# environment (ads_env.ps1, next to this script) loaded and the remote work folder as the
# current directory. The snippet travels as -EncodedCommand (UTF-16LE base64), so no quoting
# layers between bash, ssh, cmd and PowerShell can mangle it.
#
# Usage:   ads_remote.sh 'Run-ADS rc_smoke.net 600'
#          ads_remote.sh -f snippet.ps1
# Env:     ADS_HOST        ssh target: an alias from ~/.ssh/config or user@host   (default: sim-server)
#          ADS_REMOTE_DIR  remote work folder, Windows path, created if missing  (required)
#          ADS_KEY         identity file (optional; an ssh alias can carry it instead)
#          ADS_ROOT        ADS install root on the server (optional, see ads_env.ps1)
# Exit:    the ssh exit status. Output: the snippet's output, with OpenSSH and CLIXML noise removed.
set -uo pipefail

here=$(cd "$(dirname "$0")" && pwd)
ADS_HOST=${ADS_HOST:-sim-server}
: "${ADS_REMOTE_DIR:?set ADS_REMOTE_DIR to the remote work folder, a Windows path such as <work>\\<topic>_<date>}"

if [ "${1:-}" = "-f" ]; then
    [ -f "${2:-}" ] || { echo "usage: $0 -f file.ps1" >&2; exit 2; }
    snippet=$(cat "$2")
else
    [ -n "${1:-}" ] || { echo "usage: $0 'powershell snippet' | -f file.ps1" >&2; exit 2; }
    snippet=$1
fi

tmp=$(mktemp)
{
    echo '$ErrorActionPreference = "Continue"'
    if [ -n "${ADS_ROOT:-}" ]; then printf '$env:ADS_ROOT = '"'"'%s'"'"'\n' "$ADS_ROOT"; fi
    cat "$here/ads_env.ps1"
    printf 'New-Item -ItemType Directory -Force '"'"'%s'"'"' | Out-Null\n' "$ADS_REMOTE_DIR"
    printf 'Set-Location '"'"'%s'"'"'\n' "$ADS_REMOTE_DIR"
    echo 'try {'
    printf '%s\n' "$snippet"
    echo '} catch { "ERR: $_" }'
} > "$tmp"
enc=$(iconv -f UTF-8 -t UTF-16LE "$tmp" | base64 -w0)
rm -f "$tmp"

opts=(-o BatchMode=yes -o ConnectTimeout=20)
if [ -n "${ADS_KEY:-}" ]; then opts+=(-i "$ADS_KEY" -o IdentitiesOnly=yes); fi

ssh "${opts[@]}" "$ADS_HOST" "powershell -NoProfile -NonInteractive -EncodedCommand $enc" 2>&1 \
    | grep -v 'post-quantum\|store now\|upgraded\|CLIXML\|^<Objs' | tr -d '\r'
exit "${PIPESTATUS[0]}"
