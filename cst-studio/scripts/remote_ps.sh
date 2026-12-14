#!/usr/bin/env bash
# remote_ps.sh - run a PowerShell snippet on the Windows simulation server over SSH without quoting problems.
# The snippet is sent as -EncodedCommand (UTF-16LE base64), so $vars, quotes, pipes and backslashes arrive untouched.
#
# usage:  bash remote_ps.sh 'Get-Process Solver_HF_TD_AMD64 -ErrorAction SilentlyContinue'
#         bash remote_ps.sh -f snippet.ps1
# env:    CST_SERVER      SSH alias or user@host of the server (default: the alias "sim-server" from ~/.ssh/config)
#         CST_SERVER_KEY  optional private key file; when set, -i KEY -o IdentitiesOnly=yes is added
#
# Read-only use is the norm. Anything that starts or stops work on the server needs the user's OK first.
# Key-only: BatchMode=yes makes a missing key fail at once instead of waiting at a password prompt.
set -u
H=${CST_SERVER:-sim-server}
KEYOPT=()
if [ -n "${CST_SERVER_KEY:-}" ]; then KEYOPT=(-i "$CST_SERVER_KEY" -o IdentitiesOnly=yes); fi
if [ "${1:-}" = "-f" ]; then
  SNIP=$(cat "${2:?usage: remote_ps.sh -f file.ps1}")
else
  SNIP=${1:?usage: remote_ps.sh 'powershell code' | -f file.ps1}
fi
ENC=$(printf '%s' "$SNIP" | iconv -f UTF-8 -t UTF-16LE | base64 -w0)
# Filter only text noise (key-exchange warning, CLIXML progress); never pipe binary output through this script.
ssh "${KEYOPT[@]}" -o BatchMode=yes -o ConnectTimeout=10 -o LogLevel=ERROR "$H" \
    "powershell -NoProfile -NonInteractive -EncodedCommand $ENC" 2>&1 \
  | grep -v 'post-quantum\|store now\|upgraded\|CLIXML\|^<Objs' | tr -d '\r'
exit "${PIPESTATUS[0]}"
