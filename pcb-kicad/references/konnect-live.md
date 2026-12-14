# Konnect live batches (KiCad IPC)

Konnect is a KiCad plugin plus an MCP server. With KiCad's API enabled it edits the board
that pcbnew has open, through KiCad's IPC socket. The generic contract (protected files,
`source` / coverage fields, "an error after a write does not prove rollback") is in the
third-party `konnect` skill; read it once. This file adds the batch pattern that worked on
real boards and the facts of Konnect 0.13.0 on KiCad 10.0.6.

## Contents

1. One-time setup
2. Two ways to call Konnect
3. The batch pattern
4. The runner gate (what makes a batch safe to rerun)
5. Pours, refills and saves
6. Read-backs and the expect file
7. Tool catalogue of Konnect 0.13.0
8. Argument notes for the tools used most
9. Hand-over of the live board

## 1. One-time setup

The user does these GUI steps; ask for them, do not click them yourself.

1. Open the `.kicad_pro` in KiCad, open the PCB editor, save once (this creates the
   `.kicad_pcb` if the project is new; Konnect needs the file to exist).
2. Preferences > Plugins > enable the KiCad API; copy the `ipc://` address.
3. PCB editor > Tools > External Plugins > Konnect > paste the address into "IPC Socket",
   save. It lands in the plugin's `settings.json` as `ipc_socket_path`.
4. Restart the Claude session if you want the native `mcp__konnect__*` tools: they keep the
   config they started with. A freshly started Konnect process (the bundled runner) reads
   the new path at once.
5. Keep the board open. Symptom of a missing step: `open_project` returns
   `ipc not_configured`.

`konnect init` installs Konnect's own skills, agents, four PreToolUse hooks in
`~/.claude/settings.json` and a user-scope MCP server `konnect` in `~/.claude.json`. Leave
those hooks in place; they are the user's installation, not yours to change.

## 2. Two ways to call Konnect

- **Native MCP tools** (`mcp__konnect__*`) in the session. Fine for single reads. Load
  toolsets first (`list_toolboxes`, `load_toolset`).
- **A stdio client per batch** (`scripts/konnect_batch.py`): starts the Konnect executable, sends
  `initialize` (protocol version `2025-06-18`) and `notifications/initialized`, loads the
  batch's toolsets, then `tools/call` for each call. Results come back as `content[].text`
  (JSON when parseable) with `isError`. Each run is one server session, so load toolsets
  and make the calls in the same batch. Use it for every write: the batch file is the
  record, and the runner refuses to continue after a doubtful result.

Toolset load order that worked: `sch_export, pcb_board, pcb_components, pcb_routing,
placement, pcb_export, verification`. Schematic editing toolsets (`sch_components`,
`sch_wiring`, `sch_batch`) are named in the `konnect` skill; `tools/list` after a load gives
the input schemas. Capture them once per Konnect version
(`<project>/<batches>/konnect_schemas_<version>.json`) and validate generated arguments
against them before a run.

## 3. The batch pattern

```
<project>/<batches>/
  README.md                one line per batch: number, what, result, commit
  040_place_power.json     {"load": [...], "calls": [{"name": ..., "arguments": {...}}]}
  040_place_power.expect.json   values the read-back calls must return
  040_place_power.out.jsonl     raw results, one line per call (written by the runner)
```

- Number batches `NNN_<what>` in run order; take the next free number, never reuse one.
- Group series by hundreds when a project has phases (placement, routing, fixes) and give
  each series a `README_<series>.md`.
- Generate large batches with a script: inputs read-only, deterministic output (sorted, no
  timestamps), never opens or writes a KiCad file, validates every call against the
  captured schemas, writes the `.expect.json` sidecar and a `--check` mode that compares a
  run's read-backs.
- Keep the batch small enough to reason about: at most ~240 calls per copper batch.
- Put read-backs at the end of the batch that writes, after its save.

## 4. The runner gate

A batch is safe to rerun when it can never write to the wrong board, never write to the
file behind pcbnew's back, and stops at the first doubtful result. The bundled runner
classifies each result and stops on:

| Verdict | Meaning | Detected from |
|---|---|---|
| FAIL | the call failed | `isError: true` |
| PART | partial result | non-empty `errors` / `unresolved` list, `outcome.status` not complete, `outcome.failed > 0`, `success: false` |
| FILE | Konnect used the saved file, not the live board | `source: "file"` or any `fallback_reason` |
| GATE | wrong or no board open | `check_kicad_ui.ipc_responsive` not true; `open_project` without `requested_open`, or `open_boards` not exactly this board; `get_board_info.source` not `"ipc"` |
| CONFLICT | a sync plan with conflicts | `update_pcb_from_schematic` with `status: "conflict"`, planned / applied conflicts or diagnostics (its `isError` is false) |
| CHECK | report, do not stop | `get_board_stackup` findings |
| WARN | report, do not stop | non-empty `warnings` list; a created symbol pin moved off its requested position |

Notes:
- `run_erc` returns `errors` as a **count**: a design finding, not a failed call.
- An earlier runner sent every call even after a FAIL and reported a file-mode write as
  "ok". That is why the gate exists.
- After a stop, the message is "a write may have applied before an error": inspect the
  board, then rerun only what remains.
- Preflight calls that make a stopping runner safe: `check_kicad_ui(timeout_seconds=10)`,
  `open_project(path=<board>)`, `get_board_info(board)`,
  `get_netclasses(board, board_source="live")`. The last one fails unless this exact
  board is open in a reachable KiCad, so the runner never reaches a write that could fall
  back to the file.

## 5. Pours, refills and saves

KiCad 10.0.6 crashed (stack overflow `0xc00000fd` in `_pcbnew.dll`) during a save poll right
after `add_copper_pour`, and answered `AS_BUSY` to the next call after a pour more than once.
In a second project pcbnew exited while filling the first zone over IPC. So:

1. Copper batches (tracks, vias) first, each ending with `save_project` and its read-backs.
2. Each pour in its own batch, no refill call in it.
3. Wait about 15 s, then a separate save batch.
4. Refill once at the end (`refill_zones` refills the whole board through IPC), then save.
   If the runner times out while KiCad is busy filling, ask the user to refill in the GUI.
5. Alternative that avoids IPC fills: add zones with Konnect on the **closed** file, then
   `kicad-cli pcb drc --refill-zones --save-board` on a copy. "Zone edits should be done
   with the editor closed."

Crash recovery: kill pcbnew; delete `<dir>/~<name>.kicad_pcb.lck` (else a modal "already
open" dialog blocks IPC with `AS_NOT_READY`); relaunch pcbnew minimized on the board; check
the saved file before rerunning anything.

## 6. Read-backs and the expect file

Read back from the live board after the save, and compare with the expect file:

- placements from the **last** `get_component_list`: tolerate field names (`reference` /
  `ref`, nested `position` or flat `x` / `x_mm`, `rotation` / `orientation` / `angle`,
  `layer` / `side`); tolerance 0.005 mm and 0.05 deg; normalise layer names (`B.Cu`,
  `bottom`, `back`);
- pads with `get_pad_position(reference, pad_number)` within 0.005 mm;
- tracks with `query_traces`; net classes with `get_netclasses` (patterns, matched nets);
- rules with `get_design_rules`, sizes with `get_predefined_sizes`;
- courtyards with `check_clearance(ref1, ref2, mode="courtyard")` (distance > 0).

Do not trust these as live evidence: `get_board_extents` parses the saved file even with
KiCad live and ignores `gr_poly`; `get_layer_list` and `get_netclasses` read the saved file
unless `board_source="live"`; DRC entry points default to saved files. Prove geometry by
reading the saved board after `save_project`.

## 7. Tool catalogue of Konnect 0.13.0

Captured from `tools/list` (Konnect 0.13.0, KiCad 10.0.6). Recheck with `list_toolboxes`.

- **always loaded:** add_design_rule, create_project, get_active_toolsets,
  get_effective_config, get_installation_info, get_project_info, get_recent_calls,
  list_design_rules, list_toolboxes, load_project_config, load_toolset, load_user_config,
  open_project, open_schematic_viewer, rename_project, save_project, save_project_config,
  save_user_config, server_stats, snapshot_project, unload_toolset
- **library:** create_footprint, create_symbol, delete_symbol, edit_footprint_pad,
  get_footprint_info, get_symbol_info, list_footprint_libraries, list_library_footprints,
  list_symbol_libraries, list_symbols_in_library, register_footprint_library,
  register_symbol_library, search_footprints, search_symbols, set_footprint_graphics,
  set_footprint_metadata, set_footprint_models
- **pcb_board:** add_board_outline, add_board_text, add_layer, add_mounting_hole, add_zone,
  delete_graphics, get_board_extents, get_board_info, get_board_stackup, get_layer_list,
  import_svg_logo, set_active_layer, set_board_size
- **pcb_components:** align_components, delete_component, duplicate_component,
  edit_board_footprint_graphic, edit_component, find_component, flip_component,
  get_board_2d_view, get_component_list, get_component_pads, get_pad_position,
  list_board_footprint_graphics, move_component, place_component, place_component_array,
  repair_corrupted_footprints, rotate_component, set_component_placements,
  set_placed_footprint_models, update_footprints_from_library
- **pcb_export:** export_3d, export_bom, export_dxf, export_gencad, export_gerber,
  export_ipc2581, export_netlist, export_odb, export_pdf, export_position_file,
  export_specctra_dsn, export_svg, get_drc_violations, refill_zones
- **pcb_routing:** add_copper_pour, add_net, add_via, apply_specctra_ses, assign_net_to_class,
  create_netclass, delete_trace, get_netclasses, get_nets_list, modify_trace,
  plan_specctra_ses_import, query_traces, route_differential_pair, route_pad_to_pad,
  route_trace
- **placement:** auto_place_from_schematic, place_decoupling_caps, plan_bga_fanout,
  refine_placement_force_directed, score_placement
- **sch_export:** compare_visual_baseline, export_netlist_summary, export_schematic_pdf,
  export_schematic_svg, fix_connectivity, generate_netlist, render_schematic_png, run_erc,
  set_visual_baseline, update_pcb_from_schematic
- **verification:** check_clearance, check_kicad_ui, copy_routing_pattern,
  get_design_rules, get_predefined_sizes, launch_kicad_ui, run_drc, set_design_rules,
  set_layer_constraints, set_predefined_sizes
- An `integration` toolset with `check_freerouting` was used in another project.

The SES import tools are listed, but one project recorded "Konnect has no session import"
and used `pcbnew.ImportSpecctraSES` on a copy; test them on a copy before relying on them.

## 8. Argument notes for the tools used most

- `route_trace`: one straight segment per call. No arcs; chamfer with short 45 degree
  segments.
- `add_via`: through vias only.
- `add_copper_pour`: one outline polygon on one layer, no holes (see `references/routing.md`
  for holes via zero-width slits).
- `delete_trace {board, uuid}`: track segments only; it refuses anything `query_traces` does
  not list as a trace segment, so vias cannot be deleted.
- `set_component_placements`: atomic. One refused reference (custom-shape pads on the typed
  placement or closed-board flip path) holds back all the others; place those parts in a
  second call after a save. Live, `flip_component` is KiCad's own FlipItems.
- `x, y` of a placement is the footprint **origin**, not the body centre. On B.Cu the
  rotation is the B.Cu orientation; after a flip check where pin 1 went
  (`get_pad_position`) instead of reusing the front-side angle.
- `update_pcb_from_schematic(schematic, board, dry_run=True)` returns a plan revision; apply
  with `dry_run=False, expected_plan_revision=<rev>`. A re-sync dry run that returns a
  no-op proves the sync complete.
- `set_placed_footprint_models`: modes `inspect` / `append` / `replace` (`model_index`);
  pass `expected_models_revision` from the inspect (optimistic concurrency); model
  `{"path": "${KIPRJMOD}/3d/<part>.step"}`. It drops the footprint `(units ...)` pin lists;
  F8 restores them.
- `run_drc(board, sync_live_board=True, severity="warning", output=..., limit=200)`.
- `import_svg_logo` of an SVG polygon onto `Edge.Cuts` wrote an exact board outline; list
  the layer with `delete_graphics(layer, dry_run=True)` before and after. Approximate a
  concave fillet with chords.
- `batch_edit_schematic_components` set a hidden field on about 900 symbols in one call.
- Layer name of User.Drawings in Konnect is `Dwgs.User`.
- `plan_bga_fanout` puts a via on every inner ball, connected or not; write your own fan-out
  for a dense BGA.
- Konnect's JLC parts search cannot see a parts DB at a non-default path; query that DB with
  sqlite instead (fab territory).

## 9. Hand-over of the live board

Only one session drives the live board. When another session asks for it, finish or stop
your batch, save, commit, and reply "board is yours" with the commit hash. Send no Konnect
call until it says "board is back" (or "board free"). Verifier agents get read-only file
work, never live Konnect calls.
