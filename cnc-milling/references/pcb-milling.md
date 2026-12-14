# Milled PCBs: design, export, operations, coupons

Depth for `SKILL.md`. Numbers are for a small spindle (150 W, up to 13000 RPM) unless a
row says otherwise. "Proven" means cut and checked on a machine under the conditions
given; everything else is a starting point.

## 1. Design rules that make a board millable

Set these in KiCad before routing (custom rules: `pcb-kicad`).

- **The isolation tool sets the minimum gap.** Kerf table and formula: `SKILL.md`.
- **A single-pass gap is exactly one kerf.** It cannot be drawn narrower. A wider gap
  needs a second, offset pass; its accuracy is the machine's positioning, which the
  offset block of a coupon measures.
- **Coplanar or coupled-line gaps:** draw the gap equal to a tool that cuts it in one
  pass (a V-bit's kerf at the planned depth, or a flat 0.2-0.8 mm tool) and recompute the
  line width for that gap. Prefer a flat tool on RF boards: its width does not depend on
  depth.
- **Copper left is narrower than drawn** by what the tool removes, and the edge slopes
  (wider cut at the top of the copper). Use the measured removal for impedance widths.
- **Ground pour everywhere.** Only the gaps are milled, and the job takes minutes instead
  of hours. Without a pour, remove only a band of fixed width round the copper.
- **Holes are not plated.** Vias need a rivet or a soldered wire: few, 0.6 mm or larger.
  Through-hole parts are soldered from the copper side of a single-sided board.
- **Hand-soldering pads:** a 1.7 mm land on a 1.0 mm hole worked for a pin header. A
  drill larger than the land destroys the ring; mill the hole with a small end mill if
  the right drill is missing.
- **Keep solder mask between closely spaced lands** of an edge connector: it stops a
  ground prong bridging to the signal land. Do not clear mask across the whole footprint.
- **Labels in copper** need the same gap rules as tracks; a label stroke close to a pad
  merges with it.
- **Finest pitch for filters and antennas:** cut a coupon (section 6) and design from it.

## 2. KiCad to closed regions

Why not the plain plots:

| Problem | Cause |
|---|---|
| The CAM refuses the file | a KiCad plot is open graphics: the outline is loose segments, tracks are strokes |
| A 2D contour leaves copper in the gap | a contour traces a boundary; it does not sweep the area between two copper shapes |
| A pocket mills the pads off | regions with holes rely on clear polarity (`%LPC%`), which a CAM may ignore |

The recipe that works:

1. Copy the board (with `.kicad_pro` and `.kicad_dru`) to a temporary folder. pcbnew and
   kicad-cli write lock and `.kicad_prl` files beside the board they open.
2. Build the geometry model: board outline minus copper (tracks, pads, zone fills,
   copper graphics) gives "copper to remove". Keep the copper as a reference layer that
   is never cut.
3. Write the removal as closed dark G36 / G37 regions **without holes**: abutting strips,
   cut through the holes rather than at their edges. A CAM that welds shapes rebuilds the
   rings; one that does not still mills the right area.
4. One frame for every file: lower-left corner of the outline box at 0,0, X right, Y up,
   millimetres. Bottom-side files mirrored left-right (x' = W - x) with their own outline,
   cutouts and drill.
5. Split by reach: a big roughing tool takes the open areas when it reaches enough of
   them (for example 2 mm when it reaches a quarter of the area); the fine tool gets the
   rest with half its diameter of overlap. The fine tool is the widest one that fits the
   smallest gap with 0.05 mm to spare.
6. Read every written file back and compare it with the model (area, islands, pads).
   Render a picture of the cam layers (copper, rough, fine in different colours).
7. Write a report: board size, smallest gap and where, hole table with the drill for each
   size, which tools fit, how much of the area each tool reaches, time estimate,
   warnings.

Reach table method: for each candidate diameter, erode the removal region by half the
diameter and grow it back; the area left is what the tool reaches. A tool falls off a
cliff when it cannot enter a channel (a 1 mm tool on 2.54 mm header pads with 1.7 mm
lands reaches about half of a board that a 0.8 mm tool clears almost fully).

| File | CAM operation |
|---|---|
| copper to remove (one tool) | 2D pocket |
| copper to remove, rough / fine | 2D pocket each, rough first |
| copper that stays | reference only |
| mask openings | 2D pocket with the mask removal tool |
| drill (holes with a matching drill) | 2D drilling |
| cutouts (slots, big holes, inner cuts) | 2D contour, inside |
| outline (one closed shape) | 2D contour, outside, tabs |

At the first import of a new converter's files, check that each layer arrives as closed
shapes and that the pocket preview leaves every pad standing.

## 3. Operations, FR4

Before the first operation: stock size and thickness in CAM equal to the blank; XY zero
on the lower-left corner; levelling as in `levelling-probing.md`. In every operation:
lead-in / lead-out ramp height 0, retract 1-2 mm instead of 15 when nothing stands above
the board, plunge faster than the CAM default.

| # | Operation | Tool | RPM | Feed / plunge (mm/min) | Depth |
|---|---|---|---|---|---|
| 1 | Pocket, rough | corn bit 2 mm, or the largest worth it | 13000 | 500 / 250 | 0.05-0.08 |
| 2 | Pocket, fine | widest tool that fits the smallest gap | 13000 | V-bit 10 deg x 0.1: 400 / 300 (proven on 35 um); V-bit 30 deg x 0.2: 400 / 100; corn 0.6-0.8: 300 / 150; flat 0.3: 110 / 25 | from copper weight |
| 3 | UV mask on, cure, then pocket | mask removal tool | 6000 | 400 / 200 | light contact, several passes |
| 4 | Drilling | carbide below 0.5 mm, TiN-coated above | 13000 | plunge 150 (to 0.4 mm), 250 (to 0.8), 350 (to 1.5), 400 | board + 0.2 |
| 5 | Contour inside | corn 0.8-1.0 | 13000 | 300-400 / 150-200 | 0.2-0.3 per pass, board + 0.1 |
| 6 | Contour outside, 4 tabs | corn or flat 2 mm or larger | 13000 | 500 / 250 | 0.4 per pass, board + 0.1 |

- **Step-over** with a V-bit in a pocket: about 60 % of its kerf (0.065 mm for the 10 deg
  bit at 0.05 mm).
- **Mask** goes between copper and drilling, so the holes do not fill with mask. The mask
  removal tool is spring-loaded: no side load, never for a contour.
- **Holes:** a hole above the largest drill, or with no drill within 0.1 mm, is milled as
  a cutout. 0.1-0.3 mm drills: plunge 60-100 mm/min, full depth in one go, only in FR4 or
  RO4000 (starting points). Carbide micro-drills snap on any side load: levelled board,
  spoilboard under it, no peck retract above the copper. Check that a micro-drill box has
  a shank the collet takes.
- **Outline:** last, outside the line, with tabs (about 2 mm wide, 0.5 mm high). On a
  convex outline cut from outside a bigger tool is strictly better: fewer step-downs,
  less breakage, a squarer edge.
- **Time:** whole boards cleared with only a 0.1 mm V-bit took 2.5-4 hours; a pour plus a
  rough / fine split is meant to cut that. Try the split on a small board first.
- **After milling:** deburr lightly (fine abrasive on a flat block, wet), clean, tin soon.

## 4. Double-sided

1. Add four alignment-pin holes beside the board, outside its left and right edges by
   4 mm plus half a pin, symmetric about the vertical centre line so they land on
   themselves after the flip.
2. Top side: drill the pin holes through the blank into the spoilboard first, then the
   top copper and the drilling, not the outline.
3. Flip the blank left-right onto the pins. The mirrored bottom files import in the same
   frame.
4. Level again, cut the bottom copper, then the bottom cutouts and the outline.

Measure the dowel pins and size the holes to them. This sequence follows a double-sided
board another owner of the same machine verified with four dowels and 5 x 5 levelling.

## 5. Rogers and PTFE laminates

| | RO4003C / RO4350B | RO3003, RT/duroid 5880 and other PTFE |
|---|---|---|
| Behaves like | hard FR4, more abrasive | soft plastic: smears, burrs, stretches |
| Isolation tool | as FR4; a flat tool for RF gaps | flat micro end mill; a V-bit raises a burr |
| Isolation numbers | FR4 at 80 % feed | 13000 RPM, 80 % of the FR4 feed, depth 0.04-0.06 |
| Routing and outline | corn bit, FR4 at 80 % feed | bright single-flute end mill, not a corn bit (it clogs): 2 mm at 9000 RPM, 400 / 150, 0.5 per pass |
| Drilling | 13000 RPM, FR4 plunge | 13000 RPM up to 1.8 mm, then slower (75 m/min); plunge about 0.03 mm per rev |
| Tool life | a few boards per small tool | a new sharp tool for each board that matters |
| Hold-down | vacuum bed or tape | vacuum bed; thin PTFE needs full support and peels badly off strong tape |
| Deburr | light abrasive pad | by hand, very light; scrubbing distorts the board |
| Health | ceramic and glass dust: no air blast | static swarf: wash hands, never burn it or smoke near it |

**Depth is an RF parameter.** Every 0.01 mm cut into the dielectric beside a line lowers
its effective permittivity. A published study on 1.52 mm RO4003C traced an upward shift
of a milled filter to about 0.08 mm of over-milling. On RF boards: level carefully, cut
copper thickness plus 0.03-0.05 mm and no more, prefer a flat tool. Most Rogers stock is
17 or 35 um copper. Copper bonds differently on RO4000 and PTFE than on FR4: cut a coupon
on an offcut before trusting a fine rule there.

## 6. Coupons in detail

Write coupons as raw G-code: one pass along a centreline per groove at an exact depth.
The CAM may refuse to route a gap that equals the tool width, and its pocket logic hides
what the bit does.

| Coupon | Blocks | Answers |
|---|---|---|
| Bit test (one half per bit, one levelling) | depth row (3 x 6 mm islands split by one groove, 0.02-0.10 mm), combs (11 fingers, gap one kerf, pitch 0.15-0.35 mm), dog-bones (1.6 mm pads, 7 mm line, span 0.16-0.60 mm), offset double passes (0-0.10 mm), deep grooves (0.15-0.50 mm in 0.1 mm passes, cut last), ticks 20.000 mm apart | real tip and angle, isolating depth, densest pitch, finest line, two-pass gap accuracy |
| Copper ladder | 2 x 2 mm pads in closed square grooves at 0.010-0.050 mm, two columns in opposite depth order | copper top and bottom, so its thickness; whether depth holds across the board |
| Fine-line islands | long lines (for example 12 legs x 6 mm) anchored only at two pads, a line-width ladder, gap one kerf | whether real traces survive (strokes overstate it) |
| Design rule board | finest trace and gap that survive on this laminate | the numbers for the board's rules, once per laminate type |

Reading:

- Calibrate the microscope on the ticks. Measure the narrowest of three points on a line.
- Meter: islands and combs must read open, lines must connect. Measure as cut and after
  a wet deburr; keep the deburred value, put the as-cut one in a note when it differs.
- A rule counts only if every coarser cell passed too.
- Two columns in opposite depth order show a depth offset between two places under one
  map: trust only the depths where the columns agree.
- Check the analysis on a synthetic sheet with a known answer before trusting it.
- Phone photos give a first read only; widths need a microscope.

What the results have shown so far (FR4, conditions given):

| Observation | Lesson |
|---|---|
| On a loose, bowed sheet the 10 deg tip broke early and the 30 deg bit cut far too deep | flatness first; results from a loose sheet are not usable |
| Same 30 deg bit after it ground into the glass: every 0.12-0.20 mm line peeled; a fresh bit held them on the same board | a bit that cut glass is worn for fine lines |
| 0.03 mm cut through everywhere on a blank sold without copper spec; the ring ladder read about 20 um | measure the copper; isolate at copper + 0.01 mm |
| Islands 6 mm apart under one map differed by 25-30 um in depth near a lifting edge | the depth spread can exceed the copper thickness |
| Straight strokes held where long islands peeled | test traces as islands |
| Climb against conventional cut on fine lines: one test suggested torn climb edges, a repeat did not | not settled; damage followed depth, not direction |
