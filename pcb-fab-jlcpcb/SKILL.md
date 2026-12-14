---
name: pcb-fab-jlcpcb
description: >-
  JLCPCB specifics for any board ordered there. Load it next to pcb-fab, which holds the
  fab-independent method. Covers the JLC file formats (Gerber zip, CPL columns
  Designator / Mid X / Mid Y / Layer / Rotation, BOM with LCSC Part #), Economic vs
  Standard PCBA, rotation corrections and placement confirmation,
  edge rails, fiducials and tooling holes, PCB capabilities (track, space, via, drill,
  mask, silk, outline, panel, castellation), reading the order form without signing in,
  via covering and finish options, the JLC impedance calculator and stackup ids, LCSC
  part numbers from the kicad-jlcpcb-tools parts database (lcsc_match.py), library
  classes Basic / Preferred / Extended, and the PCBA fee lines. Use it whenever a task
  mentions JLC, JLCPCB, LCSC, a C-number, PCBA at JLC, Economic or Standard PCBA, the JLC
  quote or calculator, JLC capabilities, or "make the JLC files".
---

# pcb-fab-jlcpcb: ordering at JLCPCB

This skill holds only what is JLC-specific. The method (copy of the commit, refill,
Gerbers, drill origin, DRC, stackup sizing, the one-converter rule for DNP, prices, cost,
datasheets, pre-fab check) is in `pcb-fab`; load both. Every rule of `pcb-fab`
applies here too, above all: the user places and pays the order, chooses options that cost
money, and confidential designs never go to a public lookup.

Everything below is a snapshot of JLC's pages and quotes. Fab limits, form behaviour and
fees change: **re-read the JLC page at order time** and correct the numbers in the
project's order notes, not from memory.

## Files JLC takes

| File | Columns / content |
|---|---|
| Gerber zip | copper, mask, silk, paste, Edge.Cuts, job file; drill PTH / NPTH Excellon in the same zip |
| CPL | `Designator, Mid X, Mid Y, Layer, Rotation` (rename KiCad's `Ref, PosX, PosY, Side, Rot`); Layer values `Top` / `Bottom` (JLC help page) |
| BOM | `Comment, Designator, Footprint` are required (JLC help page); add `LCSC Part #` so JLC does not have to match parts. One row per part type; several designators in one cell, comma-separated (as the community tools write it; JLC's page shows only single designators, so check the upload preview). JLC upper-cases designators. CSV, XLS or XLSX |

`pcb-fab/scripts/asm_export.py` writes both assembly files in this form (`bom_jlc.csv`,
`cpl_jlc.csv`) and takes the LCSC table from `scripts/lcsc_match.py` here (`--lcsc`).

## Assembly service

- **Economic PCBA assembles one side only.** A board with SMD parts on both sides needs
  **Standard PCBA**.
- With Standard PCBA every part type pays the feeder-loading fee; the Basic / Extended
  library class then does not change the cost.
- A handling fee applies only when JLC also offers Economic PCBA for the order.
- "Confirm Parts Placement" is a paid option: JLC shows the placement for approval.
  Recommend it whenever any rotation correction was guessed.
- JLC charges its own component prices (LCSC price plus attrition) for the parts it
  sources; they can be well above distributor prices for specialty parts. Global
  Sourcing and consigned parts are the alternatives; the user decides.
- Consigned parts: send the placements plus spares for feeder loss (35 for 25 placements
  on one order) and get JLC's confirmation of feeder quantity and packaging before you
  ship. An export-classified part (ECCN) is not accepted automatically: ask first and
  read JLC's consignment terms page.
- Stock equal to the placements is short once JLC adds attrition (seen: 10 in stock for
  10 placements); pick another reel size or a second source.
- Fee lines (read the current rates on JLC's price page): setup (per side), stencil, SMT
  per joint, manual (THT) per joint, hand-soldering labour per order, feeder loading per
  part type, X-ray per component, fixture, packing; options such as placement
  confirmation. Feeder loading per part type is often the largest; merging near-identical
  passives removes one fee per type (propose it, the user decides).

### Rotations

JLC's package zero differs from KiCad's for several families. Community correction tables
(kicad-jlcpcb-tools) typically add 180 deg for the SOT-23 / SOT-89 / SOT-223 families and
270 deg for the SOIC / TSSOP / MSOP / QFN / DFN / SON families. These are rules of thumb:
check every group in JLC's placement preview (pin 1, cathode, polarity mark) and put the
corrections into the converter's `--rot` table, never into the board.

## Rails, fiducials, tooling holes (JLC help centre)

- Edge rails and fiducials are required for Standard PCB Assembly.
- Form: PCBA "Edge Rails/Fiducials" = "Added by JLCPCB" or "Added by Customer"; "Tooling
  Holes" likewise. With "Added by Customer" but no rails / fiducials in the files, JLC
  adds them by default.
- Rails at least 5 mm wide. Fiducials: 3 to 4 markers, 1 mm bare-copper pad, 2 mm mask
  opening, at least 3.35 mm from the edge including the keep-out (on rails 3.85 mm from
  the panel edge). Tooling holes 2 mm on the rails. The capabilities page says the same:
  "use 5 mm tooling edges, 2 mm tooling holes, and 1 mm fiducials centered at 3.85 mm
  from the panel edges".
- No separate fee for rails added by JLC; the panel area grows. Assembled boards ship
  with rails attached unless removal is requested; removal is a post-processing fee that
  JLC states only in the quote.
- Source: JLC help article "how to add edge rails fiducials for pcb assembly order".
  Drawing them yourself vs "added by JLC" is the user's decision
  (`pcb-fab/references/prefab-panel-bodge.md`).

## Capabilities

Track and space, vias, drills, slots, clearances, mask, silk, outline, panels,
castellation, plated edges, thickness, copper, BGA and via in pad: the table in
`references/capabilities.md` (saved page). A board value between JLC's
absolute minimum and its recommended value is a decision for the user (price, yield),
not a silent pass.

## Order form (live quotes)

- Read the quote on `cart.jlcpcb.com/quote` without signing in, uploading or adding to the
  cart. Record each option's fee lines (engineering, finish, material, board, build
  time), "before shipping and coupons", with the date.
- Via covering: on 6+ layers "Epoxy Filled & Capped" was pre-selected at $0.00 with
  Tented / Plugged greyed out; the capabilities page calls filled and capped "the default
  for 6-layer and above". On 4 layers the covering is a choice, and filled vias quoted
  dearer than tented ones: give the user the delta. Via-in-pad takes that choice away, so
  cutting such a board from 6 to 4 layers can raise the price: in one quote 5 boards
  before shipping cost $45.20 on 6 layers and $59.01 on 4 with filled vias ($76.33 with
  1 oz inner copper); the gain was the build time, 3-4 days against 7-8.
- Edge-connector cards (M.2 and the like): the calculator refused the finger bevel on a
  30 x 52 mm single card. Quote a one-card panel with rails (50 x 52 mm there)
  and get JLC's written OK for rails, hard-gold fingers, bevel and finished finger
  thickness before the order. Check that the finger edge stays clear of rails and tabs.
- Small vias: the form noted an extra charge when the via hole is below 0.3 with a
  diameter of 0.4 or less; on multilayer a 0.2 hole was free with a diameter of 0.45 or
  more.
- Finish: sources disagree (one note said free ENIG only from 6 layers; a later quote
  showed ENIG as a separate fee line on a multilayer board). Never state a finish price from
  memory; read the form.
- Faster build times are surcharged options on the form.
- Via in pad on fine-pitch parts needs epoxy-filled and plated-over vias where a via
  meets a solder land; ordinary tenting is not a substitute. The cheaper alternative,
  when the user picks tented vias, is open in-pad vias with windowpane paste
  (`pcb-fab/references/assembly.md`).
- Via in pad limits (JLC's POFV guide): a mechanical drill of at least
  0.15 mm and a pad of at least drill + 0.15 mm. A 0.10 mm filled through hole, or a via
  in a ball pad smaller than that rule allows (a 0.23 mm BGA pad fails it at any
  mechanical drill), is not covered: get JLC's written OK before the order and list
  those vias in the fab notes.
- "Remove order number" is a paid option; otherwise JLC prints its order number on the
  silk. A text "JLCJLCJLCJLC" placed in a free silk area tells JLC where to put it.

## Stackup and impedance calculator

- JLC stackup ids start with `JLC`, then layer count, thickness code and a suffix. Copy
  the chosen stack's page (dielectrics, er, copper) into the order notes with the date.
- Impedance control is offered from 4 layers; tolerance +-10 % (+-5 % on request).
- The static stackup page lists 4 and 6 layers only (4 layers at 0.8 to 2.0 mm, 6 layers
  at 1.2 to 2.0 mm) and leaves out the thin multilayer templates. The calculator's public
  template list has them, no account needed.
  POST JSON to `https://jlcpcb.com/api/jlcTools/impedance/selectPageImpedanceDefaultTemplate`
  with `pageNum`, `pageSize`, `plateLayerNumber` (layers), `plateThickness` (mm),
  `cuprumThickness` (outer oz), `innerCopperThickness` (inner oz), `boardType=1` (rigid)
  and `usePurpose=1`. The rows in `body.list` carry the stack id (`appointName`), a label
  with the finished thickness (`receptionDisplayName`) and the layers (`basicDataList`:
  `materialType` 0 prepreg, 1 copper foil, 2 core with copper on both sides; fields
  `dielectricThick`, `dielectricConstant`, `topConductorThick`, `botConductorThick`).
  Save the reply, with its date, in the project. Example: 8 layers at 0.8 mm gave
  JLC08081H-1080, -1080A, -1080B and -1080C, finished 0.76, 0.85, 0.80 and 0.79 mm
  (each ±0.10).
- Thin multilayer templates have a thin outer dielectric. On those 8-layer 0.8 mm ones it
  is about 0.078 mm, against 0.119 mm on the 6-layer 0.8 mm stack, so an outer 50 Ω line
  narrows from 0.20 mm to about 0.115 mm. Choose the template before you fix the widths
  (`pcb-fab/references/stackup-impedance.md`).
- JLC's calculator models a trapezoid trace (top = bottom minus an etch increment) and a
  conformal mask with separate thicknesses over substrate, over trace and between traces;
  inputs are in mil. Size the lines with `pcb-fab/scripts/zsolve.py` first, then re-check
  every controlled geometry in JLC's calculator at order time, for the chosen stack id,
  outer layer coated (`pcb-fab/references/stackup-impedance.md`).

## LCSC part numbers

The JLC part number is the LCSC number (`C` + digits). Library classes: Basic, Preferred,
Extended.

1. Get the parts database. Konnect `download_jlcpcb_database` fetches the
   kicad-jlcpcb-tools SQLite cache (about 340 MB; do not commit it). Table `components`,
   columns `LCSC, MFR_Part, Package, Manufacturer, Library_Type, Price, Stock,
   Description`. Konnect's `search_jlcpcb_parts` reads only its default path, so query a
   file elsewhere directly.
2. Run `python3 scripts/lcsc_match.py --db <parts>.sqlite --bom <purchase BOM>.csv --out <order>/lcsc_parts.csv`
   (`py -3` on Windows). It opens the database read-only (`file:...?mode=ro`) and matches in this order: the
   C-number already in the BOM, exact manufacturer part (case-insensitive), then the
   part with its packaging suffix dropped (`#PBF`, `-TR`, `/TR`, reel letters). A stem
   match is flagged: check it is the same part.
3. Record per MPN: LCSC number, library class, stock against need x boards, JLC unit
   price, package, how it matched, and the database date.
4. Not in the database, out of stock, obsolete: list them with another source and its
   stock, and give the user the choice (global sourcing, consign, change the MPN through
   `pcb-kicad`).

Other ways seen to search JLC parts: Konnect `search_jlcpcb_parts` /
`suggest_jlcpcb_alternatives`, and an undocumented JSON endpoint behind the website's
part search (may change without notice; keep any use read-only, slow and cached). LCSC
product pages (`lcsc.com/product-detail/C<nr>.html`) also serve as a public price source
(`pcb-fab/references/bom-prices.md`). For a confidential design, no web lookup without
checking the project map first.

## Traps

| Symptom | Cause | Fix |
|---|---|---|
| Parts rotated wrong in JLC's placement preview | JLC's zero orientation differs from KiCad's for some package families | Correction table in the converter (`--rot`); check every group in the preview; buy placement confirmation when a correction was guessed |
| Konnect parts search misses a downloaded database | `search_jlcpcb_parts` reads only its default path | Query the SQLite file with `scripts/lcsc_match.py` |
| Both-side SMD board quoted as Economic PCBA | Economic assembles one side only | Standard PCBA |
| JLC's part prices far above the BOM total | JLC charges LCSC price plus attrition for parts it sources | Compare with distributor prices; offer consigning the expensive parts |
| Calculator rejects the gold-finger bevel | Small single-card outline (seen at 30 x 52 mm) | Quote a one-card panel with rails; get JLC's written OK for bevel, hard gold and finger thickness |
| JLC order number printed across the silk | Default unless "Remove order number" is paid for | Place "JLCJLCJLCJLC" in a free silk area, or the paid option (user decides) |

## Scripts

| Script | What it does | Tested |
|---|---|---|
| `scripts/lcsc_match.py` | BOM CSV (mpn, qty, optional C-number) + JLC parts SQLite -> LCSC number, class, stock, price per MPN | on a small synthetic database with the cache's table layout; not run on the real cache from here |

## References

| File | Read it when |
|---|---|
| `references/capabilities.md` | checking any board value against JLC's PCB limits |
