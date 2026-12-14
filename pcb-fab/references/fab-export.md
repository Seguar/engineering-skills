# Fab files, DRC and the fab notes

Read this when you export Gerbers and drill files, run the order DRC, or write the fab
notes. All commands run on the copy `$B` from SKILL.md step 0, never on the live board.
Flags were checked against `kicad-cli` 10.0.6.

## Commands

```sh
KC=kicad-cli     # or its full path (SKILL.md, "What your setup needs")
F=<work>/fab_$SHA/fab; mkdir -p "$F"

# 1. Gerbers: refill zones before plotting, one origin (see "Origin" below)
"$KC" pcb export gerbers --check-zones \
  --layers F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,F.Paste,B.Paste,Edge.Cuts \
  --use-drill-file-origin --subtract-soldermask -o "$F/" "$B"

# 2. Drill: separate PTH / NPTH files and a drill map, same origin as the Gerbers
"$KC" pcb export drill --format excellon --excellon-separate-th --drill-origin plot \
  --generate-map --map-format gerberx2 -o "$F/" "$B"

# 3. DRC on the copy, zones refilled, every severity, JSON
"$KC" pcb drc --refill-zones --severity-all --format json -o "<work>/fab_$SHA/drc.json" "$B"   # outside fab/: not uploaded
```

- Adapt `--layers` to the layer count (a 2-layer board has no `In*.Cu`; a 6-layer board
  adds `In3.Cu,In4.Cu`). The Gerber export also writes a `-job.gbrjob`; send it along.
- `--excellon-separate-th` writes `<name>-PTH.drl` and `<name>-NPTH.drl`. Plated and
  non-plated holes are different process steps, and fabs want them apart.
- `--subtract-soldermask` removes silkscreen where the mask is open, so no ink lands on
  pads.
- Other useful flags: `--board-plot-params` (use the plot settings stored in the board),
  `--no-x2`, `--precision 5|6`, `--generate-report` and `--generate-tenting` on the drill
  export, `--exit-code-violations` and `--schematic-parity` on the DRC.
- Never pass `--save-board` to the DRC on anything but a throw-away copy: it writes the
  file it checks (and must be combined with `--refill-zones`).
- Zip the `fab/` folder as `<board>_<rev>_gerbers.zip` for the upload.

## Origin

KiCad has an absolute origin and an optional aux (drill/place) origin. The Gerber flag
`--use-drill-file-origin` plots relative to the aux origin; `pcb export drill` defaults to
`--drill-origin absolute`; `pcb export pos` uses absolute unless given
`--use-drill-file-origin`.

Verified on a demo board with an aux origin at (56.5, 134.5): the Gerber outline moved by
exactly that vector with `--use-drill-file-origin`, and the drill file moved only with
`--drill-origin plot`. Mixing them puts every hole off its pad by the aux-origin vector.
Open the Gerbers and the drill file together in a viewer, or compare the first
coordinates of `Edge.Cuts` and of the drill file, before you zip.

Rule: choose one origin for the whole package.

| Package | Gerbers | Drill | Position file |
|---|---|---|---|
| aux origin | `--use-drill-file-origin` | `--drill-origin plot` | `--use-drill-file-origin` |
| absolute | (no flag) | (default) | (default) |

A board without an aux origin gives the same result either way, which is why the mix can
pass unnoticed on one board and fail on the next. Check: `grep aux_axis_origin <board>.kicad_pcb`.

## DRC acceptance

- Run on the copy with `--refill-zones`. Parse `drc.json` and count violations per type.
- Every class that remains must be listed in the fab notes with its reason, for example a
  mask bridge the part's land pattern requires, a hole clearance the connector maker
  specifies, or the unconnected items that are deliberate bodge items. Anything not on
  the list blocks the order.
- The DRC report was seen capped per violation type; a count of exactly 199 means "at least 199".
- Unconnected items in the DRC must match the bodge-wire log one for one.

## Cross-check with Konnect (optional)

Konnect's manufacturing toolset has `validate_for_manufacturing` and `estimate_cost`. They
work on the board open in KiCad, over IPC. Use them only as a second opinion on the final
board; `estimate_cost` is a heuristic, not a quote. The `kicad-manufacture` skill
documents the calls.

## Fab-notes template

Keep one file in the order folder (for example `<project>/notes/pcb/order/fab_notes.md`).

```
# Fabrication notes (<fab>, <board> <rev>)
Figures from commit <sha> (`kicad-cli pcb export stats`).

## Order parameters
| item | value |
|---|---|
| Layers | <n> |
| Stackup | <fab stackup id> (see stackup.md), <thickness> finished |
| Size / outline | <w x h> mm, <single / panel>, outline notes |
| Copper | outer <oz>, inner <oz> |
| Surface finish | <finish> - reason (fine-pitch pads, flatness, cost; user decision <date>) |
| Impedance control | yes / no - classes in stackup.md |
| Vias | <tented / plugged / filled and capped> - user decision <date>, price delta |
| Vias in pads | filled and capped: inventory (pad, net, position, drill), flag any below the fab's via-in-pad minimum; open: which pads, how paste handles them |
| Min track / space | board value vs fab capability |
| Copper to edge | <mm> |
| Holes | PTH sizes and counts; NPTH; slots |
| Castellations, edge plating, gold fingers | none / details |
| Solder mask | sides, colour, special windows |
| Silkscreen | sides |
| Order number | fab option (remove / place) |
| Quantity | <n> PCBs, quote <date>: <price>, before shipping and tax |

## Files to send
Gerber zip (with job file), drill PTH / NPTH, drill map. The DRC report stays with these notes; it is not uploaded.

## Accepted DRC items (state at <sha>)
| type | count | where | reason |
```
