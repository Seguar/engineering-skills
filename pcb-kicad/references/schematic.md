# Schematic work and schematic -> board

## 1. Source of truth

- The `.kicad_sch` files are the source once anyone edits them in KiCad or through Konnect.
- If the project started from a generator that writes `.kicad_sch` (a stdlib Python script,
  for example), **freeze** it at the first Konnect edit: let it only run checks and exports,
  and make a regenerate need an explicit overwrite flag. A regenerate destroys every
  Konnect edit.
- Edit only through Konnect: component edits, wiring, batch edits (generic how-to in the
  `kicad-schematic` companion). Eeschema has no item-level IPC, so Konnect edits schematics
  file-based; read the `konnect` skill for how it treats a sheet that is open in Eeschema.
- `batch_edit_schematic_components` changed a field on about 900 symbols in one call; use it
  for bulk field work instead of hundreds of single calls.
- Keep the project's written spec and its check scripts in the same commit as the
  schematic change they describe.
- A schematic drawn from the board (one symbol per footprint, pad nets as global labels,
  written through Konnect's file engine; 2400 parts on one board): size each grid cell from
  the symbol's pin extents. Fixed cells let the label stubs of 25 mm tall symbols touch
  their neighbours' and merged GND with power rails. Then run ERC and parity: DNP and
  Exclude-from-BOM flags, which Konnect cannot set, show as attribute-only items. When they
  reach the 199 report cap, check a variant with those parts fitted; it came back to the
  true count (15), so nothing else hid behind the cap.

## 2. Checks before a commit

```
kicad-cli sch erc --severity-all --format json -o <scratch>/erc.json <scratch>/<root>.kicad_sch
kicad-cli sch export netlist --format kicadxml -o <scratch>/netlist.xml <scratch>/<root>.kicad_sch
```

- ERC usually must be 0 errors / 0 warnings, or equal to the recorded baseline.
- Run the project's own rule checks (connector pin maps, power nets, address maps) if it has
  them.
- `scripts/kicad_scratch_drc.py` runs the ERC as part of the board check.

## 3. Fields and attributes Konnect 0.13 cannot set

- **DNP** and **Exclude from BOM** must be ticked in Eeschema (GUI, by the user or with
  permission). KiCost ignores KiCad's `dnp`; a BOM script must inject its own field
  (`pcb-fab`).
- **Footprint fields on the board** (Datasheet, Price, ...) and **`board_only`**: Konnect /
  IPC carries neither. Use the GUI F8 "Update footprint fields" or the headless netlist
  pattern in `references/headless.md`.
- `update_footprints_from_library` does not carry `board_only`; re-apply it afterwards.

## 4. Numbering

- Annotate is a GUI step. Per sheet: current sheet only, keep existing references, first
  free number after a chosen base. Follow the project's reference scheme (page-based or
  block-based numbers) as written in its notes.

## 5. Datasheets

- Store PDFs in a project folder (for example `<project>/hw/ds/`) with a manifest of URL,
  size and sha256; point the Datasheet field at the local file (`${KIPRJMOD}/...`).
- Fetch from manufacturer sites only, and only with the user's OK. Files behind a sign-in,
  a captcha or no-redistribution terms are the user's to download and stay out of public
  repos. Details: `pcb-fab`.

## 6. Schematic -> board (update PCB)

1. Close the root sheet in Eeschema (or Eeschema altogether); Konnect's sync refuses with
   `preflight_conflict` while it is open.
2. Dry run: `update_pcb_from_schematic(schematic, board, dry_run=True)` through the live
   runner (a CONFLICT verdict stops it). Read the plan.
3. Apply: `dry_run=False, expected_plan_revision=<rev from the dry run>`.
4. A second dry run that returns a no-op proves the sync complete. On a first sync all
   footprints land on F.Cu, unplaced.
5. Konnect refuses footprints with **custom-shape pads** (several stock footprints have
   them) and **footprint swaps**. Then ask the user for the GUI F8 recipe
   (`references/gui-steps.md`).
6. DRC with `--schematic-parity`: parity 0. Check that net class member counts still match.
7. After any sync, check the placed footprints still carry their 3D models: after one sync
   almost every placed footprint had lost its `(model ...)` entry, also where the library
   footprint has one. Restore with `set_placed_footprint_models` (inspect, then
   append with the revision) and prove with an item-by-item compare that only model entries
   changed.

## 7. Diffs

- An Eeschema save re-sorts `lib_symbols` in every sheet: a huge diff without content
  change. Say so in the commit message so a reviewer does not hunt for it.
- After a GUI F8 save, multi-unit symbols may report identity conflicts that KiCad resolves
  itself; check the diff is what the plan said.

## 8. Nested sheets and Konnect ownership (checked on Konnect 0.13.0)

- KiCad resolves a Sheetfile relative to its containing sheet: a root may name
  `sheets/child.kicad_sch`, while a sibling sheet in `sheets/` names `child.kicad_sch`.
  Move or relink sheets through Konnect. Preserve the hierarchy in scratch copies;
  audit helpers that glob only the project root and remap cached file paths.
- A missing child can load as an empty sheet while kicad-cli exits 0. Compare sheet/page
  counts, netlist, BOM, ERC findings and board parity against the baseline; exit status
  alone cannot prove a reorganisation preserved the design.
- Pass absolute sub-sheet paths to Konnect; it does not expand `~`. In Konnect 0.13.0,
  `add_hierarchical_sheet`, `edit_sheet`, `duplicate_sheet`, `get_sheet_hierarchy` and
  `renumber_sheet_pages` need the root `project_name` on a sub-sheet because their default
  is its file stem. Component, wiring, batch and annotate tools discover ownership
  themselves and reject that argument. Check each tool schema rather than forwarding it
  to every call.
- Do not use `rename_project` on a nested-sheet project without proving its scope on a
  copy: this version rewrites only sheets beside the `.kicad_pro`, leaving nested
  project instances and annotations behind.
- "Cannot establish unique project ownership" in a scratch folder can mean stray root
  schematics in its parent are being treated as competing projects. Use a dedicated
  scratch parent, keep library-relative paths valid and check ownership before editing.
