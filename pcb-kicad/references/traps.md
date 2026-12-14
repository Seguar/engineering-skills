# Traps: symptom, cause, fix

Versions: KiCad 10.0.6, Konnect 0.13.0, Freerouting 2.5.0, unless a row says otherwise.
Recheck a Konnect row with `list_toolboxes` / the tool schema when Konnect is newer.

## Contents

1. Konnect and IPC
2. Zones and pours
3. Footprints, models, schematic sync
4. Rules and DRC reports
5. Headless pcbnew and paths
6. Routing and Freerouting
7. Files, git, exports

## 1. Konnect and IPC

| Symptom | Cause | Fix |
|---|---|---|
| `open_project` -> `ipc not_configured` | KiCad API not enabled, socket not set in Konnect, or KiCad not running | one-time setup in `references/konnect-live.md` section 1 |
| Konnect refuses file mode | KiCad is running but no board is open | open the project and board in KiCad, or close KiCad entirely |
| native `mcp__konnect__*` tools talk to an old socket | the session's server keeps the config it started with | restart the session, or use a fresh Konnect process per batch (`scripts/konnect_batch.py`) |
| native Konnect tools absent after `konnect init` | the MCP server registers for new sessions only | restart the session, or use the stdio runner |
| a write reported "ok" but is not on the live board | Konnect fell back to the saved file (`source: "file"`, `fallback_reason`); pcbnew later saved over it | treat any file-sourced result as failure; the runner's FILE verdict stops |
| the live board got saved by a probe or verifier | `save_project`, `refill_zones` and other tools without a `board` argument act on whatever KiCad has open | never call them outside the one session that owns the live board |
| a batch stopped mid-way | runner stopped on FAIL / PART / FILE / GATE / CONFLICT | a write may have applied before the error: inspect, then rerun only the rest |
| `set_component_placements` refuses all refs | atomic call; one custom-shape-pad footprint is refused on the typed path | split: custom-pad parts in a second call after a save |
| `get_board_extents` misses outline polygons | it parses the saved file (source `file`) and ignores `gr_poly` | prove geometry from the saved board after `save_project` |
| `get_layer_list` / `get_netclasses` show stale values | they read the saved file unless `board_source="live"` | pass `board_source="live"`; save first |
| board thickness reads e.g. 1.6062 instead of 1.6 | KiCad sums every stackup layer, masks included | compare with the sum of the layers, not the nominal |
| layer `User.Drawings` "not found" | Konnect's name is `Dwgs.User` | use the canonical name from a live `get_layer_list` |
| `run_erc` result has `errors: 3` but the call "worked" | that `errors` is a count of design findings | read it as ERC output, not as a failed call |
| `plan_bga_fanout` vias on unconnected balls | it fans out every inner ball | write your own fan-out script |
| Konnect parts search finds nothing in a custom parts DB | it cannot see a DB at a non-default path | query the DB with sqlite |
| no tool to delete / move a via, edit / move / delete a zone, create a rule area, place blind or buried vias, remove a layer, set DNP, write the stackup | Konnect 0.13 gaps | headless pcbnew (vias, zones priority, layer count), GUI (rule areas, DNP, stackup) |

## 2. Zones and pours

| Symptom | Cause | Fix |
|---|---|---|
| pcbnew dies with stack overflow `0xc00000fd` in `_pcbnew.dll` during the save poll after `add_copper_pour` | zone fill over IPC in KiCad 10.0.6 | one pour per batch, wait ~15 s, separate save batch |
| `AS_BUSY` on the call after a pour; pcbnew exits while filling the first zone | same cause (seen in a second project) | stop, check the saved file, rerun only the remaining pours; or add zones on the closed file and fill with `kicad-cli pcb drc --refill-zones --save-board` on a copy |
| every call answers `AS_NOT_READY` after a crash | stale `~<name>.kicad_pcb.lck` -> modal "already open" dialog | kill pcbnew, delete the lock files of the dead process, relaunch minimized |
| pour with a hole cannot be expressed | `add_copper_pour` takes one outline, no holes | zero-width slit from hole to outline (`SHAPE_POLY_SET::Fracture()`) |
| `zones_intersect` errors | overlapping or touching same-net zones with equal priority | one polygon, or a different priority (headless `SetAssignedPriority`) |
| `starved_thermal`, small SMD pads cut off a pour | thermal pad connection on outer pours | `pad_connection: "solid"`; PTH-only thermals are GUI-only |
| DRC after a headless edit or old commit shows odd zone items | stored fills are stale | refill on both sides before comparing |
| a rebuilt board reloads with a via on another net (KiCad 10.0.8) | on load KiCad gives a via that no track reaches the net of the fill it sits in, and the fills saved with the rebuild still match the old copper | `zone.UnFill()` on every zone before saving a rebuilt board, then fill with the project rules |
| a board built from a donor gains clearance errors where the donor had none (die fan-out) | the build deleted every zone, and rule areas (keep-outs) are zones too | skip `z.GetIsRuleArea()` zones when clearing pours, or copy them back from the donor |
| a headless zone with holes fills empty or wrong; the holes are missing from its outline (KiCad 10.0.8, four plane zones on one board) | `SHAPE_POLY_SET.Append(x, y)` without indices adds the point to the outer contour, not to the hole `NewHole()` just made | keep the indices: `io = ol.NewOutline()`, `ol.Append(x, y, io, -1)` for the outline, `ih = ol.NewHole(io)`, `ol.Append(x, y, io, ih)` for each hole point; check `ol.HoleCount(io)` and the filled area after a refill |

## 3. Footprints, models, schematic sync

| Symptom | Cause | Fix |
|---|---|---|
| `update_pcb_from_schematic` refuses | footprints with custom-shape pads, footprint swaps, or root sheet open (`preflight_conflict`) | close the root sheet; GUI F8 with the user's OK |
| footprint `(units ...)` pin lists gone | `set_placed_footprint_models` drops them; Konnect's sync does not notice | GUI F8 restores them |
| `board_only` lost | `update_footprints_from_library` does not carry it | re-apply headless |
| most placed footprints have no 3D model | the sync dropped the `(model ...)` entries | `set_placed_footprint_models` inspect -> append with `expected_models_revision`; compare item by item |
| project-library footprints render without bodies | no model attached; some stock parts have no STEP | attach a model; vendor STEP files behind a login are the user's download |
| pin 1 on the wrong side after a flip | on B.Cu the rotation is the B.Cu orientation, so a front-side angle copied to the back mirrors pin 1 | check where pin 1 went after every flip (`get_pad_position`) and pick the angle from that |
| placement off by the body offset | `x, y` is the footprint origin, not the body centre | place by origin |
| `lib_footprint_mismatch` items | board footprints differ from the library | Konnect `update_footprints_from_library` dry run to see what differs; decide with the user |
| Konnect edits gone after a "rebuild" | a generator rewrote the `.kicad_sch` | freeze generators once Konnect edits start |
| huge schematic diff after a save | Eeschema re-sorts `lib_symbols` in every sheet | expected; say so in the commit message |

## 4. Rules and DRC reports

| Symptom | Cause | Fix |
|---|---|---|
| custom rules silently ignored | `A.Parent.Reference` makes KiCad 10 drop the whole `.kicad_dru`; kicad-cli reports nothing | `A.memberOfFootprint('lib:fp')`; prove each rule by its targeted items vanishing |
| unclear which rule applied | several rules match | GUI Inspect > Clearance Resolution |
| a type count is exactly 199, or unconnected exactly 499 | report caps | count with pcbnew connectivity on a refilled copy |
| `solder_mask_bridge` count flips between runs | how fills pair near fine-pitch parts | compare per item |
| unconnected item names a different track for the same gap | two tracks end at the same anchor (tie) | compare unconnected items as edges (`scripts/drc_compare.py`) |
| `via_dangling` on a via with two or more connections | all of them on one layer | expected KiCad behaviour; rework the via or accept |
| a short stub 0.05-0.35 mm still dangling | both ends touch the same neighbour | trim it with the stub tool |
| deleting flagged segments raised unconnected (4 -> 18) | flagged segments still carried connectivity | trim to the last junction under a connectivity guard |
| baseline and new run disagree for no reason | one side refilled, the other not | refill both the same way |
| tens of new DRC errors right after a rule was added, all on the targeted items | a `.kicad_dru` written from an inline shell string lost its inner quotes (45 false errors once) | write rule files from a script or the Write tool, diff the file, then prove the rule by its items |

## 5. Headless pcbnew and paths

| Symptom | Cause | Fix |
|---|---|---|
| `ModuleNotFoundError: pcbnew` | a separately installed Python has no pcbnew | KiCad's own Python: on Windows `C:\Program Files\KiCad\10.0\bin\python.exe`; with the Linux packages, the system `python3` |
| path not found from Git Bash | `/c/...` paths passed to a Windows Python | pass `C:/...` |
| a path in Python source points to a strange file | `\1..` in a normal string is an octal escape (`\155`) | raw strings or forward slashes |
| JSON with Windows paths broken | bash heredocs and `python -c` one-liners collapse `\\` | write JSON with the Write tool or generate it from a `.py` |
| `.kicad_pro` changed after a script | `board.Save()` rewrites project settings | `pcbnew.SaveBoard(path, board, True)` |
| default rules saved into the board | board loaded away from its `.kicad_pro` | load next to the `.kicad_pro`; copy the whole set for dry runs |
| board minimums did not stick | they live in the `.kicad_pro` and the save skipped settings | save without skip-settings for that change only |
| your edit vanished after KiCad was used | pcbnew was open and saved its in-memory board | KiCad closed before any headless run |
| `FootprintLoad`, a second `GetDrawings()` and other calls fail after items were removed from a loaded board or footprint, or after a footprint swap or `SetField` (KiCad 10.0.8, Linux) | removal breaks pcbnew's SWIG state for the rest of the process: dropping the last Python reference to a removed item runs its destructor (`FindNet` / `GetStart` then return a bare `SwigPyObject`, core dump at exit) | keep every removed item referenced in a list until the script ends; or regenerate a generated board from scratch, or remove in a separate process and reload. To drop an item from a footprint just loaded from a library, move it to an unused layer instead of `Remove()`. Footprint swaps and field edits: one process per swap, save and reload in a fresh process. Outline edits: remove the old edges in one load and save, add the new ones in a second load. The `swig ... memory leak` lines printed on `Remove()` are harmless |
| tracks turn zero-length after a script swaps their start and end (51 tracks in one replay, KiCad 10.0.8) | `t.GetStart()` / `t.GetEnd()` return the track's own point, not a copy, so a saved start changes with `SetStart(end)` | copy both first: `s, e = pcbnew.VECTOR2I(t.GetStart()), pcbnew.VECTOR2I(t.GetEnd())`, then `t.SetStart(e)`, `t.SetEnd(s)`; copy any point you keep across a setter the same way |
| `b.Remove(zone)` fails with a `SwigPyObject` / `thisown` error (KiCad 10.0.8) | zone ownership in the SWIG wrapper | `b.Delete(item)` removes and frees it in one call; keep no Python reference to it afterwards |
| a script running `pgrep -f` / `pkill -f` matched or killed its own shell | the pattern also appears in the calling command line | wait on a PID, or match on something the shell's command line does not contain |

## 6. Routing and Freerouting

| Symptom | Cause | Fix |
|---|---|---|
| Konnect DSN export fails on a multilayer board | `export_specctra_dsn` handles bare 2-layer boards only | `pcbnew.ExportSpecctraDSN` on a copy |
| most failed connections "because some of their layers are disabled" | SMD pads of plane nets cannot reach plane layers with fan-out off | stitch each plane-net SMD pad (stub + via) before routing |
| `java.lang.OutOfMemoryError: Java heap space` in pass 1 | dense board; a larger heap alone did not cure it | stitch the plane nets first, then retry |
| `Unknown settings property` / `Failed to apply CLI router setting` | wrong settings key | warning only; fix the key, the run continued without it |
| no output on screen | `--gui.enabled=false` without a console | read `freerouting.log` |
| imported SES adds `hole_clearance`, `track_width`, `copper_edge_clearance` errors; supplies thin; pairs as single tracks | rules and classes not set before the DSN export | set classes, pair rules, hole / edge clearance first; DRC the import on a copy; never apply an unclean import |
| Freerouting reports a constant violation count | pre-existing items in its input | compare with the input, not with zero |
| `track_width` errors on a few short pin stubs after an SES import (10 at 0.06 mm against a 0.075 mm minimum) | Freerouting necks some pin stubs below the board minimum | clamp every imported width to the board minimum in the extraction step, then DRC |
| a long autorouting run ends with fewer routed links than it had earlier | many passes make Freerouting rip up its own tracks | stages: a few passes, then one-pass runs each from the last import, earlier routes marked `(type protect)` in the DSN (routing.md section 7) |
| a routing loop in a shell script misbehaves after the script was edited | bash reads a running script as it goes, so an edit changes the commands still to come | do not edit a wrapper while it runs; copy it and run the copy, or wait for the loop to end |
| a scripted route crosses a track in an X but the net stays open | KiCad connects items only where an anchor (track end, via centre, pad centre) lies inside the other item; a plain overlap is not a connection | end the new track on the other item, or add a via at the crossing |
| routing agents in parallel use up the usage limit | each agent reads big files, none finishes | sequential areas with checkpoints, compact tables from scripts |

## 7. Files, git, exports

| Symptom | Cause | Fix |
|---|---|---|
| a `.kicad_prl` appears next to a checked board | kicad-cli writes project-local settings | run checks on copies |
| Gerbers show old copper fills | committed fills are stale | refill before exporting (`pcb-fab`) |
| `kicad-cli pcb export glb` exits 2 when several run at once | parallel 3D exports | run the 3D exports one after another |
| GLB too big to push (86-123 MB with copper) | GitHub's 100 MB file limit | commit a parts-only GLB (`engineering-3d`) |
| a placement script moved parts you did not touch | it parks unplaced parts off-board by default | read its flags; pass the no-park option |
| 3D / IPC-2581 / STEP export shows equal dielectric layers | the board has no explicit stack-up; KiCad writes a placeholder (Konnect 0.13 cannot set one) | define the stack in Board Setup (or headless) before SI exports; else set it in the solver from the fab plan and match a straight reference pair to the fab calculator first |
