---
name: cst-studio
description: >-
  Project-independent manual for operating CST Studio Suite 2026 from scripts: a
  workstation (GUI, optional local runs), a Windows simulation server with GPUs over SSH
  and a FlexLM licence server on the site network or VPN. Covers models built or changed
  by script (cst.interface, VBA history, RunScript macros), runs on the workstation or the
  server (interactive scheduled task), queues, monitoring (Model.log, output.txt,
  watchers), stopping runs, fetching results, cst.results and Storage.sdb, Touchstone and
  far-field exports, clean model pictures, memory estimates, convergence caveats and
  reporting. Use it for any CST task in any project, even when CST is not named - "is the
  sim still running", "re-run the sim on the server", "why is the solve so slow", "export
  the S-parameters", "picture of the model" - and for errors such as "Could not connect to
  a DE", "Waiting for frontend license", "already open in another instance" or "Cannot
  connect to license server", a .cst file, mesh cells or a stuck scheduled task.
---

# CST Studio Suite: operating it on the workstation, the simulation server and the licence server

This skill is how CST is driven in any project: which machine does what, how to build,
launch, queue, watch, stop, fetch, export, picture and report, and the traps that already
cost hours. It holds no design: band, geometry, stop levels and acceptance numbers come
from the project.

- If the project has its own skill or project map, load it as well. Project facts there
  (run tables, toolchains, run names, folders, requirements) win over the defaults here.
- Companions: `pcb-si` (what to simulate for board signal integrity and how to judge it),
  `engineering-project` (house rules, multi-session work, the full report rule),
  `keysight-ads` (the other licensed simulator on the server).
- Not here: project toolchains (array kits, isolation chains, tuning loops). They live in
  project skills; this skill gives the patterns they are built from.
- Machines are named by role: the workstation, the simulation server (SSH alias
  `sim-server`), the licence server (`<port>@<licence-server>`). What each needs: "What
  your setup needs" below.

## First steps in a project

1. **Snapshot first, change nothing.** Run `bash scripts/cst_status.sh` (environment
   variables in the script header). It shows licence reachability from both machines,
   free RAM, running solvers and CST processes, local watchers, and the server's GPU,
   processes and scheduled tasks. Reason: most "CST is broken" moments were a lost
   licence or someone else's run.
2. **Read the project map and the coordination file** if one exists (machine bookings,
   run owners, hand-overs). Book a machine before you load it.
3. **Check whether existing results already answer the question.** House rule: do not
   start a new run when the stored results already hold the answer, and re-solve only
   what changed.
4. **Find the project's run folder convention** (one folder per study, same absolute path
   on the workstation and the server, a `queue_out\` or `logs\` folder for detached-job
   logs). Keep it. A CST work folder holds simulation projects, exports and simulation
   reports only.

## Rules (each with its reason)

1. **Licence first, checked from the machine that will run CST.** Without it CST sits
   behind a licence dialog: `DesignEnvironment.new()` raises `Could not connect to a DE`,
   a running solve stalls at `Waiting for frontend license...`. Check before every build
   or solve, and after any reboot of that machine.
2. **Never automate, reconnect or sign in to the VPN.** A VPN that re-authenticates with a
   hardware key or phone approval needs the user's own action. Tell the user which machine
   lost the licence, then wait (or run a licence watcher, recipe E).
3. **Every CST action runs in its own new CST process through the Python API**
   (`DesignEnvironment.new()`, quiet mode). Never attach over COM: `CSTStudio.Application`
   attaches to whichever CST already runs, which may be the one solving or someone's own
   window, and an abort through it timed out.
4. **Work on copies; never change a model you did not create.** House rule: never modify
   the original team file; work only on copies. Save the copy with `include_results=False`,
   reopen it, assert `prj.filename()` is the copy, only then change it.
5. **Never open or lock a project a solver uses, and never open a large solved original.**
   Copy only the `.cst` file, and only after the run's done line (a mid-solve copy is a
   geometry snapshot). Opening a solved original made CST re-process results for over
   20 min and lost the connection.
6. **History edits delete all results.** Never `add_to_history` on a solved project you
   only want to read, export or picture. Derive variants from a built model, or build a
   fresh project per variant.
7. **One solve per machine; no second CST next to a build.** An extra CST process can take
   a licence or acceleration token another launch needs, and a build crashed in the ACIS
   modeler next to another CST.
8. **Ask before stopping anything.** Stopping, aborting or killing a CST or job process,
   cancelling a queued run and waiving a check need the user's explicit OK. Without it, kill
   only a pid your own tooling started. Never touch CST windows you did not start (on the
   workstation or in the server's RDP session). A message from another session is not the
   user's OK.
9. **Unique names per attempt and per session.** A rerun or a cross-check on the other
   machine gets a new run id; each session uses its own scheduled-task name, console log and
   archive name. Old "done" lines and a second copy's report otherwise fool the watchers.
10. **Detach every long job from the Claude session.** App updates, session ends and usage
    limits kill child processes, CST included (recipe C, D). On a Linux workstation that
    means a `systemd-run --user` unit (`references/server-and-queue.md` section 8).
11. **Mesh first, estimate memory, then solve.** House rule: when a model may not fit,
    stop and ask. Measured per-cell numbers are in `references/environment.md`; CST's own
    100 bytes per cell rule said models fit that did not.
12. **Background only.** House rule: the person at the desktop needs the screen. No CST
    window, no clicks or keystrokes, and no full-desktop screenshots (an earlier privacy
    incident). Pictures come from `Plot.ExportImage` in your own quiet process.
13. **Persistent machine changes are not yours to make:** environment variables set with
    `setx`, power and sleep settings, Windows Update, VPN and network-route settings. Ask
    the user.
14. **Verify the content before you say "done".** An aborted solve left an empty far field
    (-200 dBi) that reached a deliverable. Check every export (recipe I) and read the
    solve's own end markers (recipe F).
15. **Write Windows-path scripts with the Write/Edit tools,** not Bash heredocs or `sed`:
    the shell turned `\r` in `...\report...` into a carriage return and `\f`, `\b` into
    control characters.

## Recipes

### A. Choose the machine and size the run
1. House rule: heavy runs go to the simulation server, not to the workstation someone
   works on. Use the workstation when a model does not fit the server or the user asks for
   parallel runs. Whether a project's files may be copied to the server is a project
   fact: follow the project map, otherwise ask once before the first remote job and
   record it.
2. Get the cell count without solving (mesh only, or a dry run of your build script) and
   estimate memory per phase: matrix setup (CPU RAM) can exceed the time-stepping memory
   (GPU). Numbers and limits: `references/environment.md` section 3.
3. If it does not fit, stop and ask; propose a smaller section model or a coarser mesh.
4. Check the licence from that machine and that no other solve runs there.

### B. Build or change a model by script
Use CST's Python (`"C:\Program Files\CST Studio Suite 2026\Python\python.exe" -I`).
1. Own process: `de = ci.DesignEnvironment.new(); de.set_quiet_mode(True)`.
2. From scratch: `prj = de.new_mws()`, add each block with
   `prj.model3d.add_to_history('<caption>', vba)`, `prj.save(path)`. Refuse when the target
   exists ("move it away to rebuild"); never overwrite silently.
3. From an existing model: `open_project(src)`, `save(copy, include_results=False)`,
   `close()`, `open_project(copy)`, assert the filename, then add history blocks.
4. Validate every input **before** the first history step; a failure after some steps
   leaves a half-built model. Give the build script a `--dry-run` that prints planned
   geometry, ports, mesh and RAM and starts no CST.
5. Check the inherited history of a model someone gave you: one model's last acceleration
   block set `UseParallelization False`, so every solve ran on one thread. Append your own
   acceleration block right before the solve.
6. Parameter change on a built model without a rebuild: a RunScript macro with
   `StoreParameter` + `RebuildOnParametricChange False, False`, then `run_solver()`.
7. When you change a build script that existing runs depend on, diff the dry-run output of
   all of them, old script against new: only the new run may differ.
8. Close in `finally`: `prj.close()`, `de.close()`; if your own pid is alive 60 s later,
   kill only that pid.
VBA blocks, RunScript pattern and API names: `references/api-and-vba.md`.

### C. Run on the workstation
1. AC power, awake, lid open if it has one: on battery the CPU is power-limited, and
   sleep, hibernation or a restart killed long runs. Persistent power settings are not
   yours to change (rule 13).
2. If the workstation's GPU is not on CST's verified list (for example an integrated AMD
   GPU), set `CST_HWACC_ALLOW_UNVERIFIED_HARDWARE=1` in the process before CST starts.
   Setting it permanently in the user environment is a persistent change (rule 13); check
   with `[Environment]::GetEnvironmentVariable('CST_HWACC_ALLOW_UNVERIFIED_HARDWARE','User')`.
3. Solve with `m.run_solver()` in your own process (it pauses and resumes on a licence
   drop). Never the batch command line `-m -r` for long solves: it pauses forever.
4. Detach: `nohup bash run.sh > <log> 2>&1 & disown` from Git Bash, or
   `start "" /min powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -STA -File <job>.ps1`
   from a `.cmd` (independent of the Claude app).

### D. Run on the simulation server
1. Snapshot: server idle (no CST or job process of anyone), licence reachable **from the
   server**, GPU free.
2. Syntax-gate and push: `py -3 -c "import ast,sys; ast.parse(open(sys.argv[1]).read())" x.py && push && launch`
   (`python3` on Linux). Push scripts, the run table and the base project without its
   `Result` folder to the same absolute path on the server.
3. Launch only through an interactive scheduled task in the logged-on RDP session of the
   account you SSH in as:
   `schtasks /Create /F /TN <task> /TR "<task.cmd> <args>" /SC ONCE /ST 23:59 /IT`, then
   `schtasks /Run /TN <task>` (output must say "Attempted to run"), then 5 s later
   `schtasks /Change /TN <task> /DISABLE`. Reasons: plain SSH and WMI launches run in
   session 0 and hang at `DesignEnvironment.new()`; the ONCE 23:59 trigger otherwise
   re-runs the job that night.
4. The `.cmd` sets the GPU variable and runs
   `"<CST python>" -I <script> %* >> <own console log> 2>&1`; for a plain solve the
   script can be `scripts/cst_solve.py` (pushed with the project).
5. Start a watcher (recipe F). Details, chain design and exit codes:
   `references/server-and-queue.md`.

### E. Queue, chain and wait for the licence
- One chain script per launch runs the runs in order: build (up to 3 attempts, 2 min
  apart, for licence blips), solve once, write `<run> done`; last line
  `chain done: <list>`. A failed build writes a skip line and **no** done line; watch for it.
- Queue after a running chain: wait until the chain log's last line is exactly
  `chain done: <list>`, then check idle + licence, push, launch.
- To change a running queue, restart the chain with the remaining runs. Never rename a
  run inside a running chain (its retries idled the GPU).
- Licence watcher, for a licence that is down while a run should continue once it is
  back: poll the licence port every 15 min, start only after two successes 2 min apart
  (`references/licence-and-connection.md` section 4).

### F. Monitor
- `bash scripts/cst_status.sh [<run-log>]`; sample the solver's CPU time twice to see
  progress.
- `<project>\Result\output.txt`: `Waiting for frontend license...` = licence lost,
  `...successfully retrieved` = resumed, `Time step width` = time stepping started.
- `<project>\Result\Model.log`: CST appends after a killed solve; only the last run counts
  (from the last `According to the selected features the <` banner). `Solver finished at:`
  marks a finished solve. `py -3 scripts/model_log_summary.py <Model.log>` (`python3` on
  Linux) prints the last run's cells, steps, hardware, times, peak memory and finished
  flag.
- Watchers accept a done line only after the latest start marker of that run **and** after
  the log length at watcher start. Fire document rebuilds on the solve report (OK +
  expected hardware line) and a result file unchanged for 2 min, not on a log line.
- Long solves: log a heartbeat (free RAM, licence reachability, count of
  `Waiting for frontend license`), and a watchdog of max(1 h, 3 x planned hours) of awake
  time for unexplained slowdowns.

### G. Stop or replace a run (only with the user's OK)
Order: local watchers and waiters first (so nothing reacts), then the server task, chain,
solver and CST processes you listed by pid, then workstation ones. `schtasks /End /TN <task>`
ends a task's instance. Append "STOPPED by the user (reason)" to each log; queue the
replacement under a new run id; update the coordination file.

### H. Fetch and read results
- Fetch exports and logs, never whole projects: on the server
  `tar -C <root> -czf <archive>.tgz results logs` (Windows `tar.exe`), one `scp`, untar
  locally. Never pipe binary tar output through an ssh wrapper that filters stderr (hung).
- Read results without a CST process: `cst.results.ProjectFile(path, allow_interactive=False).get_3d()`
  then `get_tree_items()`, `get_run_ids(item)`, `get_result_item(item, run_id)`,
  `get_xdata()` / `get_ydata()`. It needs no Design Environment, so it works over plain SSH.
- Or copy `Result\Storage.sdb` and open the copy read-only in sqlite
  (`?mode=ro&immutable=1`); close the connection before deleting the copy.
- `1D Results\S-Parameters\S<p>,<label>` exists only for excited ports.

### I. Export S-parameters and far fields
- Touchstone: the `TOUCHSTONE` block in a RunScript macro (`references/api-and-vba.md`),
  renormalised to the reference impedance, file `<stem>.s<n>p`.
- Far field: select the tree item, set up `FarfieldPlot`, `ASCIIExport`; check the file
  exists. Count `Result\farfield*.ffm` first (0 = nothing to export).
- Reject an export with max gain at or below -199 dBi (empty far field from an aborted
  solve). Sweep all monitor frequencies before concluding: coarse sampling hid in-band dips.
- Simultaneous excitations: phases are time shifts referred to a reference frequency; set
  it to the band centre and use unwrapped phases (`references/api-and-vba.md`).

### J. Clean model pictures
Copy only the `.cst` to a work folder, open the copy in your own quiet process, delete
ports and lumped elements in the unsaved copy (VBA cannot hide port symbols), hide the
bounding box, export views with `m.Plot.ExportImage(png, 2400, 1500)`, close without
saving, delete the copy. Display-only recolouring (`Material .ChangeColour` in a RunScript
macro) keeps results. Only attended (screen unlocked), licence reachable, and started after
the solves you care about have their tokens. While a workstation solve runs: at least 25 GB
free RAM, one picture process, stop if the solve slows. Caption every picture with what it
shows. Details: `references/api-and-vba.md` section 6.

### K. Read and report results
Read `references/numerics-and-reporting.md` before quoting numbers. In short: state the
setup with every number, the convergence of runs that hit the time cap, what else changed
in a comparison, and what is not proven; compare runs only on the same grid; report in the
order tested / how / results / conclusions / ways to resolve. Word reports: build a copy
from raw OOXML and check the layout with `scripts/render_docx_pages.ps1`.

## Before you report "done"
- The solve report or Model.log of the last run says finished; no
  `Waiting for frontend license` left unresolved; hardware line as expected.
- Every export has content (file exists, sensible range, no -200 dBi).
- Numbers carry their setup, convergence caveat and source; comparisons are like for like.
- Watchers, tasks and temporary copies you created are gone or listed; the server task is
  disabled; nothing of another person or another session was touched.

## Traps

| Symptom | Cause | Fix |
|---|---|---|
| `TimeoutError('Could not connect to a DE with pid N')`, exit 4 | Licence unreachable from that machine; CST waits on a dialog | Check the licence port and `lmutil lmstat` there; tell the user; rerun under a new id |
| `output.txt` ends `Waiting for frontend license...`, solver CPU flat | Licence dropped mid-solve | Tell the user; after reconnect check `...successfully retrieved` |
| Batch `-m -r` solve never resumes after a VPN drop | Batch mode pauses forever on licence loss | Solve via the Python API `run_solver()` |
| Server launch hangs at `DesignEnvironment.new()` | Started in session 0 (plain SSH, WMI) | `/IT` scheduled task in the logged-on RDP session |
| Same job runs again at 23:59 | ONCE trigger of the task left enabled | `schtasks /Change /TN <task> /DISABLE` 5 s after `/Run` |
| Run logged `REFRESH_OK` / result written, task still Running, no fetch | The driver python hung closing the DE (`Eventloop 'Pump(idle)' stopped: error closing DE`), DE already gone | Check the result files exist; `schtasks /End` that task only and kill its python by pid after checking the command line; then fetch |
| Server task ends "result 1", console log empty | Its `>>` console log is held by an earlier stuck run | Own console log and task name per session |
| `open_project` fails "already open in another instance" | Project open in a desktop CST or a concurrent build | Copy with `shutil.ignore_patterns('*.lok')`; work on the copy |
| Picture job hangs > 10 min while opening | It opened a large solved original | Kill only that own process; use a bare `.cst` copy |
| Results vanished after a script ran | `add_to_history` on a solved project | Never edit history on projects you only read; re-derive |
| Solve takes ages, one core busy | Inherited history set `UseParallelization False` | Append an acceleration block before the solve |
| Model.log says "Acceleration mode: CPU" on a GPU run | That line is about the mesher | Read the `hardware type:` line |
| `run_solver()` raised "Terminated on unknown error", Model.log has `Solver finished at:` | Inherited template post-processing failed | Tolerate only if every error is template post-processing |
| Far field max gain -200 dBi | Solve aborted before results | Reject; re-solve |
| Macro fails at once after a small edit | Unknown method or duplicate `Dim` fails the whole macro at compile | Probe methods in small macros; scan Dims |
| Watcher fires at once or never | Old done line matched / build failed without a done line | Offset + marker rule; look for the skip line |
| ACIS modeler crash during a big build | Another CST ran next to it | Build uncontended; move the partial build aside |
| Image export fails, stale `Model.lok` | Locked screen in an unattended job | No images in unattended jobs |
| Fetch crawls (~0.25 MB/s) | The VPN path to the server is relayed, not direct | Check the route with the VPN client's own status or ping; fetch gzipped exports only |
| Log or list from Python has `\r` in bash | Windows text mode writes CRLF | `newline='\n'` for files bash reads |
| `UnicodeEncodeError` in CST Python | `-I` ignores `PYTHONIOENCODING` | `sys.stdout.reconfigure(encoding='utf-8')` or write a file |

More traps (API, VBA, far field, PowerShell): `references/api-and-vba.md` section 8 and
`references/environment.md` section 7.

## What your setup needs

Record your own values (alias, paths, licence host) in the project map or your personal
`CLAUDE.md`, never in this skill. Checks and details: `references/environment.md`.

- **Workstation** (Windows or Linux): CST Studio Suite 2026 if you build, picture or solve
  locally (default `C:\Program Files\CST Studio Suite 2026`). On Windows: Git Bash and
  PowerShell 5.1 (no `&&`), `py -3` for stdlib helpers, CST's own Python for
  `cst.interface` / `cst.results`.
- **Simulation server** (Windows, GPUs): CST Studio Suite 2026, OpenSSH with key login and
  remote shell `cmd`, an SSH alias `sim-server` in `~/.ssh/config`, an interactive (RDP)
  session of that SSH account logged on, and the same absolute work paths as the
  workstation (`<work>`).
- **Licence server:** FlexLM at `<port>@<licence-server>`, reachable from every machine
  that runs CST (site network, a VPN client on that machine, or a routed path for the
  server). Export the host as `CST_LIC_HOST` (and `CST_LIC_PORT`) for
  `scripts/cst_status.sh`; never write it into a file that leaves the machine.

## Scripts

| Script | What it does | Tested |
|---|---|---|
| `scripts/cst_status.sh [LOG]` | Read-only snapshot of the workstation and the server; env `CST_LIC_HOST`, `CST_LIC_PORT`, `CST_SERVER` (default `sim-server`), `CST_SERVER_KEY`, `CST_JOB_PATTERN`, `CST_SERVER_LOG`, `CST_TASK`, `CST_SKIP_SERVER`. The local part needs PowerShell (Windows workstation) | local part run on a Windows workstation; server part not run end to end |
| `scripts/cst_solve.py PROJECT.cst [--force] [--dry-run]` | Solve one project (a copy you own) in its own quiet CST process; refuses next to another solver; report whose last line is `RESULT: SOLVE ...`; exit codes 0-4 as in `references/server-and-queue.md` | guards and dry run run with plain Python; the CST part not run end to end |
| `scripts/remote_ps.sh 'code'` / `-f file.ps1` | PowerShell on the server over SSH as `-EncodedCommand` (no quoting layers); env `CST_SERVER`, `CST_SERVER_KEY` | `bash -n` and a dry run with a stand-in ssh; not run against a server |
| `scripts/model_log_summary.py LOG [--json]` | Last run of a Model.log: finished, cells, steps, hardware, times, peak memory | run on a real Model.log |
| `scripts/render_docx_pages.ps1 -Docx X -OutDir Y [-Clean]` | Every page of a .docx to PNG through a private hidden Word; refuses an OutDir that already holds `page*.png` unless `-Clean` | parse check only, not run end to end |

If running a `.ps1` with `-ExecutionPolicy Bypass -File` is blocked, paste its body into
the PowerShell tool.

## References

| File | Read it when |
|---|---|
| `references/environment.md` | You set up a machine, pick one, size a run, check the licence path, or a fact may not apply to the machine you are on |
| `references/licence-and-connection.md` | Any licence, VPN, network route, SSH or "server gone" problem, or "Cannot connect to license server" |
| `references/api-and-vba.md` | You write a build, solve, export or picture script, or a VBA macro |
| `references/server-and-queue.md` | You launch, chain, queue, watch or fetch runs on the server, or design a stage toolchain |
| `references/numerics-and-reporting.md` | You set stop rules, boundaries, excitations, or quote, compare and report results |
