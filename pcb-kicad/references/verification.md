# Verification: DRC, ERC, parity, baselines

Every change ends with the same checks on a scratch copy. The checks do not ask "is the
board clean?" (a real board rarely is) but "did my change add anything outside the accepted
findings?".

## 1. The scratch copy

Copy into one folder: the board, `.kicad_pro`, `.kicad_dru`, every `.kicad_sch`,
`fp-lib-table`, `sym-lib-table`, and the project library folders the tables point to
(needed for the library checks). `scripts/kicad_scratch_drc.py` does it and refuses to run
inside the project folder.

Why a copy: kicad-cli writes a `.kicad_prl` (project-local settings) next to the board it
checks, `--save-board` rewrites the board, and a refill changes the stored fills.

## 2. Commands (kicad-cli 10.0.6, flags checked with `--help`)

```
kicad-cli pcb drc --refill-zones --schematic-parity --severity-all --format json -o drc.json <board>.kicad_pcb
kicad-cli sch erc --severity-all --format json -o erc.json <root>.kicad_sch
kicad-cli sch export netlist --format kicadxml -o netlist.xml <root>.kicad_sch
```

- `pcb drc` options: `--format json|report`, `--all-track-errors`, `--schematic-parity`,
  `--units`, `--severity-all|-error|-warning|-exclusions`, `--exit-code-violations`,
  `--refill-zones`, `--save-board` (only together with `--refill-zones`), `-D KEY=VALUE`.
- `sch erc` options: `--format json|report`, `--units`, `--severity-*`,
  `--exit-code-violations`, `-D`.
- A DRC with refill and parity on a small demo board took about 20 s.
- Without `--exit-code-violations` the exit code is 0 even with violations; read the JSON.

## 3. JSON shapes

DRC (`$schema` `https://schemas.kicad.org/drc.v1.json`), top-level keys: `coordinate_units`,
`date`, `ignored_checks` (`[{description, key}]`), `included_severities`, `kicad_version`,
`schematic_parity`, `source`, `unconnected_items`, `violations`.

Each violation and each unconnected item:
`{"type", "severity", "description", "items": [{"description", "pos": {"x", "y"}, "uuid"}]}`.
The net name sits in square brackets inside the item description, for example
`Pad 4 [GND] of J1 on F.Cu`.

ERC top-level keys: `coordinate_units`, `date`, `ignored_checks`, `included_severities`,
`kicad_version`, `sheets` (`[{path, uuid_path, violations: []}]`), `source`.

## 4. Report caps

KiCad lists at most 199 items of one violation type and 499 unconnected items in the
report. Counts of exactly 199 (`via_dangling`, `silk_overlap`, `silk_over_copper` seen) or
499 unconnected are caps: one board reported 199 dangling vias while pcbnew counted 1072.
For a real count use pcbnew on a refilled copy: `b.BuildConnectivity()` and count
unconnected pad clusters per net. `scripts/drc_compare.py` marks capped types.

## 5. The accepted baseline

Keep it in the project notes (for example `<project>/notes/pcb/drc_baseline.md` plus the
JSON it came from). For each accepted class write: type, count, the items or the footprints
involved, and why it is accepted (a fine-pitch part, a DNP bodge item, a library warning on
a stock footprint). Update it in the same commit as the change that moves it, and say so.

Compare like with like: a saved, refilled board gives the same DRC with and without
`--refill-zones`, but a stale fill does not. Refill both sides the same way.

## 6. Pass criteria and wording

A change passes when:

- no violation appears outside the accepted classes;
- no net gains unconnected items and the total does not rise;
- warning counts are unchanged, or each change is explained by the change;
- schematic parity is 0; ERC matches its baseline (usually 0 errors / 0 warnings);
- for a custom rule: the targeted items disappeared and nothing else changed.

Report it in this form: "0 errors outside the accepted classes; unconnected N -> M;
<plane net> 0; no net has more unconnected items; warning counts unchanged".

These criteria say a change broke nothing. They do not say the layout is good: a board can
pass them all and still fail a review against the data sheets' layout sections
(`references/routing.md` section 10). Nor do they read the circuit: a strap or mode pin
passes every check whatever it selects. On one card the clock chip's source-select strap
chose a reference input with nothing on it, so the card would not have started, and all
its checks were clean. Read each strap and mode pin against the data sheet's table in the
review.

## 7. Comparing two runs

`python3 scripts/drc_compare.py <before.json> <after.json> [--json out.json]` prints:

- counts per type and severity, before / after / delta, with capped types marked;
- new and gone violations, matched by type, description and item descriptions (positions
  are not part of the key, so a moved track does not look new);
- unconnected items as edges (net + both ends), so a tie where DRC names a different track
  for the same gap does not look like a change;
- unconnected count per net, with the nets that got worse.

Exit code 1 when something new appeared or a net got worse, else 0.

Known noise: `solder_mask_bridge` counts flipped between runs depending on how fills paired
near a fine-pitch part. Compare those per item, and accept a flip only when the items are
the same parts.

## 8. Schematic / board parity

- `--schematic-parity` in DRC is the quick check; it needs the sheets next to the board.
- An independent check: export the netlist (`--format kicadxml`), then compare every
  `(ref, pin) -> net` with the board's pads (`unconnected-*` net names are equivalent). Live
  variant through Konnect: `get_board_info` (source `ipc`), `get_component_list`,
  `get_component_pads` against the exported netlist.
- `lib_footprint_mismatch` items: check with a Konnect `update_footprints_from_library`
  dry run before touching anything.
- A board written by a generator (not by update-from-schematic) passes parity only with
  KiCad's own net names: a global label gives `NAME`, a local label on the root sheet gives
  `/NAME`, and a pad on a no-connect pin carries `unconnected-(<ref>-<pin name>-Pad<n>)`.
  Use global labels in a generated schematic and give the board's no-connect pads those
  names.

## 9. Zone checks

- After pours: refill, then check one fill polygon per plane where you expect one, and that
  voids hold no copper.
- Count pad clusters per plane net with pcbnew (zones filled): 1 means every pad reaches
  the plane. Count dangling vias on the plane net: target 0.
- Turn on the minimum connection width check (Board Setup, Constraints) at the fab's
  minimum track. A 90 um value exposed 23 narrow joins in pours and track ends that the
  clearance and width checks had passed.
- Gerbers or any fill-dependent export only after a refill (`pcb-fab`).
