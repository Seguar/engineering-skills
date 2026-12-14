# Environment: what your setup needs, and how to check each link

The skill assumes three roles: the workstation, the simulation server and the licence
server. Record your own values (SSH alias, paths, licence host) in the project map or your
personal `CLAUDE.md`, never in this skill and never in a file that leaves the machine.
Check each link once per machine and again after a reboot. On a Linux machine none of the
Windows paths below apply.

## 1. Roles and what each needs

| | Workstation | Simulation server |
|---|---|---|
| Role | your PC: GUI, scripts, analysis, optional local runs | Windows with GPUs and CST: heavy solves, driven over SSH |
| Needs | CST 2026 if you build, picture or solve locally; Git Bash and PowerShell 5.1 on Windows | CST 2026; OpenSSH server with key login (remote shell `cmd`); an interactive (RDP) session of the SSH account, logged on; `nvidia-smi` for a CUDA GPU |
| Shell | Git Bash, PowerShell 5.1 (Windows); bash (Linux) | `cmd` over OpenSSH; PowerShell via `-EncodedCommand` |
| Must stay true | AC power, awake, lid open if it has one | that RDP session logged on; no sleep or reboot while runs are planned |
| Check | `Get-CimInstance Win32_Processor`, `Win32_VideoController` | `ssh sim-server hostname`; `nvidia-smi` over SSH |

| Placeholder | Meaning | Used by |
|---|---|---|
| `sim-server` | SSH alias of the simulation server in `~/.ssh/config` | `CST_SERVER` (default `sim-server`) and `CST_SERVER_KEY` (optional) in `scripts/cst_status.sh` and `scripts/remote_ps.sh` |
| `<licence-server>`, `<port>` | FlexLM host and port of the CST licence | `CST_LIC_HOST`, `CST_LIC_PORT` in `scripts/cst_status.sh`; `lmutil lmstat -c <port>@<licence-server>` |
| `<work>` | work root, the same absolute path on the workstation and the server | run folders, push and fetch commands |
| `<CST install>` | `C:\Program Files\CST Studio Suite 2026` by default | section 2 |

- Same absolute work paths on both machines (`<work>\<area>\...`), so a script and its run
  table work unchanged after a push.
- A machine without `nvidia-smi` (an AMD GPU) shows per-process GPU memory in the
  performance counters `\GPU Process Memory(*)\Shared Usage` and `\Dedicated Usage`
  (instances named `pid_<pid>_...`). On a unified-memory integrated GPU the solver's field
  arrays show as **shared** usage.
- A Windows Update once restarted a server and deleted `sshd.exe`; OpenSSH had to be
  reinstalled. Power and update settings there are for the server's administrator. When
  the server disappears, ask the user, or read its event log once it is back
  (`LastBootUpTime` from `Win32_OperatingSystem`).

## 2. Paths and interpreters (Windows defaults)

| Fact | Check |
|---|---|
| Install `C:\Program Files\CST Studio Suite 2026` | the folder |
| CST Python `<CST install>\Python\python.exe`, run with `-I` (has numpy and `cst.interface`) | the file |
| CST Python libraries `<CST install>\AMD64\python_cst_libraries` (for `sys.path.insert` from another Python) | the folder |
| Batch executable `<CST install>\CST DESIGN ENVIRONMENT.exe` | the file |
| Licence tools `<CST install>\License Manager\lmutil.exe` | the file |
| Python API help `<CST install>\Online Help\Python\source\cst.interface.html`, `cst.results.html` | the files |
| `py -3` for stdlib helpers; `python` / `python3` can be Microsoft Store stubs | `py -3 --version` |

- `-I` (isolated) ignores `PYTHONPATH` and `PYTHONIOENCODING` and leaves the script's own
  folder off `sys.path`: a script that imports a sibling module needs
  `sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))`.

## 3. Memory and size (measured; one model class each, so re-measure for yours)

| Quantity | Value |
|---|---|
| Time-domain run, system RAM | about 0.42-0.46 GB per million cells (x1.10 with 8 PML layers, x2 for double precision) |
| Matrix setup phase, CPU RAM | about 0.625 GB per million cells, more than the run itself |
| GPU memory while stepping | about 0.105-0.2 GB per million cells |
| CST's own rule "100 bytes per cell" | wrongly said models fit |
| Usable memory of a 24 GB CUDA GPU | about 23 GiB with ECC off, 21.5 GiB with ECC on |
| Practical limit, one 24 GB GPU and about 100 GB of system RAM | about 110-120 million cells |
| OpenCL pool of an integrated GPU with 128 GB unified memory | 76.8 GiB |
| GPU precision on an integrated AMD GPU (OpenCL) | float only; double not available |
| Threads | the FIT solver uses physical cores only |
| Acceleration tokens | each GPU solve takes one; count tokens and frontend / solver seats with `lmutil lmstat -a` |

- Measure per phase: setup, matrix calculation (a `matrixcalc_AMD64` process exists),
  time stepping (`Time step width` appears in `Result\output.txt`). On the GPU the line
  `Synchronous communication is used for GPU` was used to detect stepping; "Simultaneous
  excitation" appears at solve start and is the wrong marker.
- Benchmarks on AC power: a small model is slow on 1 thread, and 16 threads were about as
  fast as an integrated GPU; for a big model the GPU wins. GPU and CPU S-parameters agreed to 5e-7.
- On a unified-memory machine, CST rendering shares RAM and the graphics chip with a
  running solve: start a picture process only with at least 25 GB free RAM, one at a time.

## 4. Licence path

- FlexLM at `<port>@<licence-server>`. Keep the address in your project map or personal
  `CLAUDE.md`; do not write it into files that leave the machine. Export it as
  `CST_LIC_HOST` (and `CST_LIC_PORT`) for `scripts/cst_status.sh`.
- Every machine that runs CST needs its own path to it: the site network, a VPN client on
  that machine, or a routed path (for example a server outside the site network that
  reaches the licence through a route advertised by an always-on machine inside it).
- A VPN client that needs a sign-in is gone after a reboot, and the licence with it.
- A routed path broke when the machine that advertises the route went offline. Licence
  servers of other tools (ADS) need their own route on that machine.
- Licence borrowing may be disabled; check with `lmdiag` before relying on it.
- Checks and cures: `references/licence-and-connection.md`.

## 5. GPU on the workstation

- CST 2026 supports AMD GPUs through OpenCL for the time-domain (FIT transient) solver
  only.
- A GPU that is not on CST's verified list (for example an integrated AMD GPU) needs
  `CST_HWACC_ALLOW_UNVERIFIED_HARDWARE=1` in the CST process environment **before it
  starts**. A COM/DCOM-started CST does not inherit a shell variable; setting it
  permanently in the user environment covers that case, but it is a persistent change:
  ask first. Check:
  `[Environment]::GetEnvironmentVariable('CST_HWACC_ALLOW_UNVERIFIED_HARDWARE','User')`.
- Model.log hardware line: `1 OpenCL GPU solver, AMD Radeon(TM) ...` for an AMD GPU,
  `1 CUDA GPU solver, NVIDIA ...` for an NVIDIA one.

## 6. SSH to the server

- Key only, never a password: `ssh -i <key> -o IdentitiesOnly=yes -o BatchMode=yes
  -o ConnectTimeout=10 -o ServerAliveInterval=30 sim-server`. `BatchMode` makes a wrong
  key fail at once instead of hanging at a prompt.
- Put the alias in `~/.ssh/config` (Host `sim-server`, HostName, User, IdentityFile,
  IdentitiesOnly yes). The scripts here read `CST_SERVER` (default: the alias
  `sim-server`) and `CST_SERVER_KEY` (optional). Never write an address into a skill or a
  script.
- A server with two addresses (VPN and LAN): try the one for the network you are on, then
  the other, whichever answers.
- Add `-o LogLevel=ERROR` to silence the post-quantum key exchange warning, or filter it.
- `scp` takes Windows targets with forward slashes: `"sim-server:<work>/<dir>/"`, with
  `<work>` written as `C:/...`.
- Remote `cmd` reads a file with `type C:\\...\\x.log` (escape backslashes in bash).

## 7. Shell notes

- PowerShell 5.1: no `&&` / `||`; `"${id}:"` not `"$id:"`; format `F2` not `N2`;
  `*>` writes UTF-16 LE; `Select-String -Pattern` is a regex (use `-SimpleMatch` for
  labels with `+`); COM by-ref arguments need `[ref]` (`$w.Quit([ref]0)`); `-STA` for COM;
  `$null = $p.Handle` before `$p.WaitForExit(timeout)` or `ExitCode` stays empty; a
  function named like an alias (`Compare`) is shadowed; nested quotes inside `"$( ... )"`
  break, compute them separately.
- MSYS PIDs (bash `ps`) differ from Windows PIDs (`tasklist`, `Get-Process`).
- A Stop-Process loop once matched its own shell; match on the full command line and
  exclude your own `$PID`.
- Bash reads a running script incrementally: never edit or replace a script file a running
  job uses; stop your own watchers first.
- Use `CREATE_NO_WINDOW` (`0x08000000`) as `creationflags` on every `subprocess` call from
  Python, so no console window flashes on the screen.
