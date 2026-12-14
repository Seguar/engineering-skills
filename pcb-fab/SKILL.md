---
name: pcb-fab
description: >-
  Fab-independent method for the fabrication and assembly order package of any KiCad
  board; for a JLCPCB order, load pcb-fab-jlcpcb too. Covers a clean copy of the commit to order, zone refill, Gerbers,
  Excellon drill and the origin trap, DRC to JSON with accepted classes, fab notes and
  order-form settings, stackup and impedance (fab stackup id, 2D field solver, fab
  calculator), rails, fiducials and tooling holes, CPL / pick and place and the assembler
  BOM, rotations, DNP and Exclude-from-BOM handling, assembler part numbers, BOM prices without API keys (KiCost), cost per board, datasheets with
  a manifest, the pre-fab check and the bodge-wire log. Use it whenever a
  task mentions an order, JLC / JLCPCB, PCBA, Gerbers, drill files, kicad-cli export,
  stackup, impedance control, CPL, pick and place, rotations, LCSC, BOM prices, KiCost,
  datasheets, fiducials or rails, a bodge wire, or loose phrasings such as
  "prepare the order", "is the board ready for fab" or "how much does a board cost".
---

# pcb-fab: fabrication and assembly order package

This skill turns a finished KiCad board into a package the user can order: fab files, a
stackup with impedance, panel features, assembly files, part numbers, prices, cost,
datasheets and a pre-fab check. It holds what is fab-independent. JLCPCB specifics (file
columns, capabilities, form settings, fees, LCSC part numbers, rotations) are in the
`pcb-fab-jlcpcb` skill. For another fab, write the same facts for it into the project's
order notes, dated and sourced.

It does not edit the board or the schematic. Every change to a `.kicad_*` file goes
through the `pcb-kicad` skill (Konnect first). Companions:

| Need | Load |
|---|---|
| JLCPCB formats, limits, order form, fees, LCSC numbers | `pcb-fab-jlcpcb` |
| Change the board or schematic, set DNP, write Datasheet or Price fields | `pcb-kicad` |
| Full-wave check of a launch, via or line after sizing it here | `pcb-si` |
| House rules, project map, multi-session work, reporting | `engineering-project` |
| Board 3D (STEP / GLB) for the order page or the CAD hub | `engineering-3d` |
| Konnect's own manufacturing calls (`validate_for_manufacturing`, `estimate_cost`, `search_jlcpcb_parts`) | `kicad-manufacture` (third party) |
| The CAD hub's assembly-data rules and its `Price` field | `hammerola` (third party): `hammerola/references/manufacture-assembly.md`, `hammerola/references/boards.md` |

`kicad-manufacture` exports from the live board over IPC. This skill wins where they
differ: the files you hand over come from a copy of a named commit (rule 1), and Konnect
calls serve only as a cross-check.

If the project has its own skill or project map, load it as well. Project facts there
(stackup chosen, accepted DRC classes, decisions, paths) win over the defaults here.

## First steps in a project

1. Read the project map or project skill. Find the board repo, the order-notes folder
   (often `<project>/notes/pcb/order/` or similar) and who else writes in the repo.
2. Read the existing order notes before computing anything. Decisions recorded there
   (finish, via covering, rails, consigned parts) are settled; do not re-open them.
3. Ask the questions that change the whole package, once, and record the answers:
   - Fab assembles (PCBA) or bare boards plus stencil, assembled by the user? Bare
     boards drop the CPL, part numbers and assembly cost.
   - Quantity of boards, and which parts are already on hand or consigned (they are not
     bought; price them "for reference only").
   - Datasheet scope: all parts, or actives and connectors only. Downloading PDFs into
     the project needs the user's OK per project.
   - Which fab: the project map names it; if it is silent, ask. For JLCPCB, load
     `pcb-fab-jlcpcb`.
4. Find the commit to order: `git log -1 --format=%h -- <board>.kicad_pcb` shows the last
   board change. Order from that commit or a later one.

## Rules

1. **Read the board from a copy of a named commit, never from the live file.** One session
   at a time owns board writes. A Konnect call without a board argument acts on whatever
   board KiCad has open, and `kicad-cli pcb drc --save-board` writes the file it checks.
2. **Extract the whole tree** (`git archive <sha> | tar -x -C <copy>`), so `.kicad_pro` and
   `.kicad_dru` stay next to the `.kicad_pcb`. A lone board file gets default rules: its
   DRC is meaningless, and pcbnew saves those defaults if it writes the file.
3. **Fab files only after a zone refill.** A saved board can carry fills older than its
   copper. Pass `--check-zones` to the Gerber export and `--refill-zones` to the DRC.
4. **One origin for Gerbers, drill and CPL.** `--use-drill-file-origin` on the Gerbers with
   the drill's default `--drill-origin absolute` puts the holes off the copper whenever the
   board has an aux origin (verified, see traps).
5. **Work in the background** (house rule, `engineering-project`). kicad-cli and headless
   scripts on copies only; no GUI, no clicks, no window that takes focus. Why: the user
   works on the same screen.
6. **Money, parts and fab options are the user's decisions.** Present each option with its
   price delta (finish, via fill or covering, layer count, build time, consigned vs sourced
   parts) and let the user choose. Record each decision with date and reason in the fab
   notes, so later sessions do not re-open or silently change it.
7. **The user places and pays the order.** You prepare files, form settings and the remark
   text. Never sign in, upload to a cart, or enter account or payment data. No
   distributor accounts or API keys either: KiCost's distributor pricing (its default
   without `--no_price`; there is no `--price` flag) needs the user's own API keys.
8. **Every price, stock level and fab capability carries its source and date**, and is
   rechecked at order time. Distributor prices change daily, parts databases are
   snapshots, and fab limits and fees come from web pages that change.
9. **Order tools are read-only on the board.** Scripts that write BOMs, price tables or
   part-number tables rewrite tracked files: commit them together with their cause, and
   `git add` only the paths you changed (other sessions keep uncommitted files in the tree).
10. **Leave files you did not create alone**, for example the user's own downloads in the
    datasheet folder. Never stage, revert or delete them.
11. **One agent, checkpoints per item.** A fan-out of seven price-lookup agents once burned
    about 1 M tokens in 9 minutes and stopped on the usage limit. Do lookups yourself and
    append each result to its file at once, so a restart skips what is done.
12. **Confidential designs stay on the machine.** Price lookups, parts-database queries on
    the web and datasheet fetches send the board's MPNs to public sites, and the order
    files are the design itself. For customer or embargoed work, check the project map
    before any web lookup and ask if it is silent; never put its fab, assembly or BOM
    files on a remote, hub, page or artifact (house rules: `engineering-project`).

## The order package, step by step

Each step ends with a gate. Write the results into the order notes as you go; the
templates are in the references.

### 0. Copy of the commit

```sh
SHA=$(git -C <repo> rev-parse --short HEAD)        # or the agreed final commit
C=<work>/fab_$SHA; mkdir -p "$C"
git -C <repo> archive "$SHA" | tar -x -C "$C"
B="$C/<path>/<board>.kicad_pcb"; SCH="$C/<path>/<board>.kicad_sch"
KC=kicad-cli        # or its full path where it is not on PATH (see "What your setup needs")
```

Gate: the copy has `.kicad_pro` and `.kicad_dru` next to the board; the hash is in the notes.
Pin the package to the commit and the board file's SHA-256, and build it twice: both builds
must give one hash. A board made by scripts earns a replay script that rebuilds it byte for
byte from its base commit with that commit's own project and rule files.

### 1. Board figures

`"$KC" pcb export stats --format json -o stats.json "$B"` gives outline size, min track
and drill, via and pad counts, component counts per side. It counts every footprint,
DNP included (`--exclude-footprints-without-pads` drops logos and the like). For joints
per part, use `"$KC" pcb export ipcd356 -o board.d356 "$B"`: count unique pins per refdes
(records 317 for through-hole, 327 for SMD; fiducials show net N/C and no pin). Gate: figures copied into the fab, assembly and cost notes with the commit hash.

### 2. Fab files and DRC

Commands, layer list, accepted-DRC list and the fab-notes template:
`references/fab-export.md`. In short: Gerbers with `--check-zones`, Excellon drill with
`--excellon-separate-th` and a map, DRC with `--refill-zones --severity-all --format json`,
all with one origin. Gate: DRC shows only the classes accepted in the notes, each with a
reason; the zip exists.

### 3. Stackup and impedance

Pick the fab's stackup id with the user, then size each controlled line with a field
solver for that stack, not from a table. Pick the template before the widths: more
layers at the same thickness thin the outer dielectric and change every width. Record stack id, target, geometry, solved value
bare and with mask, and the solver. Re-check in the fab's own calculator at order time.
`scripts/zsolve.py` solves outer-layer microstrip, CPWG and edge-coupled pairs. Method,
checks and the impedance request text: `references/stackup-impedance.md`. Gate: every
controlled net class has a solved geometry that matches the board's net-class widths.

### 4. Panel features

Rails, fiducials and tooling holes: either drawn on the board or "added by the fab" on the
order form. That is a user decision. Method and remark text:
`references/prefab-panel-bodge.md`; JLC's numbers: `pcb-fab-jlcpcb`. Gate: the decision and the
form settings are in the notes; parts near an edge are checked against the rail and the
separation method.

### 5. Assembly files

CPL and assembler BOM from the copy, with one converter that owns fitted / not-fitted.
`scripts/asm_export.py` does it from the netlist XML and the position CSV and checks its own
result. Formats, DNP traps, rotations, THT and paste rules: `references/assembly.md`.
Gate: BOM designators equal CPL designators; no not-fitted part in either; rotations
checked in the assembler's placement preview.

A key part the assembler may not get (supply, export class, consignment refused): add a
second assembly variant without it, with its own BOM, CPL and stencil (that part's paste
apertures removed, so its lands stay clean for placement later), and reconcile the
designators of all three in each variant.

### 6. Part numbers at the assembler

Match every MPN against the assembler's parts database. Record the assembler's number,
class, stock and price, and list what is not found (global sourcing or consigned).
For JLCPCB: `pcb-fab-jlcpcb` (LCSC numbers, `lcsc_match.py`). `references/assembly.md`. Gate: every fitted line has a number or a sourcing decision.

- Key ICs first: minimum order and packaging (tray-only), lead time, export class (ECCN)
  and whether the assembler takes the part on consignment. On one board a tray-only IC
  (348 pieces, 52 weeks, ECCN 3A991) became the schedule blocker of a five-board run.
- Stock equal to the placements is short: the assembler adds attrition. Flag the line
  and name an alternative (another reel size of the same part, a second source).
- An exact precision value missing from the catalogue or out of stock: re-pick the pair
  (a divider) from stocked values that keep the ratio on the same lands, then recompute
  each DC limit with tolerance and temperature drift.

### 7. BOM prices

Prices from public pages without API keys, one JSON per part group, merged into a price
table, totalled with KiCost through a local distributor. KiCost traps and the `Price`
field the hub reads: `references/bom-prices.md`. Gate: every MPN priced with source and
date; the KiCost total and the BOM summary agree.

### 8. Cost per board

Cost = parts (BOM total at the order quantity's breaks) + PCB (the fab's quote) + assembly
(the fab's fee list times the counts of step 1). Quote options on the fab's form without
signing in or uploading; if the form cannot be read, give the published "costs more"
conditions instead of a price and say so. Fee lines: `references/assembly.md#cost`. Gate:
each figure has source and date; every place that states the total is updated together.

### 9. Datasheets

With the user's OK for this project: manufacturer sites only, validated PDFs, a manifest
with URL, size and sha256, and the Datasheet field pointing to `${KIPRJMOD}/<ds folder>/<file>`.
Never script past a bot wall; the user saves those files. `references/datasheets.md`.
A CAD-hub publish of the board carries the PDFs (`engineering-3d/references/hub-publishing.md`).

### 10. Pre-fab check and bodge log

A dry run of the board against the fab's limits, the CPL rotation groups, a silkscreen
pass, and an "Actions for the order" list. Deliberately open connections go into a bodge
log. Templates: `references/prefab-panel-bodge.md`. Re-run on every commit you mean to order.

Before the first order of a new design, also a design-closure pass: each circuit item
closed with evidence and a disposition; what rests only on a model becomes a first-article
measurement (`references/prefab-panel-bodge.md` section e).

### 11. Hand-over

Report in the five parts of `engineering-project`: what is tested, how, results,
conclusions, ways to resolve. Give a verdict READY / NOT READY with the open items. The
user orders.

## Before you report "ready for fab"

- The package comes from a named commit that is the last board change or later.
- Fresh refilled DRC on that commit: only accepted classes, each with its reason.
- Gerbers, drill and CPL share one origin; the drill map overlays the copper.
- Stackup id, impedance geometries and the request text are in the notes and match the
  board's net classes; re-checked in the fab calculator (or listed as open).
- BOM and CPL carry the same designators; DNP, board-only, Exclude-from-BOM and test pads
  are out; no part is DNP only by text.
- Every fitted line has an assembler part number, stock for the quantity, or a sourcing
  decision; obsolete or out-of-stock parts are listed.
- A part that may not reach the assembler has a variant without it (BOM, CPL and stencil
  reconciled).
- New design: the design-closure items are closed or listed as first-article measurements.
- Prices and cost carry source and date; totals agree everywhere they appear.
- Open user decisions are listed, not taken.
- Optional cross-check: Konnect `validate_for_manufacturing` and `estimate_cost` (a
  heuristic, not a quote) on the final board, through `kicad-manufacture`.

## Traps

| Symptom | Cause | Fix |
|---|---|---|
| Drill holes offset from copper by a constant vector | Gerbers with `--use-drill-file-origin`, drill with default `--drill-origin absolute`; the board has an aux origin | Same origin everywhere: Gerbers `--use-drill-file-origin` + drill `--drill-origin plot` + pos `--use-drill-file-origin`, or none of them |
| Gerbers differ from a fresh fill, gaps near lines wrong | Saved zone fills older than the copper | `--check-zones` on Gerbers, `--refill-zones` on DRC |
| DRC on the copy shows odd clearances or none | Board copied without `.kicad_pro` / `.kicad_dru`: default rules | Extract the whole tree with `git archive` |
| A not-fitted part still in CPL or BOM | Marked DNP only by a field or value text; `--exclude-dnp` honours only the native DNP attribute | One converter reads both markings and fails on a text-only DNP; or set the attribute via `pcb-kicad` |
| DNP flag cannot be set | Konnect 0.13 cannot set DNP or Exclude-from-BOM | Ask the user to tick them in Eeschema, or mark by field and let the converter handle it |
| Positions in inches, odd format | `pcb export pos` defaults to `--format ascii --units in` | Always `--format csv --units mm --side both` |
| Assembler BOM has "C12-C14" | `sch export bom --group-by` compresses refs with the default `--ref-range-delimiter "-"` | Pass an empty delimiter; in PowerShell 5.1 write `'""'`, a bare `""` is dropped |
| Exclude-from-BOM parts missing from `sch export bom` / `python-bom` | Both always leave them out; `--include-excluded-from-bom` is deprecated, no effect | Use `sch export netlist --format kicadxml` when you need every symbol |
| Parts rotated wrong in the placement preview | The assembler's zero orientation differs from KiCad's for some package families | Check every group in the preview; apply corrections in the converter; JLC table in `pcb-fab-jlcpcb` |
| DRC count of exactly 199 for a class | The report was seen capped per violation type (setting not identified) | Read it as "at least 199"; fix and re-run |
| KiCost prices nothing | Its distributor APIs need the user's keys (no `--price` flag exists) | Local distributor fields `kicost:<dist>:pricing`, plus `--no_price` |
| KiCost total lower than the BOM | A field named `Variant` or `Version` acts as a variant filter; MPN split at `, ; \|` | Rename the field and escape the separators in a KiCost copy only |
| KiCost ignores KiCad's DNP flag | KiCost reads only its own `dnp` field | Inject `dnp` = 1 in the KiCost copy |
| KiCost quantity far too high | `-n/--board_qty` defaults to 100 | Always pass `-n <boards>` |
| A datasheet fetch returns a small HTML page saved as PDF | Bot wall (403 / 406 / reset) | Validate `%PDF-` and size; the user saves through the browser's Save dialog |

## What your setup needs

Record your own paths and versions in the project map or your personal `CLAUDE.md`. The
facts below were checked on Windows; on Linux the Windows paths do not apply, check with
`which kicad-cli kicost`.

| Need | Check |
|---|---|
| `kicad-cli` from KiCad 10 (flags here checked on 10.0.6). Windows: `C:\Program Files\KiCad\10.0\bin\kicad-cli.exe`, which may not be on PATH | `kicad-cli version` |
| KiCad's Python with pcbnew and numpy for headless probes. Windows: `python.exe` in the same `bin` folder; run it with `-I` | `<kicad python> -I -c "import pcbnew"` |
| A Python 3 with numpy for the scripts. On Windows `python` / `python3` can be Microsoft Store stubs; use the `py` launcher there | `python3 -c "import numpy"` |
| KiCost (v1.1.21 checked), for example as a uv tool (Windows: `%USERPROFILE%\.local\bin\kicost.exe`, source under `%APPDATA%\uv\tools\kicost\Lib\site-packages\kicost\`; `uv tool dir` prints the tools folder) | `kicost --version` |
| `openpyxl` to read the KiCost xlsx (optional: a zip + XML read of the xlsx works without it) | `python3 -c "import openpyxl"` |
| The assembler's parts database, if you match part numbers offline (the JLC cache is about 340 MB of SQLite; see `pcb-fab-jlcpcb`); never committed | its path in the project map |
| kicad-cli prints "Font 'Liberation Mono' not found; substituting" on stderr | harmless |

## Scripts

All take their inputs as arguments; none holds a project path. Run `--help` first.

| Script | What it does | Tested |
|---|---|---|
| `scripts/asm_export.py` | Netlist XML + position CSV -> assembler BOM and CPL (JLCPCB columns; rename them for another assembler), not-fitted list with reasons, self-checks, exit 1 on a failed check | end to end on a copy of a KiCad demo board (native DNP, Exclude from BOM, text DNP, rotation table); not yet against a real JLC upload |
| `scripts/zsolve.py` | Quasi-static 2D solver: microstrip, CPWG, edge-coupled pair on an outer layer, bare and with mask; `check` against Hammerstad-Jensen | run on an example stack; `--d 0.01` takes seconds, the default 0.005 about three minutes |

## References

| File | Read it when |
|---|---|
| `references/fab-export.md` | exporting Gerbers, drill, DRC; writing the fab notes and the accepted-DRC list |
| `references/stackup-impedance.md` | choosing a stack, sizing controlled lines, writing the impedance request |
| `references/assembly.md` | CPL and assembler BOM, DNP handling, rotations, THT and paste, part numbers, sourcing, cost per board |
| `references/bom-prices.md` | pricing the BOM without API keys, KiCost, the `Price` field |
| `references/datasheets.md` | fetching and registering datasheets |
| `references/prefab-panel-bodge.md` | rails, fiducials, tooling holes, the pre-fab check, the bodge-wire log |
