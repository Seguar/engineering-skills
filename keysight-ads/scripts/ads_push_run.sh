#!/usr/bin/env bash
# ads_push_run.sh - one transient run of an ADS netlist on the server, end to end:
#   push NAME.net (+ mds_raw.py) -> run hpeesofsim in <remote dir>\run_NAME -> reduce spectra.raw to
#   NAME.npz on the server with the ADS Python -> fetch NAME.out, NAME.npz, NAME_check.txt -> check.
#
# Usage:  ads_push_run.sh NAME.net TSTOP_S [TIMEOUT_S=3600] [GRID_S=1e-12]
# Env:    ADS_HOST, ADS_REMOTE_DIR, ADS_KEY, ADS_ROOT as for ads_remote.sh; PY = local Python for the log check
#         (default: py -3 in Git Bash, python3 elsewhere).
# Files the netlist #includes (translated vendor models) must already sit in ADS_REMOTE_DIR,
# referenced by absolute path with forward slashes.
# Exit:   0 only if the log check passes AND the run reached TSTOP. Results land in the current folder.
#         2 on a bad argument, 3 if the server cannot be reached or the push fails.
# Deletes first: local NAME.out, NAME.npz, NAME_check.txt (current folder) and, on the server, the
#         previous results inside <remote dir>\run_NAME only, so no stale result can pass for a new one.
set -uo pipefail

here=$(cd "$(dirname "$0")" && pwd)
net=${1:?usage: ads_push_run.sh NAME.net TSTOP_S [TIMEOUT_S] [GRID_S]}
tstop=${2:?give the Tran StopTime in seconds}
tmo=${3:-3600}
dt=${4:-1e-12}
name=$(basename "$net" .net)
# NAME, TSTOP, TIMEOUT and GRID are pasted into a remote PowerShell snippet (Remove-Item included):
# allow only plain names and numbers, so a wildcard or quote cannot widen what is deleted.
[[ "$name" =~ ^[A-Za-z0-9_.-]+$ ]] || { echo "FAIL: netlist name '$name' must match [A-Za-z0-9_.-]"; exit 2; }
for v in "$tstop" "$dt"; do
    [[ "$v" =~ ^[0-9.]+([eE][-+]?[0-9]+)?$ ]] || { echo "FAIL: '$v' is not a number in seconds"; exit 2; }
done
[[ "$tmo" =~ ^[0-9]+$ ]] || { echo "FAIL: TIMEOUT_S '$tmo' must be whole seconds"; exit 2; }
ADS_HOST=${ADS_HOST:-sim-server}; export ADS_HOST
: "${ADS_REMOTE_DIR:?set ADS_REMOTE_DIR}"
rdir=${ADS_REMOTE_DIR//\\//}                      # scp wants forward slashes (C:/...)
opts=(-q -o BatchMode=yes -o ConnectTimeout=20)
if [ -n "${ADS_KEY:-}" ]; then opts+=(-i "$ADS_KEY" -o IdentitiesOnly=yes); fi
quiet() { grep -v 'post-quantum\|store now\|upgraded' || true; }

# No stale result may pass for a new one.
rm -f "$name.out" "$name.npz" "${name}_check.txt"

# The folder must exist before scp writes into it.
bash "$here/ads_remote.sh" '"remote folder ready"' || { echo "FAIL: cannot reach $ADS_HOST"; exit 3; }
scp "${opts[@]}" "$net" "$here/mds_raw.py" "$ADS_HOST:$rdir/" 2>&1 | quiet
if [ "${PIPESTATUS[0]}" != 0 ]; then echo "FAIL: push of $net failed (the remote copy may be old)"; exit 3; fi

timeout $((tmo + 300)) bash "$here/ads_remote.sh" "
New-Item -ItemType Directory -Force run_$name | Out-Null
Copy-Item -Force $name.net run_$name\\
Set-Location run_$name
Remove-Item spectra.raw,$name.out,$name.err,$name.npz,${name}_check.txt -ErrorAction SilentlyContinue
Run-ADS $name.net $tmo
if (Test-Path spectra.raw) { & \$AdsPy -I ..\\mds_raw.py reduce spectra.raw $name --tstop $tstop --dt $dt 2>&1 | Out-String -Width 200 } else { 'no spectra.raw written' }
Get-Content $name.out | Select-String -Pattern 'Error|Warning|not a valid|100%|stopwatch' | Select-Object -Last 8 | Out-String -Width 200
"
echo "remote call exit $?"

# Fetch with retries: a dropped scp leaves a truncated file; fetch again, do not re-run.
# A fetch counts only when scp itself reports success; a file left over from failed tries is removed.
rc=0
for f in "$name.out" "$name.npz" "${name}_check.txt"; do
    got=0
    for i in 1 2 3; do
        scp "${opts[@]}" "$ADS_HOST:$rdir/run_$name/$f" . 2>&1 | quiet
        if [ "${PIPESTATUS[0]}" = 0 ] && [ -s "$f" ]; then got=1; break; fi
        echo "fetch $f failed (try $i)"
    done
    if [ $got = 0 ]; then rm -f "$f"; echo "FAIL: $f not fetched"; rc=1; fi
done

if [ -s "$name.out" ]; then
    # PY overrides the local Python; default: the py launcher in Git Bash (python3 may be a Store stub there), else python3
    case "${OSTYPE:-}" in msys*|cygwin*) py=${PY:-py -3} ;; *) py=${PY:-python3} ;; esac
    $py "$here/ads_log_check.py" "$name.out" || rc=1
else
    echo "FAIL: no $name.out fetched"; rc=1
fi
if ! grep -q 'reached_end=True' "${name}_check.txt" 2>/dev/null; then
    echo "FAIL: ${name}_check.txt missing or reached_end is not True"; rc=1
fi
echo "$name: $([ $rc = 0 ] && echo OK || echo NOT OK)"
exit $rc
