---
name: pcb-kicad
description: >-
  Project-independent skill for changing and verifying any KiCad 10 schematic or PCB
  without losing work. Covers the editing channels in their order (Konnect MCP over the
  KiCad IPC API first, headless pcbnew Python as the second channel under conditions, the
  KiCad GUI only on request), numbered Konnect live batches with a guarded runner,
  headless pcbnew scripts, kicad-cli DRC and ERC to JSON against an accepted baseline,
  schematic parity and update PCB from schematic, custom rules (.kicad_dru), net classes,
  pours and zones, routing, rip-up, Freerouting, and the KiCad 10 / Konnect 0.13 traps
  with their cures. Use it for any schematic or board work, even a small one - placing,
  moving, routing, vias, zones, footprint fields, silkscreen, DRC, ERC, a pcbnew crash,
  AS_BUSY or AS_NOT_READY, a stale .lck file, ipc not_configured, DRC counts stuck at 199
  or 499 - and for loose asks like "is the board clean", "update the PCB", "route this
  net", "fix the DRC". Load it next to the project's own skill or map.
---

# KiCad 10 schematic and board work (generic)

This skill tells you how to change a KiCad 10 project without losing work, and how to
prove the change. It holds the house rules, the editing channels in their order, the
live-batch pattern, headless pcbnew scripting, the verification baseline and the traps
that already cost hours.

- **Not here:** fab files, stackup, BOM prices and the order (`pcb-fab`); SI simulation
  (`pcb-si`); board 3D and hub models (`engineering-3d`); house rules and multi-session
  protocol in full (`engineering-project`).
- **Companions (third-party, load when needed):** `konnect` (the Konnect reliability
  contract; read it once per session), `kicad-pcb`, `kicad-schematic`, `kicad-library`,
  `kicad-review`, `kicad-manufacture`. They teach generic Konnect workflows; this skill adds
  the house rules and the traps met on real boards.
- **Project facts win.** If the project has its own skill or project map, load it too. Its
  file names, baseline, push order and granted permissions override the defaults here.

## First steps in a project

1. Find the project map or project skill and the project memory folder. Read which
   permissions were granted there (headless Python, GUI, push, hub publishing).
2. Locate the files: `<project>/<name>.kicad_pro`, the board `<name>.kicad_pcb`, every
   `*.kicad_sch` (the root sheet has the project name), `<name>.kicad_dru`,
   `fp-lib-table`, `sym-lib-table`, project library folders.
3. Read `git status` and `git log -5`. Note untracked files that are the user's own
   downloads; never stage or delete them.
4. Check whether KiCad is running and who else works on the board. On Windows:
   `tasklist | findstr /I "kicad pcbnew eeschema"` in PowerShell or cmd (Git Bash turns
   `/I` into `I:/`; there use `tasklist | grep -iE "kicad|pcbnew|eeschema"`). On Linux:
   `ps -eo pid,comm | grep -iE "kicad|pcbnew|eeschema"`. Read the project's hand-over or
   peer note. Only one session drives the live board at a time.
5. Make or find the **accepted baseline** (DRC / ERC / parity of the last good commit,
   recipe below). Without it you cannot tell your change from old findings. To check a
   commit without touching the work tree: `git archive <commit> <project subdir> | tar -x
   -C <scratch>/base` (the files land under `<scratch>/base/<project subdir>/`), then run
   the scratch DRC with that sub-folder as the project dir.

## Rules (each with its reason)

1. **Background only.** No clicks, keystrokes or focus-stealing windows while the user
   works: they need the screen. Launch KiCad minimized when IPC needs it. Never use a GUI
   "send" helper just to check KiCad is idle; list processes or windows instead.
2. **KiCad files change only through Konnect (or headless pcbnew under rule 4), never
   as text.** Never text-edit `.kicad_sch`,
   `.kicad_pcb`, `.kicad_pro`, `.kicad_sym`, `.kicad_mod` or the lib tables. Reasons: a
   running pcbnew overwrites the file from memory on its next save, and the Konnect
   contract (`konnect` skill) forbids it.
3. **`.kicad_dru` is the one plain-text exception.** It is a rules file, not on Konnect's
   protected list. Append to it only with KiCad closed and with the user's OK, because a
   new rule changes what counts as clean.
4. **Headless pcbnew Python is allowed by default, under conditions:** Konnect first where
   it can do the job; KiCad closed on that board (or work on a copy); copy first; scope
   proven by a diff (`scripts/pcb_board_diff.py`) and kicad-cli DRC before the change
   reaches the real file. A project map that forbids it wins.
5. **GUI only when the user asks for it or grants it for a named step, per occasion.**
   Then use the foreground guard in `references/gui-steps.md`.
6. **The user decides** part choices, footprint swaps, rule exceptions, licensed or
   signed-in downloads (manufacturer STEP files behind a login stay the user's job).
   Propose, then wait. Open decisions stay open.
7. **One writer on the live board.** Konnect tools without a `board` argument (`save_project`,
   `refill_zones`, ...) act on whatever board KiCad has open. Never call them from probes,
   verifier agents or scratch experiments while KiCad is live: a verifier once saved the
   live board this way.
8. **Economy.** Run routing work sequentially, one area at a time, with a checkpoint file
   each. Routing agents in parallel each read big files and none finishes; they use up
   the usage limit with nothing to show. Agents extract compact tables with scripts and
   never `Read` a board file.
9. **Reports** follow the house order (`engineering-project`): what was tested, how,
   results, conclusions, ways to resolve. Say what is not proven.
10. **A concept sketch from the user is the spec.** Keep its outline, its attachment
    method and what sits where. When a constraint forces a change, list it and ask before
    you build it. Why: one add-on board took three redesigns, each drifting from the
    sketch: too wide and half the channels, then standing on posts where the sketch
    soldered it flat like the parts it replaces, then power moved off the sketch's
    outline.

## Pick the editing channel

Use the first channel that can do the job.

| # | Channel | When | Why this order |
|---|---|---|---|
| 1 | **Konnect live (IPC)**, KiCad running with exactly this board open | placement, tracks, vias, pours, net classes, read-backs, saves | pcbnew holds the board in memory; anything written behind it is lost on its next save |
| 2 | **Konnect file mode**, KiCad fully closed | layers (`add_layer`), project settings, rules in `.kicad_pro` | no live editor to fight; with KiCad running but no board open Konnect refuses file mode, so open the board or close KiCad |
| 3 | **Headless pcbnew Python** (KiCad's own Python), KiCad closed, copy first | what Konnect 0.13 cannot do: delete or move vias, rip-up and re-route, stub trims, `board_only`, footprint fields, pad edits, silkscreen passes, zone priority, board minimums, layer-count reduction, Specctra DSN / SES | uses KiCad's own API, so the file stays valid; the diff proves scope |
| 4 | **KiCad GUI**, only on request | F8 Update PCB for custom-shape-pad footprints and footprint swaps, Annotate, rule areas from shapes, DNP / Exclude-from-BOM ticks, stackup dielectric table, interactive push-and-shove | no API path exists in Konnect 0.13 |

Konnect 0.13 has **no** call to delete or move a via, edit / move / delete a zone, create a
rule area, place blind or buried vias, remove a layer, set DNP or Exclude-from-BOM, or write
the physical stackup. Check the current catalogue with `list_toolboxes` before relying on
this list; a newer Konnect may close a gap. Catalogue and setup: `references/konnect-live.md`.

## Recipe A: a live change through Konnect batches

1. Preflight: KiCad running, board open, IPC reachable. The runner gate checks
   `check_kicad_ui` (ipc_responsive true), `open_project` (open boards == exactly this
   board), `get_board_info` (source "ipc") and `get_netclasses(board_source="live")`.
2. Get the exact argument names from the schemas, never from memory:
   `python3 scripts/konnect_batch.py --schemas pcb_components pcb_routing > schemas.json`.
3. Write the batch as `<project>/<batches>/NNN_<what>.json`:
   `{"load": [toolsets], "calls": [{"name": ..., "arguments": {...}}]}`, plus
   `NNN_<what>.expect.json` with the read-back values when the batch writes. Generate it
   from a `.py` or write it with the Write tool: bash heredocs and `python -c` one-liners
   collapse `\\` in Windows paths.
4. Run it: `python3 scripts/konnect_batch.py NNN_<what>.json --board <abs board path>`.
   It stops at the first call that does not prove a live, complete result (FAIL, PART,
   FILE, GATE, CONFLICT) and writes `NNN_<what>.out.jsonl`.
5. On a stop, inspect before retrying: a write may have applied before the error. Rerun
   only the remaining calls as a new batch.
6. Save in its own call (or batch), then read back from the saved state.
7. Verify (below), commit the batch, its `.out.jsonl` and the board together, and add one
   line per batch to the folder's README.

Safe-to-rerun batches: read-backs and dry runs first, writes guarded by the runner's gate,
one pour per batch, deletes by UUID only for items a query just listed. Details and the
pour / save cadence: `references/konnect-live.md`.

## Recipe B: a headless pcbnew change

1. Check the permission (rule 4) and that KiCad is closed (process list, first steps 4).
2. Copy the whole project set to `<scratch>/` (board, `.kicad_pro`, `.kicad_dru`, sheets,
   lib tables, project libs). Load the board from next to its `.kicad_pro`: a board loaded
   elsewhere picks up default rules and saves them into itself.
3. Run with KiCad's interpreter (`<kicad-python>`, see "What your setup needs"):
   `<kicad-python> -I <script.py> <scratch>/<name>.kicad_pcb ... --dry-run`. A separately
   installed Python has no `pcbnew`. On Windows pass `C:/...` or `C:\...` paths, never
   `/c/...`.
4. Guard every delete by UUID plus recorded kind, net, layer and geometry; exit before
   changing anything on a mismatch. Save with `pcbnew.SaveBoard(path, board, True)`.
5. Prove scope with `scripts/pcb_board_diff.py` (only the intended items changed), then
   DRC on the copy. Only then apply to the real board (`--in-place`; the bundled apply
   script never overwrites its input without it), and verify again.

Template, API notes and worked patterns: `references/headless.md`. A generic guarded
apply script: `scripts/pcb_apply_copper.py`.

## Recipe C: schematic change and update PCB

1. Edit the schematic only through Konnect (schematic toolsets; see `kicad-schematic`).
   If the project has a generator that writes `.kicad_sch`, freeze it once Konnect edits
   start: a regenerate destroys those edits.
2. ERC on a copy (`kicad-cli sch erc`), expect the baseline, plus the project's own checks.
3. Sync: `update_pcb_from_schematic(dry_run=True)` first, read the plan, then apply with
   `expected_plan_revision`. Eeschema must not have the root sheet open.
4. If the dry run refuses (custom-shape pads, footprint swaps), ask for the GUI F8 recipe.
5. DRC with `--schematic-parity`; parity must be 0.

Details (DNP, fields, annotate, parity script, lib_symbols re-sort): `references/schematic.md`.
For nested sheets, repo reorganisation or Konnect project-ownership errors, read section 8
there before editing: a missing child sheet can still give a successful CLI exit.

## Recipe D: rules, net classes, routing

- Net classes and assignments: Konnect `create_netclass` / `assign_net_to_class`.
- Custom rules: `.kicad_dru` (rule 3). Scope with `A.memberOfFootprint('lib:fp')`; never
  `A.Parent.Reference` (KiCad 10 then drops the whole file, silently).
- Accept a new rule only when kicad-cli DRC on a copy shows exactly the targeted items gone
  and nothing else changed. A rule that adds a check, such as a per-layer width for a
  class, needs a negative control: on a copy from before the fix it must flag exactly
  the known bad items (`references/routing.md`).
- Larger copper work: design off-board on a copy, prove with kicad-cli, replay as live
  batches, read back. Autorouting with Freerouting goes through a DSN / SES round trip on a
  copy. Both in `references/routing.md`.
- High-speed pairs must look hand-routed (coupled, 45 degree, one compact serpentine);
  render and show before writing to the board. `references/routing.md` section 9.
- 0 open links, 0 rule errors and parity 0 mean connected, not ready for fab. Review the
  layout against each chip's data-sheet layout section, place by function, and add the
  findings to the check script as gates. `references/routing.md` section 10.

## Verify every change

Run the checks on a scratch copy, never in the repo: kicad-cli writes a `.kicad_prl` next
to the board, and `--save-board` would rewrite it.

```
python3 scripts/kicad_scratch_drc.py <project dir> <scratch dir> [--board <name>.kicad_pcb]
python3 scripts/drc_compare.py <baseline drc.json> <scratch dir>/drc.json
```

The first copies the project set and runs
`kicad-cli pcb drc --refill-zones --schematic-parity --severity-all --format json` and
`kicad-cli sch erc --severity-all --format json`. The second compares per type, per net and
per unconnected edge. A change passes when:

- no item appears outside the accepted classes listed in the project notes;
- no net gains unconnected items, and the total does not rise;
- warning counts are unchanged unless the change explains them;
- schematic parity is 0 and ERC matches its baseline.

Compare like with like: both sides refilled the same way. A count of exactly 199 for one
type, or 499 unconnected, is KiCad's report cap and proves nothing; count with pcbnew
connectivity instead. Full method: `references/verification.md`.

## Traps (the ones that bite first)

| Symptom | Cause | Fix |
|---|---|---|
| pcbnew dies (stack overflow `0xc00000fd` in `_pcbnew.dll`) or answers `AS_BUSY` right after `add_copper_pour` / a fill over IPC | zone fill over IPC in KiCad 10.0.6 (seen in two projects) | one pour per batch, wait ~15 s, save in a separate batch; or add zones on the closed file and fill with `kicad-cli pcb drc --refill-zones --save-board` on a copy |
| every IPC call answers `AS_NOT_READY` after a crash | stale `~<name>.kicad_pcb.lck` makes KiCad show a modal "already open" dialog | kill pcbnew, delete the lock, relaunch pcbnew minimized on the board |
| `open_project` says `ipc not_configured` | KiCad API not enabled or socket path not set in Konnect | user does the one-time setup in `references/konnect-live.md` |
| a session's `mcp__konnect__*` tools use an old socket | the native server keeps the config it started with | restart the session, or drive a fresh Konnect process through `scripts/konnect_batch.py` |
| a "live" write landed in the file, or vanished | Konnect fell back to file mode (board not open) and pcbnew later saved over it | treat `source: "file"` / `fallback_reason` as failure; the runner stops on it |
| `update_pcb_from_schematic` refuses | custom-shape-pad footprints, footprint swaps, or eeschema has the root sheet open | close the root sheet; F8 in the GUI with the user's OK |
| `set_component_placements` refuses every ref | the call is atomic; one custom-pad footprint blocks all | place custom-pad parts in a second call after a save |
| `.kicad_dru` rules have no effect, no error | `A.Parent.Reference` makes KiCad 10 drop the whole file; kicad-cli is silent | `A.memberOfFootprint('lib:fp')`; prove each rule by its target items vanishing |
| deleting dangling-flagged tracks raised unconnected (4 -> 18 once) | new routes join old segments mid-span; flagged segments still carry connectivity | trim back to the last junction under a connectivity guard |
| unconnected list names a different track for the same gap | two tracks end at the same anchor; DRC picks either | compare unconnected items as edges (`scripts/drc_compare.py`) |
| `.kicad_pro` rewritten, or default rules appear in the board after a script | `board.Save()` rewrites project settings; a board loaded away from its `.kicad_pro` gets defaults | load next to the `.kicad_pro`; `pcbnew.SaveBoard(path, board, True)` |

All traps (zones, Freerouting, footprints, 3D models, schematic, paths):
`references/traps.md`.

## Git habits in a shared KiCad repo

- Commit with a pathspec: the board, the batch or script, its output and README line together.
- Leave the user's untracked downloads alone.
- When the board folder is itself a git repo, work on the real board with a commit after
  each verified step rather than on check copies, unless the project map says otherwise.
  Why: each commit is a way back, so a copy adds work without adding safety. Headless
  runs still need KiCad closed on that project.
- An eeschema save re-sorts `lib_symbols` in every sheet: a huge diff with no content
  change. Say so in the commit message.
- Fills in a committed board go stale. Refill before Gerbers (`pcb-fab`) and before any
  zone-dependent check.
- Live board hand-over between sessions: the session that holds the board replies "board
  is yours" with the commit hash; send no Konnect call until "board is back". Push order
  and remotes come from the project map (`git remote -v`); ask if it does not say.
- A CAD hub mirror (`engineering-3d`, `hammerola`): the project map says whether saved,
  verified schematic or board milestones go there. Never edit CAD in the hub mirror. Keep
  committed GLB files under GitHub's 100 MB limit (copper layers made one 86-123 MB;
  commit a parts-only GLB).

## What your setup needs

KiCad, Konnect and the IPC socket run on the workstation; a headless Linux host may have
`kicad-cli` and `pcbnew` but no Konnect or IPC. The defaults below are KiCad's and
Konnect's; the versions are the ones this skill was checked on. Record your own paths in
the project map or your personal `CLAUDE.md`.

| Item | Default | Check |
|---|---|---|
| KiCad 10 (checked on 10.0.6): `kicad-cli`, `pcbnew`, and KiCad's Python with `pcbnew` (`<kicad-python>` in this skill) | Windows: `C:\Program Files\KiCad\10.0\bin\` (`kicad-cli.exe`, `python.exe`, `pcbnew.exe`). Linux packages: `kicad-cli` on PATH, `pcbnew` in the system `python3` | `kicad-cli version`; `<kicad-python> -c "import pcbnew"` |
| Stock libraries | `share\kicad\footprints`, `...\3dmodels` under the KiCad install (`${KICAD10_3DMODEL_DIR}`) | list the folders |
| Konnect plugin (checked on 0.13.0) | KiCad's 3rd-party plugin folder, `KiCad\10.0\3rdparty\plugins\com_github_mixelpixx_konnect\`, on Windows under `Documents` (OneDrive may redirect it): `bin\konnect.exe`, `settings.json` with `ipc_socket_path`, `kicad_cli`, `jlcpcb_db_path`; or a `konnect` binary on PATH | `get_installation_info`; `KONNECT_EXE` points `scripts/konnect_batch.py` at any other location |
| IPC socket | Windows `ipc://%TEMP%\kicad\api.sock`, Linux `/tmp/kicad/api.sock`; set in KiCad Preferences > Plugins and in Konnect's `settings.json` | `check_kicad_ui` |
| Python 3.9+ for the stdlib scripts; it has no `pcbnew` | `python3`; on Windows `py -3` (`python` / `python3` can be Microsoft Store stubs) | `python3 --version` |
| Freerouting (checked on 2.5.0) | the jar and a Java runtime (a bundled JRE works without a system Java) | `java -version` |

## References and scripts

The scripts sit in this skill's `scripts/` folder; call them by the skill folder's full
path, with `python3` (`py -3` on Windows). Scripts marked "KiCad python" need
`<kicad-python>`.

| Read / run | When |
|---|---|
| `references/konnect-live.md` | setting up Konnect / IPC, writing or running live batches, the 0.13 tool catalogue, pours and saves, crash recovery |
| `references/headless.md` | writing a pcbnew script: template, KiCad 10 API notes, save rules, worked patterns |
| `references/verification.md` | baselines, DRC / ERC JSON shapes, report caps, parity, acceptance wording |
| `references/routing.md` | off-board design and replay, pours with holes, stitching, rip-up, Freerouting, the hand-routed look for high-speed pairs, the layout review after routing |
| `references/schematic.md` | schematic edits, sync to the board, F8, DNP, fields, annotate |
| `references/gui-steps.md` | the user allowed a GUI step: foreground guard and the known GUI recipes |
| `references/traps.md` | anything odd: the full symptom / cause / fix table |
| `scripts/konnect_batch.py` | run one live batch through a fresh Konnect stdio server with the stop-on-first-doubt gate (syntax-checked, not run end to end) |
| `scripts/kicad_scratch_drc.py` | copy a project to scratch and run DRC + ERC to JSON |
| `scripts/drc_compare.py` | compare two DRC JSONs per type, net and unconnected edge |
| `scripts/pcb_board_diff.py` | KiCad python: item-level diff of two boards, to prove a headless edit's scope |
| `scripts/pcb_apply_copper.py` | KiCad python: guarded headless delete / add of tracks and vias from a design JSON; exactly one of `--dry-run`, `--out <copy>`, `--in-place` |
