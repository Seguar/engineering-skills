#!/usr/bin/env bash
# cst_status.sh - one read-only snapshot of every place a CST job can be: this workstation, the simulation server, local watchers.
# Starts and stops nothing. Run it first whenever you pick up CST work.
# The local part runs PowerShell, so it needs a Windows workstation (Git Bash); the server part needs ssh, iconv, base64.
#
# usage:  bash cst_status.sh [LOCAL_LOG]      LOCAL_LOG = also print the last lines of this local run log
# env:    CST_LIC_HOST     licence server host <licence-server> (keep it in your project map or personal CLAUDE.md); unset = licence check skipped
#         CST_LIC_PORT     licence port <port> (default 27000, the usual FlexLM port; set yours)
#         CST_SERVER       SSH alias or user@host of the simulation server (default "sim-server"); CST_SERVER_KEY optional key file
#         CST_JOB_PATTERN  regex for your own job command lines (default: scripts run by CST's Python, *_chain.ps1, run_*.sh)
#         CST_SERVER_LOG   Windows path of a chain/console log on the server to tail (optional)
#         CST_TASK         scheduled-task name on the server to query (optional)
#         CST_SKIP_SERVER  set to 1 to skip the server part
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
LIC=${CST_LIC_HOST:-}
PORT=${CST_LIC_PORT:-27000}
PAT=${CST_JOB_PATTERN:-'CST Studio Suite 2026\\Python\\python\.exe|_chain\.ps1|run_[A-Za-z0-9_]*\.sh'}

lic_ps() {  # PowerShell snippet: TcpClient connect with a 4 s timeout
  if [ -z "$LIC" ]; then echo '"licence: CST_LIC_HOST not set - check skipped"'; return; fi
  cat <<EOF
\$t = New-Object Net.Sockets.TcpClient; \$a = \$t.BeginConnect("$LIC", $PORT, \$null, \$null)
if (\$a.AsyncWaitHandle.WaitOne(4000) -and \$t.Connected) { "licence port: reachable" } else { "licence port: NOT reachable - CST cannot start here; running solves wait for the frontend licence" }
\$t.Close()
EOF
}

echo "== $(date '+%Y-%m-%d %H:%M:%S')"
echo "== this workstation"
powershell -NoProfile -NonInteractive -Command "
$(lic_ps)
Get-CimInstance Win32_OperatingSystem | ForEach-Object { 'RAM free {0:F1} GB of {1:F0}' -f (\$_.FreePhysicalMemory/1MB), (\$_.TotalVisibleMemorySize/1MB) }
\$b = Get-CimInstance Win32_Battery -ErrorAction SilentlyContinue; if (\$b -and \$b.BatteryStatus -eq 1) { 'POWER: on battery - do not start a solve' }
\$s = Get-Process Solver_HF_TD_AMD64 -ErrorAction SilentlyContinue
if (\$s) { \$s | ForEach-Object { 'solver pid {0}  CPU {1:F0} s  WS {2:F1} GB  (sample twice to see progress)' -f \$_.Id, \$_.CPU, (\$_.WorkingSet64/1GB) } } else { 'solver: none' }
Get-CimInstance Win32_Process | Where-Object { (\$_.Name -match 'CST DESIGN|modeler_AMD64|matrixcalc') -or (\$_.CommandLine -match '$PAT' -and \$_.ProcessId -ne \$PID) } |
  ForEach-Object { 'proc {0} {1} | {2}' -f \$_.ProcessId, \$_.Name, ((\$_.CommandLine -replace '\s+',' ') -replace '^(.{0,110}).*$','\$1') }
" | tr -d '\r'

echo "== local watchers / chains (Git Bash processes)"
ps -ef 2>/dev/null | grep -E "run_.*\.sh|watch|queue" | grep -v grep | cut -c1-130 || true

if [ "${CST_SKIP_SERVER:-0}" != "1" ]; then
  echo "== simulation server (${CST_SERVER:-sim-server})"
  SNIP="$(lic_ps)
\$g = (nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader) 2>\$null; 'GPU ' + \$g
Get-CimInstance Win32_Process | Where-Object { (\$_.Name -match 'CST DESIGN|Solver_HF|modeler_AMD64|matrixcalc') -or (\$_.CommandLine -match '$PAT' -and \$_.CommandLine -notmatch 'EncodedCommand') } |
  ForEach-Object { 'proc {0} {1} | {2}' -f \$_.ProcessId, \$_.Name, ((\$_.CommandLine -replace '\s+',' ') -replace '^(.{0,110}).*$','\$1') }
"
  if [ -n "${CST_TASK:-}" ]; then
    SNIP="$SNIP
'task ${CST_TASK}: ' + ((schtasks /Query /TN '${CST_TASK}' /FO LIST 2>\$null | Select-String 'Status|Next Run') -join '; ')"
  fi
  if [ -n "${CST_SERVER_LOG:-}" ]; then
    SNIP="$SNIP
'--- server log (last 6)'
Get-Content '${CST_SERVER_LOG}' -Tail 6"
  fi
  bash "$HERE/remote_ps.sh" "$SNIP" || echo "simulation server not reachable over SSH (asleep, other network, or sshd gone - tell the user)"
fi

if [ -n "${1:-}" ]; then
  echo "== local log $1 (last 5)"
  tail -n 5 "$1" 2>/dev/null | tr -d '\r' || echo "cannot read $1"
fi
