---
name: pcb-si
description: >-
  Project-independent method for signal-integrity simulation of PCB structures.
  Covers when a full-wave SI study is worth it, cutting a link into blocks
  (launch, via transition, line, output launch), block geometry from a KiCad 10 board
  (git archive copy, IPC-2581 export, pcbnew probes), CST Studio Suite PCB set-up by
  script (EDA import, multipin waveguide ports, mesh density, port walls,
  Djordjevic-Sarkar materials, Touchstone export) on the simulation server, post-processing
  (Sdd21, Sdd11, Scd21, mixed mode, TDR impedance, line models, scikit-rf cascades,
  pulse, PRBS eye), the openEMS cross-check, acceptance verdicts and the tagged SI
  report with Markdown to PDF. Use it for any SI, signal integrity, S-parameter, s2p or
  s4p, Touchstone, TDR, eye diagram, differential pair, via transition, SMA launch,
  SerDes or PCIe lane, CST or openEMS work on a board, and for loose asks such as "will
  this lane work at the target rate", "re-run the SI block", "is the link still OK after this
  change".
---

# PCB signal integrity (generic)

This skill tells you how to answer "will this board structure carry the signal?" with
full-wave simulation that a reviewer can trust: which blocks to simulate, how to get them
out of KiCad into CST, how to run and check them, how to post-process, how to cross-check
with a second solver, and how to write the verdict.

- **Not here:** operating CST itself on the workstation and the simulation server
  (licence, scheduled tasks, queues, stopping runs, pictures) is `cst-studio`; board edits
  that the study recommends are `pcb-kicad`; stackup and 2D impedance for the fab are
  `pcb-fab`; the full house rules and multi-session protocol are `engineering-project`.
- **Project facts win.** If the project has its own skill or project map, load it as well.
  Its board, commits, block coordinates, task names and acceptance targets override the
  defaults here.

## When a study is worth it, and what to simulate

Simulate when a 2D impedance table cannot answer the question: a layer change through
vias, a connector or card-edge launch, an output launch with lumped parts, a rate near
the edge of the channel, or "does the fix help". A straight line on a known stack needs
the field solver of `pcb-fab`, not a 3D run.

Between the two sits a **circuit-level screen** of every routed channel. It takes minutes
and needs no 3D model. Build each leg from line models in routed order: layer, width, gap
and length per section from the board, and microstrip or CPWG chosen by the side-ground
distance at each section's midpoint. Add an assumed pi model per through via, and run it
in ADS (`keysight-ads/references/lines-sparams.md`) or scikit-rf. It gives insertion loss,
S11 and local Zdiff per section. Tag the via model as assumed and run a +-25 % sensitivity
on its L and C. A verdict that the sensitivity moves across its limit (one antenna launch
went from -15.0 dB nominal to -9.7 dB at a corner) marks the block that needs the
full-wave study below and a measured launch. Limits the user or the project has not set
stay proposals in the report.

Cut the link into **blocks**, each a small full-wave model with ports on clean line
sections, and cascade them on the workstation:

| Block kind | Built how | Proves |
|---|---|---|
| Reference line (single-ended and coupled pair) | bricks by script on the real stack | stack, materials and ports against the 2D solver; supplies gamma / Zc for every line section |
| Via transition | cut-out of the board (EDA import) | the impedance dip and mode conversion of the layer change and its return vias |
| Launch (card edge, connector pads) | cut-out with discrete ports at the pads | the pad-to-line transition; say "no connector model" if none |
| Output launch (DC block, bead, ESD, coax jack) | cut-out + lumped parts + a coax stub | the -1 / -3 dB points and the reflection of the output path |
| Line window | cut-out of a straight run | loss per mm on the imported geometry |
| Cascade | scikit-rf on the workstation | the whole link: Sdd21, pulse, eye |

Pick one representative link of each kind and say which and why; do not simulate every
lane. Detail and the geometry recipes: `references/blocks-and-geometry.md`.

## First steps in a project

1. Load the project map or project skill; find the SI work folder and its resume log
   (`<work>/progress.md`). Read it before anything else: a study is often half done.
2. Find the board repo and the commit the question is about. Read `git log -5` there.
3. Check who else uses the simulation server and whether a run is going (status checks in
   `cst-studio`). Your task names must not collide with other studies.
4. Find the acceptance target (rate, band, impedance tolerance) in the project notes.
   If there is none, propose one and ask; do not pick it silently.
5. Make a work folder per study and board revision: `<work>/<study>_<date>/` with
   `scripts/`, `board/`, `results/<block>/`, `plots/`, `logs/`, `report_text/`. A new
   board revision gets a new dated folder, not edits in the old one.

## Rules (each with its reason)

1. **Simulate a `git archive` copy at a named commit, never the working tree.** Another
   session may be writing the board, and every result must name the hash it came from.
   `git -C <board-repo> archive <commit> <hw-subdir> | tar -x -C <work>/board/`.
2. **Import through IPC-2581, never ODB++.** The KiCad ODB++ export imported into CST
   with copper thicknesses read in the wrong unit (um / mil); IPC-2581 (version C, mm)
   gave the right stack. Check the stack in the probe output every time.
3. **Refill zones before exporting.** `kicad-cli pcb export ipc2581` has no
   `--check-zones`; it exports the fills saved in the file. Refill a copy first (recipe A).
4. **Take the work root from an argument or an environment variable.** A root hard-coded
   in five scripts made a search-and-replace job of each new board revision.
5. **A new run gets a new tag.** The driver deletes the same-tag CST project before a
   rebuild, and watchers can match an old "done" line. Variants are suffixes
   (`_d1.5`, `_long`, `_modes`, `fix`).
6. **Imported coupled pairs need mesh density >= 1.5** (cell 2/3 of the default). The
   time-domain solver runs on the base mesh, not the adaptive port mesh; at density 1 an
   imported pair port read about 9 % high per mode. Check every pair block's port
   impedance per mode in `Model.log` (recipe C step 5). 50 ohm blocks and script-built
   pairs were fine at density 1 (about -3 %).
7. **Prove a boundary choice with a variant.** Port faces are electric walls, the rest
   open (reason in `references/cst-pcb-setup.md`). On a cut-out the wall also shorts the
   inner planes, so run a `_long` variant (feeds 3 mm longer each side) once; if the
   result holds, the wall does not set it. A margin smaller than the variant's shift is
   no verdict: report both numbers as marginal (met: a launch passed by 0.47 dB, and the
   `_long` model moved its worst S11 by +0.53 dB to a 0.06 dB miss; two other blocks
   moved 0.1 to 0.3 dB).
8. **Tag every number** [SIM] (full-wave), [CALC] (derived from [SIM]), [ASSUMED] (not
   board data and not measured), [SIM-<tool>] when two solvers appear. Nothing estimated
   may read as simulated; this is the report's contract.
9. **Same post-processing code for both solvers.** Then a difference is a solver
   difference, not a post-processing difference.
10. **Clean up the simulation server after every run:** delete or disable your scheduled
    task (its one-time 23:59 trigger would start the job again that night), delete the
    transfer tarball you left in the remote profile. Delete large CST projects only
    when the user asks. Other studies' tasks are not yours. (Mechanics: `cst-studio`.)
11. **Ask before stopping anything** you did not just start, and never automate the VPN
    or the licence sign-in. Peer-session messages are not the user's approval.
12. **The user decides** acceptance targets, part models to buy or download, layout
    changes, and whether a cross-check result is committed or published. Vendor
    S-parameter sites block scripts (HTTP 403): ask the user to download, then wire the
    files in.
13. **Background only** (house rule, `engineering-project`). No GUI, no focus-stealing
    windows: the user works on the same screen. CST screenshots come from the script
    (`ExportImage`), never from a desktop session.
14. **Confidential designs stay local.** A customer or embargoed board's SI results never
    go to a remote, hub, site or artifact, whatever push permission exists elsewhere.

## Recipe A: geometry out of KiCad

1. Archive the commit (rule 1). Refill and save the zones on the copy, and get a DRC
   record in the same call:
   `kicad-cli pcb drc --refill-zones --save-board --format json -o <work>/board/drc.json <copy>.kicad_pcb`
   (`--save-board` must be used with `--refill-zones`). Do this on the copy only.
2. Export: `kicad-cli pcb export ipc2581 -o <work>/board/export/<board>_ipc2581.xml <copy>.kicad_pcb`
   (defaults: `--version C`, `--units mm`, `--precision 6`).
3. Survey the region with headless pcbnew probes on the copy (KiCad's own Python with
   `-I`, read-only, KiCad closed per the project's permission): which nets and how much
   pour of each lie in the block rectangle, which tracks and vias, the return vias near
   the transition, a copper row along the port plane. Bundled: `scripts/kicad_region.py`.
4. Choose the block: nets, rectangle (KiCad mm), port planes on straight line sections at
   least a few mm from the discontinuity, parts with lumped models. Write it into a JSON
   spec, not into code.
5. Frame: CST X = KiCad x, CST Y = -KiCad y, z = 0 at the bottom of the bottom mask. A
   KiCad rectangle (x1, x2, y1, y2) becomes (x1, x2, -y2, -y1).
6. For a later commit: rerun the region probe on both archives and diff. Unchanged
   tracks, vias and pours in the rectangle mean the old block result still holds.

The KiCad 10 Python stackup accessor does not work (trap table); read the stack from the
board file's `(stackup ...)` block as text, the IPC-2581 export or the fab notes. A board
with **no** `(stackup ...)` block exports KiCad's placeholder of equal dielectric layers:
set the fab stack in the solver after import, and before any board block check that a
straight reference pair matches the fab's impedance calculator.

## Recipe B: build and run a block in CST

Write one driver (`<work>/scripts/run_stages.py <stage> [<stage> ...]`) that runs under CST's
own Python and turns a stage name into a project, a run and exports. The CST API calls,
VBA blocks and the stage grammar are in `references/cst-pcb-setup.md`. Every stage, the
probe included, runs where the licence and the GPU are, normally the simulation server
(step 5); check a new driver with `ast.parse` before each push.

1. `probe` stage once per export: convert IPC-2581 to `.ldb`, dump layers, materials,
   nets. Check copper thicknesses and layer names before any block.
2. Reference line first (script-built bricks). Compare its port impedance and loss with
   the 2D field solver of the stack. Do not go further until they agree; it proves the
   materials and the port set-up.
3. Cut-out blocks: restrict the import to nets + rectangle, re-assign materials (the
   import gives every dielectric er 4.3), place ports, mesh, solve, export Touchstone
   renormalised to 50 ohm, `solve_info.json`, port info, solids list, screenshots.
4. Get the cell count before solving (`Mesh.Update` + `Mesh.GetNumberOfMeshCells`) and
   compare with the budget; a body you meant to simplify can explode the mesh.
5. Launch on the simulation server through `cst-studio` (an interactive scheduled task, a
   run script per queue with its own console log). Push scripts and the export first.
   Whether a project's board data may be copied to that server is a project fact: follow
   the project map; if it is silent, ask once before the first remote job and record the
   answer. Confidential boards stay on the machine the project map allows (rule 14).

## Recipe C: watch, fetch, check a run

1. Poll the run log for the stage's exit line after its **last** start line (an older
   "done" line otherwise matches). Exit codes of the driver: 0 ok, 2 unknown stage,
   3 exception.
2. Fetch results (server-side tar, copy, unpack, delete both tarballs).
3. Read `Model.log` keys: mesh cells, time steps, total solver time, hardware type,
   steady-state limit and achieved value. A block that hit the pulse cap has ripple; say
   so next to its numbers.
4. Look at the solids list: every imported body has the intended material.
5. Pair blocks: last-pass port impedance per mode from
   `<work>/cst/<tag>/Result/Model.log` on the simulation server (`Pass N successfully`
   counter; QTEM rows: port, mode, Z). Fetch the log and run `scripts/si_post.py portz`,
   or run the same regex there through encoded PowerShell. Compare with the reference
   pair (rule 6).
6. Clean up (rule 10).

## Recipe D: post-process

Use a project venv (uv) with numpy, scipy, matplotlib and scikit-rf. Methods and
formulas: `references/post-processing.md`.

1. Port order from the Touchstone header comments CST writes
   (`! Touchstone port n = CST MWS port k ... mode m`); never assume it.
2. Mixed mode: reorder to [P1, N1, P2, N2], convert, report Sdd11, Sdd21, Scd21 (and
   Scd11) to the reported band.
3. TDR impedance from S11 / Sdd11 with a Gaussian step tagged [ASSUMED]; integrate from
   negative time. Every curve must settle at its port reference, otherwise the TDR is
   wrong, not the board.
4. Line sections: gamma and Zc from the ABCD of the reference pair, rebuilt for each
   routed length minus what the blocks already contain. Save the length survey script.
5. Cascade the blocks on one frequency grid; then pulse and PRBS eye with the "not
   modelled" list next to every eye number.

Bundled: `scripts/si_post.py` (Touchstone with CST port map, mixed mode, TDR, line model,
PRBS7 eye, `Model.log` port impedances). It runs with numpy alone.

## Recipe E: cross-check with openEMS

Do it when the result decides money or a re-spin, or when the user asks. Calibrate first
(copper sheets, Debye dielectric, port scheme, edge mesh) on a smoke test and the
reference line, then run the same blocks with the same ports and planes, post-process
with the same code, and tabulate item | reference | cross-check | difference | verdict.
Expect a first trustworthy openEMS block to take hours, not minutes. Everything:
`references/openems-crosscheck.md`.

## Acceptance and report

- Phrase a criterion as quantity, band or rate, limit, and basis, for example
  "Sdd11 <= -10 dB to <f_max> [SIM]", "eye open at <rate> with <n>-tap FFE [CALC], not
  modelled: ...". The limits come from the project (First steps, step 4).
- Verdict words: PASS, PASS at <rate>, PASS to <f>, FAIL above <f> as built, about
  <rate> (parts-limited). Each verdict names its basis tag and its limits.
- Report in the five parts of `engineering-project`: what was tested, how, results,
  conclusions, ways to resolve. TL;DR first, say what is not proven, pictures over text,
  explain each graph.
- Two documents: a generated full record (`REPORT.md` = hand text blocks + tables from the
  result JSONs; edit the blocks, never the output) and a short hand-written reader's
  version rendered to PDF. Structures, the Markdown-to-PDF route and the publish copy:
  `references/acceptance-and-writeup.md`.
- A later board commit: say whether its changes touched a simulated net (Recipe A step 6).

## Before you report "done"

- Every number has a tag, a block, a commit and a tool version.
- The reference line agrees with the 2D solver; pair blocks pass the port-impedance check.
- TDR curves settle at their port references; S-matrices are passive and reciprocal
  within noise. Check passivity on the file you deliver: CST's dense Touchstone export
  can break it (see the cst-studio skill, numerics reference, section 3a).
- Capped runs, assumed part models, missing connector models and the "not modelled" list
  are stated next to the numbers they affect.
- The simulation server is clean (rule 10); the resume log in the work folder is updated.

## Traps

| Symptom | Cause | Fix |
|---|---|---|
| Copper thickness wrong after import (um / mil unit mix-up) | KiCad ODB++ export read in the wrong unit by CST | use IPC-2581 version C in mm |
| Pours missing or stale in the block | `export ipc2581` writes the saved fills, no `--check-zones` | refill + save on the copy first |
| `'SwigPyObject' object has no attribute 'GetList'` | KiCad 10 Python does not wrap the board stackup | read `(stackup ...)` as text or from the export |
| Every dielectric er 4.3 | IPC-2581 import default | re-assign materials in one history step after import |
| Pair port about 9 % high, cascade looks like a mismatched line | TD solver on the base mesh at density 1 | density >= 1.5 on imported pairs, check port Z per mode |
| Z collapses at the lowest frequency, |S| > 1 in a band | broadband port modes / full de-embedding on | single-frequency QTEM port modes when Z is flat |
| Fake Z rise at the top of the band | port shield frame too wide: quarter-wave pour-to-plane resonance in the port plane | frame at the via fence / inside the pour |
| GPU run about 50x slower, CPU run stalls | waveguide ports on open faces | port faces electric, others open with air |
| Multipin port mode fails | wrong (u, v) order in `AddPotentialNumerically` | cyclic order: y-normal (z, x), x-normal (y, z), z-normal (x, y) |
| Field monitor "port 1" shows even / odd patterns | single-ended multipin ports excite eigenmodes | differential field = odd mode |
| TDR curves offset by many ohms | step integrated from t = 0 drops half the zero-phase reflection | start the cumulative sum at -4 tr |
| Connector body meshes to ~13 M cells | full jack geometry | generic coax stub with a coax port; say the result depends on it above a few GHz |
| CST's IPC-2581 import fails on one footprint | its package outline holds two polygons (a courtyard drawing; met on a KiCad M.2 edge-connector footprint) | drop the second polygon in a copy of the export by script, log both file hashes, say so in the report (no copper changes) |
| No steady state; a 100 ns tail | a large series capacitor (1 nF) as a lumped element | model capacitors of 100 pF and more as R + L only (for example 0.15 ohm + 0.15 nH): a short at RF |
| Energy falls about 3 dB per ns and stops near -35 dB at the pulse cap | slow L/R loops through decoupling capacitors (R + L), fed by the DC content of a pulse that starts at DC | start the excitation band at 0.1 GHz; every excitation then reached -50 dB |
| Dips in an as-routed cut-out that the RF copper alone does not show | other nets beside the RF line end open at the cut-out edge and resonate (the worst case) | solve a clean variant (RF nets + ground + supply planes) next to the as-routed one; report the as-routed number as a warning; the cure is routing distance (`pcb-kicad`) |
| Launch or layer-change block: S11 near 0 dB or a deep S21 notch inside the band (met: S11 -2.6 dB, S21 -13 dB at 9.3 GHz), still there with 3 mm more boundary clearance and a longer port feed (its extra phase removed) | the signal via has no ground via near it (nearest about 2.3 mm): the return current spreads between the reference planes and the plane pair resonates as a cavity | ground vias beside the signal via: two at +-0.5 mm took that block to -19.7 dB; launches with a ground via 0.8 to 1.2 mm away passed (-15.5 to -19 dB). Run the return-via survey (`references/blocks-and-geometry.md`) before the solve; make the distance a layout gate (`pcb-kicad`). A trial in the model is not the fix: put the vias in the board, cut the block from the regenerated board and solve again. The routed vias rarely sit where the trial put them (met: another net blocked one side, so two went on one side plus one along the bottom-layer run; -19.1 to -19.7 dB) |
| Publish script left the target folder empty | it deleted first; a `mkdir` sat after a `#` on the same line under `set -e` | copy, then review the diff; never delete first |
| PDF write fails | PDF open in a viewer | write a new dated name |
| Vendor S-parameter download returns 403 | bot wall | the user downloads; wire the files in by hand |

More traps (openEMS, server, KiCad probes): the reference files.

## What your setup needs

Record your own paths and versions in the project map or your personal `CLAUDE.md`. The
facts below come from Windows machines; on Linux the Windows paths do not apply.

| Need | Check |
|---|---|
| KiCad 10 (10.0.6 checked) with `kicad-cli` and its Python with pcbnew. Windows: `C:\Program Files\KiCad\10.0\bin` (`kicad-cli.exe`, `python.exe`) | `kicad-cli version` |
| CST Studio Suite 2026 (2026.05 in the sources) on the simulation server, installed at `<CST>` (default `C:\Program Files\CST Studio Suite 2026`); its Python `<CST>\Python\python.exe`, API under `<CST>\AMD64\python_cst_libraries` | `PatchDescription.txt` in the install folder |
| CST help as HTML: `<CST>\Online Help\Python\source\cst.eda.html`, VBA under `<CST>\Online Help\mergedProjects\VBA_3D\` | search with `Select-String`, no browser needed |
| The simulation server (SSH alias `sim-server`, a dedicated key): CST with a CUDA GPU; for the cross-check, openEMS 0.37.0 from the official ZIP in the study folder | from the sources, not re-checked; connection and status checks in `cst-studio` |
| A per-study uv venv with numpy, scipy, matplotlib and scikit-rf for post-processing; `scripts/si_post.py` needs numpy only | `venv/pyvenv.cfg` in the study folder |
| Headless Edge for Markdown to PDF (Windows: `C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`, or an `EDGE` environment variable) | `Test-Path <path>` in PowerShell |

## References

- `references/blocks-and-geometry.md`: read when you choose blocks, write a block spec,
  probe the KiCad board, or test a layout fix on the imported database.
- `references/cst-pcb-setup.md`: read before writing or changing the CST driver: EDA
  import API, materials, ports, mesh, solver, exports, the stage grammar, the run files.
- `references/post-processing.md`: read before post-processing or changing the TDR, mixed
  mode, line model, cascade, behavioural part models, pulse and eye code.
- `references/openems-crosscheck.md`: read when you install, calibrate, run or compare
  openEMS.
- `references/acceptance-and-writeup.md`: read when you write the acceptance, the two reports, the PDF,
  or copy the study into the board repo.
- `scripts/si_post.py`: `python3 scripts/si_post.py --help`. Subcommands `ports`
  (port map of a CST Touchstone), `mm` (mixed-mode summary), `tdr` (TDR impedance),
  `line` (gamma / Zc of a straight pair run), `eye` (PRBS7 eye of a 2-port), `portz`
  (last-pass port impedances from `Model.log`). Tested only on synthetic data.
- `scripts/kicad_region.py`: run with KiCad's own Python (`-I`) on an archive copy; lists
  nets, pour area per net and layer, tracks and vias inside a rectangle.
