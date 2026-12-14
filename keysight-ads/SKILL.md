---
name: keysight-ads
description: >-
  Project-independent skill for headless Keysight ADS circuit simulation - ADS runs on a
  Windows simulation server, driven over SSH from netlists. Covers the hpeesofsim
  environment (HPEESOF_DIR, SIMARCH, bundled Python), running a netlist and judging the
  log (Simulation finished is not success), netlist syntax for transients (V_Tran pwl,
  TLIN4, SDD, OutputPlan, Tran, IntegMethod) and S-parameter runs of PCB lines (MSUB,
  MLIN, MCLIN, CPWG, PC_Line, S_Param, Z0 from a coupon), vendor PSpice / LTspice models
  via spicetoads, the smoke-test ladder, spectra.raw (MDS) and keysight.ads.dataset into
  numpy, SSH-drop resume, and cross-checks against ngspice or a 2D solver. Use it for any
  ADS task - "run it in ADS", "cross-check in a second simulator", "check the stackup in
  ADS", "translate the vendor model", "is the ADS run finished", an hpeesofsim log, a .net
  netlist, "is not a valid parameter ... Ignoring it", "Expected a real number",
  spectra.raw, a missing python314.dll, or ADS licence trouble.
---

# Keysight ADS: headless circuit simulation from netlists

This skill drives the ADS circuit simulator (`hpeesofsim`) without the GUI: write an ADS
netlist, run it on the simulation server, check that it really ran, pull the waveforms or
S-parameters into Python, and compare with a second simulator. Two paths are tested:
transient analysis, and S-parameter analysis of PCB line models (MLIN, MCLIN, CPWG,
PC_Line; a 59-deck study on ADS 2027, `references/lines-sparams.md`). For an AC or
other analysis, take the analysis line from a netlist ADS generates itself (scripted
schematic, `references/gui-evidence.md`) or from the Keysight documentation, and prove
it on a smoke rung before use.

Not covered: schematic capture, Momentum / EM, layout, the Data Display GUI. A GUI run
only happens under an explicit, per-task user permission (`references/gui-evidence.md`).

Companions: `engineering-project` (house rules, project map), `cst-studio` (the same
server: SSH, remote PowerShell, sharing it with CST runs), `pcb-si` (S-parameter work),
`matlab-engineering`. If the project has its own skill or project map, load it as well;
its facts (folders, remote folder, permissions) win over the defaults here.

## First steps in a project

1. Read the project map or skill. Find: the simulation folder, the reference simulator and
   scripts (often ngspice), the remote work folder on the server, and whether this
   project's files may be copied to the server. House rule: heavy jobs go to the
   simulation server (`engineering-project`), but whether a project's files may go there
   is a project fact: if the map is silent, ask once before the first remote job and
   record the answer.
2. Look before acting (read-only, through `scripts/ads_remote.sh`):
   `Get-Process hpeesofsim,ads,CST* -ErrorAction SilentlyContinue | Select Name,Id,SessionId,StartTime`
   and `query user`. Another session's ADS job or a CST solve means: queue behind it.
3. Pick one clearly named remote folder, `<work>\<topic>_<date>` on the server, and name
   it in the project's notes. Everything of this task lives there and nowhere else on the
   server.
4. Run the smoke ladder below before the real circuit, even if ADS "worked last week":
   the environment, the licence and the netlist dialect fail in silent ways.

## Rules

- **Headless only.** Never start `ads.exe`, `linecalc.exe` or any other ADS GUI tool over
  SSH. A single `linecalc` probe started four hidden GUI helper processes in session 0. If
  it happens, stop only the PIDs your command started and say so. Reason: someone may work
  on that machine's desktop and needs the screen and the licences (house rule: background
  only, `engineering-project`).
- **Share the server.** Check it is idle before each batch; if someone else's ADS or CST
  job runs, queue behind it. Earlier batches ran at most two `hpeesofsim` at once (one lane
  when anyone else was busy); keep to that unless the project map says otherwise. Stopping
  or killing anything other than a process your own command started needs the user's
  explicit OK; a message from another session is not that OK (as in `cst-studio`).
- **Licence etiquette.** If your run would take the last free ADS seat, stop and report
  instead. Seat counting differs by licence path (see What your setup needs).
- **"Simulation finished" is not success.** hpeesofsim prints it after a fatal flattening
  error too, and it only warns about parameters it does not know. Judge every run with
  the log check and the end-time check (Verification).
- **No stale result can pass for a new one.** Before every run delete the local
  `NAME.out`, `NAME.npz`, `NAME_check.txt` and, in the remote `run_NAME` folder,
  `spectra.raw`, `NAME.out`, `NAME.err`, `NAME.npz`, `NAME_check.txt`
  (`scripts/ads_push_run.sh` does both). Otherwise a run that never started returns the
  previous run's log and `reached_end=True`.
- **Vendor models stay private.** Original vendor model files, the translated `.net` and
  the fixed copy stay on the workstation and the server: never on a public page, hub or
  artifact, and no model-card contents in any picture. The same holds for a confidential
  project's netlists, logs and results (`engineering-project`, house rules). In a git
  repo, private or not, git-ignore a study's raw ADS folder (decks with the models
  inlined, raw data; 136-625 MB per study) and commit the scripts, score summaries and plots.
- **Plots are not screenshots.** A headless run has no GUI picture. Call a matplotlib
  figure a plot. Use "screenshot" only for a real capture of an ADS window, and keep that
  distinction exact everywhere.
- **Write the agreement rule before the table** when you cross-check, and find a cause for
  every disagreement before reporting it (`references/crosscheck.md`).

## Recipes

### A. Set up once per machine

1. On the workstation (Git Bash, or bash on Linux) export the remote work folder; the
   scripts read it: `export ADS_REMOTE_DIR='<work>\<topic>_<date>'` (a Windows path on the
   server). `ADS_HOST` defaults to the SSH alias `sim-server` (the alias in
   `~/.ssh/config` carries user, key and address). Set `ADS_HOST` only for another
   machine. Never write an address into the skill; if `ssh sim-server hostname` fails,
   check your SSH config or ask.
2. Test the path: `bash scripts/ads_remote.sh '$PSVersionTable.PSVersion; Test-Path "$b\bin\hpeesofsim.exe"'`.
   `scripts/ads_remote.sh` inlines `scripts/ads_env.ps1` (sets `HPEESOF_DIR`, `SIMARCH=win32_64`,
   `PATH` with `bin`, `lib\win32_64`, `tools\python`, and `PYTHONHOME`) and runs the snippet
   in the remote folder as `-EncodedCommand`, so nothing needs quoting twice.
3. If ADS is not under `C:\Program Files\Keysight\ADS2027`, set `ADS_ROOT` (look with
   `Get-ChildItem 'C:\Program Files\Keysight'`).

### B. The smoke ladder (confidence before the real circuit)

Run each rung with Recipe C; climb only when the rung passes. Each one proves one thing.

| Rung | Netlist | Proves | Pass when |
|---|---|---|---|
| 1 | `assets/rc_smoke.net` | licence, environment, syntax, raw reader | `n2` follows 1 - exp(-t/1 ns) after the step; not all zero |
| 2 | `assets/tl_smoke.net` | `TLIN4` delay form, OutputPlan | 50 % crossing of `n5` lags `n4` by 100 ps; only `n4`, `n5` saved |
| 3 | `assets/lc_integ_probe.net` with `IntegMethod` = 0, 1, 2 | which number is which method on this version | 0 keeps the tank amplitude (trapezoidal); Gear damps it |
| S1 | `assets/mlin_smoke.net` | `S_Param` and `SweepPlan`, `MSUB` / `MLIN`, ports, the complex raw reader | coupon Z0 at 100 MHz within 0.5 % of Hammerstad-Jensen (50.81 Ω for W/H 2, Er 4, T 0) |
| S2 | `assets/pcline_smoke.net` | multilayer `Substrate` + `PC_Line`, 4-port pin order, mixed-mode transform | through path is pin 1 to pin 4 (\|S21\| > 0.99 in both modes); at 1 GHz Zdiff about 99 Ω, Zcomm about 28.8 Ω |
| 4 | each translated vendor model alone (DC point, one cell) | translation and hand fixes | reaches end, DC values match the reference simulator |
| 5 | a long netlist (big pwl over continuation lines) | parser limits, run time | parses, reaches end, time per run known |
| 6 | the real circuit | - | Verification below |

For S-parameter work climb 1, S1, S2, then the real decks; rungs 2-3 are transient-only.
Record each rung's verdict and stopwatch time in the project notes. Start-up costs about
10 s even for a six-line RC; a real transient takes tens of seconds to minutes.

### C. Run one netlist

`bash scripts/ads_push_run.sh NAME.net TSTOP_S [TIMEOUT_S] [GRID_S]`

Example, rung 1, from a copy of `assets/rc_smoke.net` in the project's simulation folder:
`bash <skill>/scripts/ads_push_run.sh rc_smoke.net 10e-9 600` (TSTOP in seconds, equal to
the netlist's `StopTime`).

It deletes stale local and remote results (see Rules), pushes `NAME.net` and `scripts/mds_raw.py`, runs
`Run-ADS` in `<remote>\run_NAME\`, reduces `spectra.raw` on the server with the ADS
Python (`python.exe -I mds_raw.py reduce ...`: the raw file is large, the `.npz` small),
fetches `NAME.out`, `NAME.npz`, `NAME_check.txt` with three fetch retries, then runs
`scripts/ads_log_check.py` and the `reached_end` check. Exit 0 only if both pass.

Manual form, in a remote snippet: `Run-ADS NAME.net 3600` returns `NAME exit <code>` or
`NAME TIMEOUT`; the simulator writes `NAME.out` (log), `spectra.raw` and a
`<TopDesignName>_data\` folder into the current directory.

A netlist that `#include`s a translated model needs that file in the remote folder first
(`scp`), referenced by absolute path with forward slashes (`<work>` written as `C:/...`):
`#include "<work>/<topic>_<date>/<model>_ads_fix.net"`.

### D. Write the netlist

Generate netlists from Python, deterministically, with `\n` line ends, so a re-run
produces byte-identical files (the resume step relies on it). The essentials:

```
; comment
Options ResourceUsage=yes UseNutmegFormat=no TopDesignName="name" Temp=27 Tnom=27
V_Source:V1 in 0 V_Tran=pwl(time, 0,0, 1n,0, 1.01n,1, 10n,1)
R:R1 in out R=1000 Ohm
C:C1 out 0 C=1 pF
OutputPlan:Plan1 Type="Output" UseNodeNestLevel=no UseEquationNestLevel=no UseSavedEquationNestLevel=no UseDeviceCurrentNestLevel=no UseCurrentNestLevel=no NodeName[1]="out"
Tran:Tran1 StartTime=0 StopTime=10 nsec MaxTimeStep=5 psec OutputPlan="Plan1"
```

Set `Temp=27 Tnom=27` explicitly when comparing with SPICE: the ADS defaults are 25 C,
SPICE uses 27 C. Element forms (TLIN4, SDD for B and E sources, diode models, subcircuits,
currents, continuation lines, initial conditions) and a SPICE-to-ADS table are in
`references/netlist-syntax.md`.

### E. Translate a vendor SPICE model

Copy the vendor file up first (`scp <model>.lib "$ADS_HOST:<work>/<topic>_<date>/"`), then,
in a remote snippet: `Invoke-SpiceToAds <model>.lib <model>_ads.net pspice <model>_translation.log`
(runs `python.exe -m keysight.ads.spice_translator.cli.spicetoads IN OUT --dialect pspice|ltspice [--log FILE]`
with `PYTHONPATH=<ADS>\spice_translator`; exit 0 ok, 2 usage, 3 failed). Then read the output,
apply the known fixes into a `<model>_ads_fix.net` whose first line lists every fix, and prove
the model on rung 4. Fix list and proof steps: `references/vendor-models.md`.

### F. Data into Python

- From the reduced run: `d = numpy.load("NAME.npz"); t = d["time"]; v = d["out"]`, all
  vectors on one uniform grid. Node names are as in the netlist; source currents as `V1.i`
  (negative while the source delivers current); probe currents as `<name>.i`.
- From any `spectra.raw`: on a Windows workstation `py -3 scripts/mds_raw.py dump spectra.raw`
  (plain `python` can be the Microsoft Store stub there), on the server
  `& $AdsPy -I mds_raw.py dump spectra.raw`, on Linux `python3`; or
  `import mds_raw; mds_raw.read(path)`.
- From an ADS dataset (`.ds`, written by GUI runs): `keysight.ads.dataset` in the ADS
  Python. Details of both formats: `references/data-out.md`.
- S-parameter runs write complex records, which `mds_raw.py` does not read. Use
  `scripts/sp_raw.py`: `freq, s = sp_raw.read(run_dir, grid)` (log, completeness and grid
  checks), `sp_raw.check(s)` (reciprocity, passivity), `sp_raw.modes` for differential and
  common blocks, `sp_raw.extract` for Z0 and gamma of a coupon. If numpy sits in your user
  site-packages, run it with plain `python3`, not `python3 -I` (`-I` leaves user
  site-packages out). Method: `references/lines-sparams.md`.

### G. Cross-check against a second simulator

Use the same netlist text in both tools: capture the reference script's exact netlist,
translate it line by line (fail on any unknown line), run both, evaluate both with the
same metric code, and compare against a rule written in advance. Method, cause-finding
recipes and the report table: `references/crosscheck.md`.

### H. Batches and SSH drops

- Keep a per-job result file (one JSON keyed by job). A batch then restarts where it stopped.
- Name each deck and job by a digest of everything that shapes it (netlist, stimulus or
  firmware commands, timing), not by a label alone. A rerun whose deck names lacked the
  stimulus digest picked up the previous arm's waveforms (caught before any result was
  written).
- After an SSH drop: regenerate the netlist locally, fetch the remote `run_NAME/NAME.net`,
  compare MD5. Identical, `reached_end=True` remotely and a non-empty `.npz` means fetch
  the results; anything else means run again. A dropped `scp` leaves a truncated file:
  fetch again, do not re-run.
- Wrap the remote call in a local `timeout` about 300 s longer than the remote one, so the
  remote side reports its own timeout first.

## Verification (before you report a run as done)

- `scripts/ads_log_check.py NAME.out` says OK: no `Error detected by hpeesofsim`, no
  `is not a valid parameter ... Ignoring it`, no `could not be sent to output`, and a
  `t=... 100%` line.
- `NAME_check.txt` says `reached_end=True` (last time point >= 0.999 x StopTime and the
  raw block closed with `#`).
- The saved vectors are the ones you asked for, and the stimulus is not flat zero
  (`mds_raw.py dump` shows max |x| per vector).
- Smoke rungs 1-3 passed on this ADS version; the integration method you report is the one
  the probe identified.
- Anything you show is labelled plot or screenshot correctly; vendor-model content is not in it.

## Traps

| Symptom | Cause | Fix |
|---|---|---|
| Run "finished", every node 0 V | `V_Source ... Tran=pwl(...)`: unknown parameter, only a warning, source stays at 0 | Use `V_Tran=pwl(time, ...)`; fail on "is not a valid parameter" |
| Warning "TimeStep is not a valid parameter for an instance of Tran" | ADS has no `TimeStep` on `Tran` | Use `MaxTimeStep` |
| Error "Expected a real number for parameter IntegMethod", log still ends "Simulation finished" | `IntegMethod="Gear's"` (a string) | Integer: 0 trapezoidal (default), 1 Gear with `MaxGearOrder=2`; 2 behaved like 1 on ADS 2027. Re-probe on a new version |
| hpeesofsim does not start over SSH, DLL missing | It loads the bundled Python's DLL (`python314.dll` on ADS 2027) | `tools\python` on `PATH`, `PYTHONHOME` set (`scripts/ads_env.ps1`) |
| A requested node is missing from the results | `Node 'x' could not be sent to output` is only a warning | Fix the name (subcircuit nodes are `X1.node`); fail on it |
| `OutputPlan` ignored, every node saved | The plan only applies when `Tran` names it | Add `OutputPlan="Plan1"` to the analysis |
| `Maximum timestep reduced to half of shortest transmission line delay` | A very short `TLIN4` caps the step | Expected; merge tiny segments if run time matters |
| "topology corrected" for many nodes | ADS silently adds DC paths to floating nodes; SPICE would fail or differ | Find the floating nodes before comparing tools |
| Translated model: errors at `pi`, `Vdc==`, case mismatch, leading blanks | spicetoads output quirks | Fix list in `references/vendor-models.md` |
| Same large netlist, two runs differ (81 mV peak, up to 0.7 V on fast edges, scores equal) | Large transient runs are not bit-repeatable (small ones were) | Compare scores and peaks with a stated tolerance, never the largest pointwise difference |
| A scripted schematic's peak is 20 mV off the hand netlist with the same model | The GUI `Options` default `EnableSpareRemoval=yes` drops floating diodes of a vendor macromodel | Set it to `no` in scripted schematics (`references/gui-evidence.md`) |
| Hidden GUI processes appear after a probe | A GUI tool (`linecalc`) started over SSH | Kill only your own PIDs; never launch GUI tools headless |
| `scp: Connection closed`, `Connection reset by peer`, connect time-out | Network drops on the SSH path | Fetch retries; resume by MD5 (Recipe H) |
| From a Linux host the remote run fails with "The command line is too long" | the inlined environment plus script exceeds the Windows command-line limit | copy a `.ps1` to the server and run it with `powershell -File`; keep the env in the file |
| ngspice reference latches a vendor op-amp model near a rail on a Linux host | distro ngspice (42) differs from the KiCad-bundled build the numbers came from | build the same ngspice version as the reference machine; never mix builds inside one scored number; re-baseline first |
| ngspice jobs take minutes and several GB each; parallel workers run the host out of memory | lossless `T` lines flood the solver with breakpoints: the step falls to about 0.15 ps and every point is kept | replace each board line with a lumped LC ladder of the same Z0 and delay (4 sections cut points 44x and matched peaks within 2 mA on a ns-scale pulse deck; check yours against the T-line run on one short job); `.save` only the scored nodes; size workers by one job's measured RSS |
| A figure or grid re-runs everything after a small deck change, or reads stale runs | the sweep cache keys each run on a hash of the deck-builder file, so any edit to it gives every run a new key | re-run the grids a figure reads after a deck edit; add new grids in a separate file so finished runs keep their keys |
| A converged ngspice run shows absurd values (about 1e4 V, kA) near hard edges | `.options interp` interpolates onto the output grid where the raw steps collapse | never score with `interp`; keep the raw steps and weight samples by their time step (`references/crosscheck.md`) |
| After lowering a supply, the amplifier output is stuck high at t = 0 and the calibration run is far off | the macro's DC point landed in a latched state, or the supply is outside the range the model holds for | solve the DC point at the known-good supplies, ramp the changed ones in the warm-up; outside the model's range screen against the datasheet (`references/vendor-models.md`, Model limits) |
| Noise lines about post-quantum key exchange, CLIXML | OpenSSH warning; PowerShell progress stream | Filtered by `scripts/ads_remote.sh` |

## What your setup needs

Record your own values (SSH alias, remote folder, licence path) in the project map or your
personal `CLAUDE.md`, never in this skill. Details and check commands:
`references/environment.md`.

- **Simulation server** (Windows): ADS 2027, by default at
  `C:\Program Files\Keysight\ADS2027` (`ADS_ROOT` otherwise); hpeesofsim banner
  `650.shp`, internal version 6.50. OpenSSH with key login, reached as `sim-server`;
  PowerShell as `-EncodedCommand`; runs work in session 0. Host and key come from your
  SSH config, not from this skill.
- **Workstation:** no ADS needed. Git Bash (Windows) or bash (Linux) with `ssh`, `scp`,
  `iconv`, `base64` and `timeout`; Python 3 with numpy. The reference simulator (ngspice)
  runs here; drivers can run under KiCad's Python
  (`C:\Program Files\KiCad\10.0\bin\python.exe`, which also hosted an ngspice wrapper) or
  `py -3`.
- **Licence:** ADS seats come from a FlexLM daemon (`<port>@<licence-server>`, which may
  run on the server itself) or through the Keysight licence service, which `lmstat` does
  not see. Check which applies before counting seats.
- Six parallel ADS runs on one server worked without licence errors (about 250 runs in
  73 min); delete each remote run folder after fetching (about 170 MB each).

## Scripts and assets

| File | What it does | Tested |
|---|---|---|
| `scripts/ads_env.ps1` | Dot-source on the server: ADS environment, `Run-ADS`, `Invoke-SpiceToAds` | dot-sourced on a server; `Run-ADS` ran a 59-deck study |
| `scripts/ads_remote.sh 'snippet'` / `-f file.ps1` | Snippet on the server with the ADS env, in `ADS_REMOTE_DIR` | dry run with a stand-in ssh; not run against the server |
| `scripts/ads_push_run.sh NAME.net TSTOP [TMO] [GRID]` | Push, run, reduce, fetch, check one netlist | `bash -n` and its argument checks only; not run end to end |
| `scripts/mds_raw.py dump/reduce` | spectra.raw (MDS) reader, uniform-grid `.npz`, end-time guard | run on stored ADS 2027 raw files |
| `scripts/ads_log_check.py NAME.out` | Verdict on a hpeesofsim log | run on stored ADS 2027 logs (clean, warning, error) |
| `scripts/sp_raw.py RUN_DIR` | Complex S-parameter spectra.raw reader with log, completeness and grid checks; reciprocity and passivity; mixed mode; Z0 and gamma of a coupon | parsing logic ran on the S-parameter decks of that study; this copy: synthetic round trip (Z0, gamma, modes, truncated file caught) |
| `assets/mlin_smoke.net`, `assets/pcline_smoke.net` | Rungs S1-S2 of the ladder | ran on ADS 2027; these copies not run from here |
| `assets/rc_smoke.net`, `assets/tl_smoke.net`, `assets/lc_integ_probe.net` | Rungs 1-3 of the ladder | syntax from netlists that ran on ADS 2027; these copies not run from here |

`PY` sets the local Python of `scripts/ads_push_run.sh` (default `py -3` in Git Bash,
`python3` elsewhere).

## References

| File | Read it when |
|---|---|
| `references/netlist-syntax.md` | You write or generate an ADS netlist, or translate SPICE lines by hand |
| `references/vendor-models.md` | You bring in a vendor PSpice / LTspice model |
| `references/data-out.md` | You read spectra.raw or a dataset, or need other vectors than the defaults |
| `references/crosscheck.md` | You compare ADS with ngspice (or any second tool) and write the result up |
| `references/lines-sparams.md` | You simulate PCB lines, a stackup check or a routed channel: substrates, line elements, ports and `S_Param`, pin order, Z0 and gamma from a coupon, mixed mode, via-model sensitivity, the complex raw file |
| `references/gui-evidence.md` | The user asks for real ADS GUI screenshots, or a workspace / schematic built by script |
| `references/environment.md` | You set up, check the server, the licence, or work from a Linux host |
