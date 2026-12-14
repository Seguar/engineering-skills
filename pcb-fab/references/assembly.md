# Assembly files, part numbers, sourcing and cost

Read this when you build the CPL (pick and place) and the assembler BOM, match part
numbers at the assembler, plan THT and paste, or compute the cost per board. JLCPCB
column names, rotations, fees and LCSC numbers are in the `pcb-fab-jlcpcb` skill.

## Who assembles

Ask first. The answer changes the package:

| Route | Needs |
|---|---|
| Fab assembles (PCBA) | CPL, assembler BOM with the fab's part numbers, rotations checked, sourcing per line, assembly cost |
| Bare boards + stencil, assembled by the user | fab files and a stencil order; a purchase BOM; no CPL, no fab part numbers |

For PCBA, also ask which parts are on hand or will be consigned. They are not bought;
keep them in the BOM with their price marked "for reference only".

## Fitted or not fitted: one converter owns it

A part can be "not fitted" in several ways, and the KiCad exports see only some of them:

| Marking | `pcb export pos --exclude-dnp` | `sch export bom` / `python-bom` | netlist XML (`sch export netlist --format kicadxml`) |
|---|---|---|---|
| Native DNP attribute | removed | kept, flagged (`DNP` column / `<property name="dnp"/>`) | `<property name="dnp"/>` (no value) |
| Native Exclude from BOM | kept if the footprint is in the position file (fiducials were; holes, jumpers, test pads with their own exclusion were not) | always left out | `<property name="exclude_from_bom"/>` |
| Text only (a field `DNP`, or "DNP" in the value) | kept | kept, unflagged | an ordinary field, e.g. `<property name="DNP" value="DNP"/>` |
| Board-only footprint (no symbol) | kept | absent | absent |

Konnect 0.13 cannot set the native DNP or Exclude-from-BOM attributes, so projects end up
with text-only markings. This happened independently in two projects. Therefore:

- Build the BOM and CPL with **one converter** that reads the netlist XML (every symbol)
  and the position CSV (every footprint), and decides fitted / not fitted in one place.
  `scripts/asm_export.py` does this.
- Match the native flag by its exact lowercase name `dnp`; a user field named `DNP` is a
  different property.
- Treat a value or field that says "DNP" without a clear marking as an **error**, not a
  silent pass: it is a marking mistake to fix through `pcb-kicad`.
- Leave out board-only footprints (mounting holes, test pads, fiducials, solder jumpers):
  they are on the board but not in the netlist, or carry no part to buy.
- Self-checks before you hand the files over (the script exits 1 on any failure):
  no not-fitted ref in BOM or CPL; BOM refs equal CPL refs; every fitted part has a
  footprint on the board; no duplicate ref in the position file. Review the board-only
  footprints it lists (in the position file, not in the netlist) by hand.
- Write the input hashes and a scope line into the check report. Label an export that
  is not the release ("engineering export, not a fabrication or assembly release") so
  nobody uploads a draft.

### Running the converter

```sh
KC=kicad-cli     # or its full path (SKILL.md, "What your setup needs")
A=<work>/fab_$SHA/asm; mkdir -p "$A"
"$KC" sch export netlist --format kicadxml -o "$A/netlist.xml" "$SCH"
"$KC" pcb export pos --format csv --units mm --side both -o "$A/pos.csv" "$B"
python3 scripts/asm_export.py --netlist "$A/netlist.xml" --pos "$A/pos.csv" \
   --out "$A" [--lcsc <part-number table>.csv] [--rot <rotation corrections>.csv]
```

- Do not pass `--exclude-dnp` to the position export here; the converter needs every
  footprint to check the markings.
- Use the same origin flag as the Gerbers (see `fab-export.md`): add
  `--use-drill-file-origin` to the pos export when the Gerbers use it.
- Outputs: `bom_jlc.csv`, `cpl_jlc.csv`, `bom_lines.csv` (purchase view with MPN and
  maker), `not_fitted.csv` (ref, reason, footprint on board), `check.json` (input hashes,
  counts, checks, warnings). Exit 1 when a check fails; a fitted line without an LCSC
  number fails unless `--allow-missing-lcsc`.
- Options: `--mpn-fields`, `--manf-fields`, `--lcsc-fields` (field names to look in, first
  hit wins), `--lcsc` (a table with columns `mpn,lcsc`, such as the output of
  `pcb-fab-jlcpcb/scripts/lcsc_match.py`), `--rot` (CSV `pattern,delta[,side]`: regex on the footprint
  name, degrees added), `--feature-prefix` (footprint library prefixes to leave out).
- A text field `DNP` makes a part not fitted with a warning; a value that says DNP / DNF
  without any marking fails the run.

## Rotations and polarity

- The assembler's zero orientation differs from KiCad's for several package families.
  Group the polarized parts by package with their KiCad rotation and side, and check
  each group in the assembler's placement preview. Put the corrections into a table the
  converter applies (`--rot`), never into the board.
- Polarized parts to check every time: ICs (pin 1), diodes, tantalum and polymer
  capacitors, transformers and other multi-pin magnetics (pin 1 mark), and every footprint from the
  project's own library.
- Buy the assembler's placement-confirmation option where offered (JLCPCB: "Confirm Parts
  Placement").

## THT, paste, X-ray

- THT parts are hand soldered at the assembler (per-joint fee) or by the user. A THT
  part on the bottom has its legs through to the top; it goes in after both reflow
  passes. Parts that overhang an edge go in last.
- Pads with open vias in them (the result of a "tented vias" decision): use windowpane
  paste (reduced, segmented, about 50-70 % coverage) to limit wicking and voids. Where a
  footprint already has paste segments, keep them, and check the stencil preview.
- Tiny lands from a maker's stencil drawing: ask the assembler to keep the apertures as
  drawn (no automatic expansion, no merging of pads).
- Leadless and exposed-pad parts (QFN, DFN, SON, LGA, EP packages, BGA) get X-rayed; list
  them, the count drives a per-component fee.
- Counts per side (parts, SMD joints, THT parts, THT joints) come from `pcb export stats`
  and `pcb export ipcd356` (unique pins per refdes); subtract the not-fitted parts.

## Part numbers at the assembler

1. Get the assembler's parts database or search, with its date.
2. Match every MPN: a number already in the BOM first, then the exact manufacturer part,
   then the part without its packaging suffix (`#PBF`, `-TR`, reel letters), flagged for
   a check.
3. Record per MPN: the assembler's number, library class, stock against need x boards,
   unit price, package, how it matched, and the database date.
4. Not in the database, out of stock, obsolete: list them with another source and its
   stock, and give the user the choice (global sourcing, consign, change the MPN through
   `pcb-kicad`). The user decides part choices.

For JLCPCB (LCSC numbers, the kicad-jlcpcb-tools cache, `lcsc_match.py`): `pcb-fab-jlcpcb`.

## Cost

Cost per board = parts + PCB + assembly, each with source and date.

- **Parts:** the BOM total at the price breaks for the order quantity
  (`bom-prices.md`). Note that the assembler charges its own component prices (for JLC:
  the LCSC price plus attrition) for parts it sources; compare them with the distributor
  prices. Consigning the expensive specialty parts can save a lot.
- **PCB:** the fab's quote for the options in the fab notes. Read it on the fab's form
  without signing in or uploading; record each option's fee line and the date, "before
  shipping and tax". If the form cannot be read, state the published "costs more"
  conditions instead of a number, and say that no quote was obtained.
- **Assembly:** the assembler's fee list times the counts. Fee lines at JLCPCB: setup
  (per side), stencil, SMT per joint, manual (THT) per joint, hand-soldering labour per
  order, feeder loading per part type, X-ray per component, fixture, packing; options
  such as placement confirmation (`pcb-fab-jlcpcb`). Read the current rates on the fab's price page.
- Feeder loading per part type is often the largest assembly fee. Merging near-identical
  passives (same value and rating, different MPN) removes one fee per type; propose it,
  the user decides.

Cost-note template:

```
# Cost per board (<n> assembled boards, <m> PCBs)
| item | basis (source, date) | <n> boards | per board |
| Parts | BOM total at the <n>-board breaks | | |
| PCB | <fab> quote <date>, options | | |
| Assembly | breakdown below | | |
| Total | | | |

## Assembly breakdown
| fee | rate (price list <date>) | quantity | amount |

Options not counted: ...
Notes: what moves the total (feeder types, consigned parts, assembler vs distributor prices)
```

When a total changes, update every place that states it together (cost note, order
README, any CAD hub or page title that quotes it).

## Assembly-notes template

```
# Assembly notes (<assembler> <service>, <board>)
Figures from commit <sha>. Part numbers from <table> (database <date>).
## Service and sides          (service and why; parts / joints per side table)
## Not loaded                 (DNP groups, board-only footprints)
## X-ray parts
## Through-hole parts         (list, side, soldering order)
## Stencil and paste          (windowpane pads, apertures kept as drawn)
## Orientation and polarity   (groups to check in the preview)
## Sourcing                   (MPN, maker, per board, for n boards, assembler stock, other source)
## Open MPN fixes
```
