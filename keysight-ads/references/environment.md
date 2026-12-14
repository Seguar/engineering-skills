# Environment: what your setup needs, and how to check each link

ADS runs headless on the simulation server; the workstation writes the netlists, pushes
them over SSH, fetches the results and runs the reference simulator. Record your own values
(SSH alias, remote folder, licence path) in the project map or your personal `CLAUDE.md`,
never in this skill and never in a file that leaves the machine. The facts below come from
ADS 2027 on one Windows server; on another version or install, treat them as hints and
check first.

## Checklist

| Item | Placeholder or default | Check |
|---|---|---|
| SSH alias of the simulation server, key login | `sim-server` (`ADS_HOST`; `ADS_KEY` if the alias carries no key) | `ssh sim-server hostname` |
| ADS install on the server | `C:\Program Files\Keysight\ADS2027` (`ADS_ROOT` otherwise) | `Test-Path "$b\bin\hpeesofsim.exe"` via `scripts/ads_remote.sh` |
| Remote work folder | `<work>\<topic>_<date>` (`ADS_REMOTE_DIR`) | created by `scripts/ads_remote.sh` on first use |
| ADS licence | FlexLM `<port>@<licence-server>`, or the Keysight licence service | section "Licence" |
| Workstation shell | Git Bash (Windows) or bash (Linux) with `ssh`, `scp`, `iconv`, `base64`, `timeout` | `bash --version` |
| Workstation Python | Python 3 with numpy (`py -3` on Windows, `python3` on Linux; `PY` for `scripts/ads_push_run.sh`) | `python3 -c "import numpy"` |
| Reference simulator | ngspice on the workstation, the same build the reference numbers came from | `ngspice --version` |

## The ADS install

| Fact | Check |
|---|---|
| Simulator banner: `hpeesofsim (*) 650.shp Jul 29 2026, MINT version 5 (64-bit windows ...)`; 6.50 is ADS 2027's internal version | first lines of any `NAME.out` |
| The bundled Python (`tools\python\python.exe`) has numpy and the `keysight.ads.*` modules; hpeesofsim needs its DLL (`python314.dll`) on `PATH` | `& $AdsPy -c "import numpy, sys; print(sys.version)"` |
| spicetoads lives in `<ADS>\spice_translator\` | `Get-ChildItem "$b\spice_translator"` |
| Whether the server has a SPICE simulator (ngspice, Xyce, LTspice, Spectre, Qucs) or other tools (MATLAB, CST, openEMS) | `Get-Command ngspice*` and a look in `Program Files` |

## Reaching the server

- SSH with a key; the remote command shell starts `powershell -NoProfile
  -NonInteractive -EncodedCommand <base64 UTF-16LE>` (`scripts/ads_remote.sh`). Put an
  alias `sim-server` in `~/.ssh/config` (Host, HostName, User, IdentityFile,
  IdentitiesOnly); the scripts default `ADS_HOST` to it. Set `ADS_HOST` (and `ADS_KEY` if
  the alias does not carry the key) only for another machine. Never write an address into
  a skill, script or note.
- SSH sessions land in session 0. Console runs of hpeesofsim work there; GUI tools do not
  belong there (`gui-evidence.md`).
- OpenSSH prints post-quantum key exchange warnings; PowerShell sends CLIXML progress
  records over SSH. `scripts/ads_remote.sh` filters both.
- Copy files with `scp` to `<work>/<dir>/` (forward slashes in the remote path, `<work>`
  written as `C:/...`).
- The same server may run CST jobs and someone's RDP desktop; see `cst-studio` for the
  shared rules there.

## Licence

- ADS seats can come from a FlexLM daemon (`lmgrd` + `agileesofd`) at
  `<port>@<licence-server>`. When that daemon runs on the server itself, no VPN is needed.
- Or the EEsof FlexLM service is stopped and licensing goes through the Keysight licence
  service; the seats are then not visible to `lmstat`. Two ADS jobs ran at once that way.
- So: before counting seats, find which path is live (`Get-Service *lm*,*Keysight*` and
  the licence tools of the install). The licence notifier process
  (`AgilentLicenseNotifier`) belongs to the logged-on desktop session; leave it alone.
- If a licence error appears, report the exact text and ask before restarting any licence
  service.

## Workstation side

- Shells: Git Bash (for the `.sh` scripts) and PowerShell 5.1 on Windows; bash on Linux.
- Python: `py -3` on Windows (`python` can be the Microsoft Store stub), `python3` on
  Linux, with numpy for `scripts/mds_raw.py` and `scripts/sp_raw.py`;
  `scripts/ads_log_check.py` needs the standard library only. Drivers also ran under
  KiCad's Python (`C:\Program Files\KiCad\10.0\bin\python.exe -u`), which also hosted an
  ngspice wrapper. Calling a bash script from Python on Windows:
  `C:/Program Files/Git/usr/bin/bash.exe`.
- The reference simulator (ngspice) runs on the workstation.

## Run times seen (ADS 2027 on one server)

- About 10 s stopwatch for a trivial RC (start-up), CPU under 1 s.
- Real transients: median about 20 s, longest about 110 s; 100-130 MB memory.
- A fatal parse error returns in under a second, which is itself a hint.
