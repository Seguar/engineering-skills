---
name: matlab-engineering
description: >-
  Project-independent skill for headless MATLAB in engineering work (RF, DSP, system
  simulation, instrument scripts) on the workstation or a simulation server. Covers
  matlab -batch runs with -logfile, exit codes and sentinel lines; long runs on a Windows
  server through an interactive scheduled task; a layout with config functions and
  run-id result folders; reproducibility (rng seeds, sha256-frozen plans,
  validation.json, negative controls, an independent Python audit); checkpoints and
  progress.json; MAT -v7 / -v7.3, JSON and CSV exchange with Python; figures; runtests
  and assert invariants; the house code style (App Designer exports, TCP / VISA / 89600
  VSA control). Use it for any MATLAB task in any project, even when MATLAB is not
  named - "run the simulation", "is the MATLAB job still running", "I don't see
  anything running on the server", "rerun the campaign", "audit the results", "write a
  .m script", "Subscripted assignment between dissimilar structures", "LastTaskResult
  267009", CLIXML noise in SSH output.
---

# MATLAB engineering (headless, reproducible)

This skill is the method for MATLAB work in any project: how to run it without a
window, how to lay out code and results so a run can be audited without re-running it,
how to move data to Python, and how to write code that fits the house style. It does
not hold any project's model, numbers or results.

- If the project has its own skill or project map, load it as well. Project facts there
  (paths, which machine, campaign names, acceptance criteria) win over the defaults here.
- Companions: `engineering-project` (house rules, orientation, reporting, delegation),
  `cst-studio` (the same server, SSH and RDP-session mechanics for CST),
  `dataviz` (before drawing any chart), `keysight-ads` (a second circuit simulator for
  cross-checks).

## 1. First steps in a project

1. Read the project skill / project map and the project memory folder. Look for which
   machine runs MATLAB (the workstation or the simulation server), which release, and
   the result folders.
2. Find the code root: the folder with `*.m` files, an entry script (`run_all.m`,
   `run_<campaign>.m`) and a config function (`<thing>_config.m`). Read the entry script
   top to bottom before changing anything; it says where results go.
3. List `results/` (or the project's equivalent) newest first. A run is complete only if
   its folder holds the completeness marker (a `validation.json` or the sentinel line in
   `run.log`). A folder without it is an aborted run, not a result.
4. Check whether something is running before you start anything (section 4.3). The
   simulation server may be shared with CST and ADS runs and with other people's work.
5. Read any `*_PLAN.md` / `*_RESULTS.md` next to the code: a frozen plan fixes the
   criteria, seeds and code hashes, and you must not change them (section 5).

## 2. Rules (with reasons)

| Rule | Why |
|---|---|
| Run MATLAB with `-batch`, never the desktop, on the workstation. Leave App Designer apps and instrument GUIs to the user. | House rule: background checks only; the user needs the screen. The desktop and app windows steal focus. |
| Put heavy runs (minutes to hours, many seeds, large sweeps) on the simulation server. Small checks may run on the workstation. | House rule: heavy work goes to the server. The workstation is the user's working machine. |
| On the server, start MATLAB through an interactive scheduled task in the logged-on RDP session of the server account, not straight from the SSH shell. | It is the launch that worked; it keeps running after SSH closes and the task records the exit code. |
| Never stop, kill or replace a running MATLAB job you did not start without the user's OK. | Another session or the user may own it; a killed campaign leaves an incomplete result folder. |
| Every run writes a new folder `results/<prefix>_<yyyyMMdd_HHmmss>/` and never overwrites an old one. | Old results are evidence and baselines; a later audit or comparison reads them by name. |
| Copy the source, the config and the plan into the result folder at the start of the run. | The folder then shows exactly what produced it, even after the code changes. |
| Seed every random draw (`rng(seed,'twister')`) and record the seed per case. | A run that cannot be replayed cannot be audited or debugged. |
| Write pass/fail criteria before the run; after the first run of a frozen plan, change no parameter and search no seeds. Failures stay failures. | Tuning after seeing the outcome turns a test into a fit. Preserve baseline failures. |
| Report a simulation as what it is: "behavioural simulation evidence, not hardware validation". Report wall time as a MATLAB implementation benchmark, not as the capability of the real system. | Verify artifacts, not just ended turns. Missing measured inputs are physical validation gaps; never invent them. |
| Say plainly when a batch run has finished and MATLAB has exited. If the user wants to look, open an inspection desktop on the server (4.4), never a new solve. | `-batch` leaves nothing visible, so a finished run looks like no run at all. |
| Keep absolute user-profile paths, IP addresses, instrument addresses and customer names out of code, comments and committed files. | Privacy, and the code must run on the server and on Linux hosts. |
| Ask before a licensed download, a toolbox install or anything behind the user's own sign-in. | House rule: the user decides money, licences and accounts. |

## 3. Running MATLAB without the desktop

Workstation (`matlab` on PATH; PowerShell, Git Bash or a Linux shell):

```
matlab -wait -batch "addpath('<root>/matlab'); run('<root>/matlab/run_all.m')" -logfile "<root>/logs/run_<stamp>.log"
```

- `-batch` runs the statement without desktop or splash and exits when it ends. Exit code
  0 means the statement finished; an uncaught error gives a non-zero exit (1 in the
  sources). Read the exit code and the log, never only the console.
- On Windows add `-wait`: MathWorks says the exit code can be captured only with it,
  because the `matlab` launcher may otherwise return before MATLAB ends.
- `-batch` still opens figure windows: add `-noFigureWindows` or create figures with
  `'Visible','off'`. A dialog that needs input throws an error under `-batch`.
- Each call starts a full MATLAB and checks out a licence. Group work into one `-batch`
  call instead of many small ones.
- `-logfile` captures the whole command window. Inside the code also open a
  `diary(fullfile(out,'run.log'))` so the result folder carries its own log.
- End every successful run with one sentinel line, `fprintf('<NAME>_COMPLETE %s\n', out)`,
  and wrap the body in `try ... catch err, disp(getReport(err,'extended')); diary off;
  rethrow(err); end`. The sentinel proves completion; `rethrow` keeps the non-zero exit.
- Before a long run, run a lint gate in the same call (see
  `references/headless-runs.md`, "Pre-flight") so a syntax slip fails in seconds, not
  after the queue wait.

Simulation server: edit on the workstation, copy the changed `.m` files with `scp`,
launch through an interactive scheduled task, then poll the task state and the log
tail. The exact PowerShell recipe, the encoding for SSH, and the monitoring commands
are in `references/headless-runs.md`. Read it before the first server launch of a
session.

## 4. Workflows

### 4.1 New project or new study

1. Create the layout of `references/project-layout.md`: `matlab/` (entry scripts,
   functions, config function, `validate_<x>.m`, `open_results.m`), `results/`,
   `<STUDY>_PLAN.md`, `<STUDY>_RESULTS.md`, `INTERFACES.md`, an audit script.
2. Write `bootstrap.m` first and run it once on the target machine: it records release,
   `ver`, required functions (`which`), GPU (`gpuDevice` inside `evalc` + `try`), runs a
   seeded smoke fixture with an `assert`, and writes `environment.json` plus
   `BOOTSTRAP_OK <out>`. This proves the toolboxes and licence before real work.
3. Write the config function: one function returning a struct, an argument choosing the
   variant, units in the field names (`fc_Hz`, `bw_Hz`, `loss_dB`, `p_W`, `t_s`), and a
   string field per assumed number saying where it comes from.
4. Write the entry script from the template in `references/project-layout.md`.

### 4.2 A campaign run (plan, freeze, run, audit, report)

1. Write `<STUDY>_PLAN.md`: question, cases, seeds (new held-out seeds for a re-test),
   numbered controls each with a numeric pass criterion, what "complete" means, and what
   a pass does NOT establish.
2. Freeze: hash the plan and every code file into `<STUDY>_FREEZE.json`
   (`python3 scripts/freeze_hashes.py write ...`). From now on no parameter changes.
3. Run on the server (section 3). The entry script copies sources and plan into the
   result folder and writes per-case MAT / JSON / CSV, `summary.json`, `validation.json`.
4. Audit with an independent stdlib-only Python script that first checks the freeze
   hashes (`scripts/freeze_hashes.py check`), then recomputes every pass/fail from the
   saved raw data and compares with what MATLAB stored. It writes
   `independent_<x>_validation.json` into the result folder. No simulation re-run.
5. Write `<STUDY>_RESULTS.md` (section 6 order). Big MAT files may stay on the server;
   bring JSON, CSV and logs home.

### 4.3 Monitoring and "is it still running?"

- Server: `Get-ScheduledTaskInfo -TaskName <task>` -> `LastTaskResult` 267009 means still
  running, 0 means the MATLAB process exited cleanly, 1 means an uncaught MATLAB error.
  `Get-Process MATLAB* | Select Id,SessionId,CPU` shows live processes;
  `Get-Content <log> -Tail 60` shows progress. Details in `references/headless-runs.md`.
- Inside long runs, every N steps print one `fprintf` progress line and overwrite a small
  `progress.json` in the result folder, so a poll needs no MATLAB.
- Report a run as done only when the exit code is 0, the sentinel line is in the log,
  and the marker file exists. "The turn ended" is not evidence.

### 4.4 Showing results to the user

- Pre-made figures: write them from Python or MATLAB into `<out>/figures/` (see
  `references/data-exchange.md`) and show them; that needs no window.
- Interactive look: an `open_results.m` that picks the newest folder holding
  `validation.json`, loads one MAT, prints a summary and "No solve is running. To rerun:
  ...". Launch it as a desktop session on the server's RDP session only when the user
  asks; it never starts a solve.

### 4.5 Long runs

Checkpoint per case (one MAT per `<variant>_<seed>` folder) so a restart skips finished
cases; keep per-stage `tic/toc` in a `timing` struct; reuse an earlier immutable result
folder by loading it by name instead of recomputing. Those runs were serial on CPU; a
`parfor` / `parpool` pattern is in `references/long-runs.md` with its caveats.

### 4.6 Tests and sanity checks

A simulation that runs to the end can still be wrong. Build these into
`validate_<x>.m` and into the model (catalogue in `references/testing.md`):
deterministic replay (`isequaln` of two runs with the same seed), a zero-input control
(output exactly 0), a linear scaling check (2x in gives 2x out), a closed-form
comparison on a case with a known answer, a deliberately overloaded negative control
that must fail, Monte-Carlo rates within `5*sqrt(p*(1-p)/N)`, and `assert` invariants
inside the model that stop the run. Unit tests of functions go through `runtests`.

### 4.7 Code in the house style

New code must look like the house repositories: lowerCamelCase function files, one
short function per file in `Functions/`, SI units inside the code and conversion only at
the UI or protocol boundary, `%%` section headers, App Designer apps committed with their
`_exported.m`. Keep their style, but fix the fragile habits (paths from `pwd`, bare
`load`). Full guide and patterns: `references/code-style.md`.

## 5. Reproducibility checklist

- [ ] Config function with units in field names and a source string per assumption.
- [ ] `rng(seed,'twister')` per case; seeds listed in the plan and saved per case.
- [ ] Plan and code hashed into a freeze JSON before the first run.
- [ ] Result folder per run id with `source/`, the plan, `config.json`, MAT, CSV,
      `run.log`, `summary.json`, `validation.json`.
- [ ] Every validation flag explicit, including what is not established
      (`physicalValidation=false`).
- [ ] Independent audit written and passed; it reads only saved files.
- [ ] Reproduction command written in the results doc.

## 6. Verification and reporting

Before you report "done":

1. The task / process exit code is 0 and the log ends with the sentinel line.
2. `validation.json` exists and every check in it is true, or each false one is named
   in the report as a failure (not dropped, not re-run until it passes).
3. The independent audit passed and its JSON is in the result folder.
4. Numbers in the report are read from the saved JSON / MAT, not retyped from the log.

Results document: the house report rule (full form in `engineering-project`),
TL;DR first, then five parts. **Test:** the question and what a pass does NOT establish
(simulation, not hardware). **How:** run id, host and release, "frozen plan,
pre-execution source hashes and independent audit accompany the evidence", the exact
MATLAB and audit commands to reproduce. **Results:** a table "Outcome against frozen
criteria" and what the independent audit recomputed. **Conclusions:** what the evidence
supports, and what it does not. **Ways to resolve:** the gaps (missing measured inputs,
failed controls) and what would close each. Call a vacuous metric (a rate over zero
events) vacuous instead of quoting it. Do not retune or launch another campaign on your
own after reading the outcome; propose it.

## 7. Traps

| Symptom | Cause | Fix |
|---|---|---|
| `Subscripted assignment between dissimilar structures.` at `summary(end+1)=s` kills a batch | Grown struct array; a later case returns a struct with other or reordered fields | Build the summary from a fixed field list (a function returning the same fields every time) or collect in a cell and `[c{:}]` after `orderfields`; test with two different cases before a long run |
| Batch dies but the log looks odd: `{\bError ... }\b` | `-logfile` wraps error text in brace + backspace markers | Grep the log for `Error` and the sentinel, not for exact lines |
| Stack ends in `Error in run (line ...) evalin('caller', ...)` | Script started through `run(...)`; the frame is `run` itself | Read the frame above it; it names your script and line |
| SSH output full of `#< CLIXML` and `Preparing modules for first use.` | PowerShell progress records of the ScheduledTasks module are serialised over SSH | First line of the remote script: `$ProgressPreference='SilentlyContinue'` |
| `LastTaskResult` 267009 | Not an error: SCHED_S_TASK_RUNNING (0x41301) | Poll again; 0 = finished, 1 = MATLAB error |
| A figure window pops up on the workstation during a "headless" run | `-batch` still displays figures | `-noFigureWindows`, or `figure('Visible','off')` + `exportgraphics` |
| Nothing visible on the server after a run | `-batch` has no window and MATLAB exited | Say it finished; open `open_results.m` in a desktop only on request (4.4) |
| `checkcode` reports `MSNU` | A `%#ok` pragma whose warning no longer occurs | Harmless; remove the stale pragma when you touch the line |
| Large integer IDs or sample indices wrong in Python | JSON numbers become doubles; above 2^53 they lose precision | Keep `uint64` in MAT; in JSON also write `char(string(x))` decimal strings; subtract `uint64` before converting |
| Python gets a dict where it expected a list, or a flat list for a matrix | `jsonencode` writes a 1-element array as a scalar or object and a matrix as nested or flat lists | Normalise in Python (`arr()`, `matrix()` helpers in `references/data-exchange.md`) |
| `save` fails or warns for a big variable | `-v7` cannot hold variables over 2 GB | Use `-v7.3` (HDF5) for large structs, `-v7` for small files |
| Script works for you, fails on the server or another cwd | Paths from `pwd`, literal `\`, bare `load koef` | `root = fileparts(fileparts(mfilename('fullpath')))`, `fullfile`, `S = load(f)` |
| A run "succeeds" with an empty result | No guard on the reference fixture | `assert(~isempty(peaks), 'Empty result in reference fixture')` and similar guards |
| Reusing the CST launch line (`schtasks ... /SC ONCE /ST 23:59 /IT`) for MATLAB | That recipe carries a time trigger it does not need here | Use the trigger-less recipe of `references/headless-runs.md`: register, start by hand, then `Disable-ScheduledTask` |

## 8. What your setup needs

Record your values in the project map or your personal `CLAUDE.md`.

| Item | Check |
|---|---|
| Workstation: MATLAB release and install folder, `bin` on PATH | `where matlab` (Windows) or `which matlab`; `VersionInfo.xml` in the install folder |
| Toolboxes the project needs: installed folders and licensed set | the install's `toolbox` folder; `ver` inside a run |
| Simulation server: SSH alias (`sim-server`), key file, shell (cmd or PowerShell), cores, RAM, releases under `C:\Program Files\MATLAB\` | `Get-ChildItem 'C:\Program Files\MATLAB\*\bin\matlab.exe'` over SSH |
| Whether the server also runs CST and ADS; check it is not busy before a heavy run | `Get-Process MATLAB*,CST*` |
| The server account whose RDP session must stay logged on for interactive tasks | `query user` on the server (also `cst-studio`) |
| Python 3 for audits (stdlib only): `python3`, or `py -3` on Windows | `python3 --version` |
| Keysight 89600 VSA, if instrument code uses it: its .NET DLL under `...\89600 Software <year>\89600 VSA Software\Interfaces\` | `dir "C:\Program Files\Keysight"` |

## 9. References and scripts

- `references/headless-runs.md` - read before any launch: workstation `-batch` recipe,
  server launch through a scheduled task over SSH, pre-flight lint gate, monitoring, exit
  codes, log reading, inspection desktop.
- `references/project-layout.md` - read when you start a project or a study: folder
  layout, `bootstrap.m`, config function, entry-script template, opener, plan / freeze /
  results documents.
- `references/testing.md` - read when you write `validate_<x>.m`, unit tests or invariants.
- `references/long-runs.md` - read for runs over about an hour: checkpoints, progress
  files, resume, timing, parallel pools.
- `references/data-exchange.md` - read when data crosses to Python or figures are needed:
  MAT versions, JSON shapes, CSV conventions, uint64, figure export.
- `references/code-style.md` - read before writing or changing `.m` code or an App
  Designer app: the house style, instrument-control patterns, habits to fix.
- The scripts live in this skill's folder: call them by their full path from the
  project folder.
- `scripts/freeze_hashes.py` - write or check a sha256 freeze file over a plan and code
  files. `python3 scripts/freeze_hashes.py write <freeze.json> <file>...` and
  `python3 scripts/freeze_hashes.py check <freeze.json> <result_dir>`. Stdlib only.
- `scripts/matjson.py` - helpers to read MATLAB `jsonencode` output in Python
  (`arr`, `matrix`, `load_json`); import it or run it on a file to print a shape summary.
