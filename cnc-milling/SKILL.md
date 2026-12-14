---
name: cnc-milling
description: >-
  Machine-independent method for desktop CNC milling and engraving: milled PCBs
  (isolation milling of FR4 and Rogers / PTFE from KiCad) and small parts in aluminium,
  brass, acrylic, plastics and wood. Covers whether a board can be milled (gap from tool
  geometry, V-bit kerf against depth, pours, unplated holes, RF gaps, over-milling into
  the dielectric), KiCad to closed copper-to-remove regions and one pocket instead of
  Gerber strokes, height map / auto-level and Z-probe practice, depth from copper
  weight, test coupons, V-bit, corn bit and end mill choice, feeds and speeds on a small
  spindle, workholding (vacuum bed, spoilboard, tape, tabs), dust, double-sided
  registration, first-run feed override, G-code clean-up and resume, and Makera /
  Carvera traps (Makera Studio, firmware, Fusion CAM post). Use it whenever a task says
  CNC, mill, engrave, isolation milling, "can this board be milled", "mill this board",
  feeds and speeds, auto-level, "copper left in the gaps", "the bit broke".
---

# CNC milling: milled PCBs and small parts

How a design becomes a cut part on a small desktop CNC: a PCB milled from copper-clad
laminate, or a 2.5D / 3D part in metal, plastic or wood. This skill holds the method,
the tool behaviour and the traps. It holds no machine inventory, no paths and no run
results of one machine.

Project facts go into the machine's own project skill or map: what is on the shelf,
where the flow file and the scripts live, which numbers are proven there. Load both; the
project facts win.

| Need | Load |
|---|---|
| Change the board before milling (rules, gaps, pours, holes) | `pcb-kicad` |
| The board goes to a fab instead | `pcb-fab` |
| The part is designed in CAD first (STEP, scenes, fit checks) | `engineering-3d` |
| House rules, project map, reports | `engineering-project` |

## House rules

1. **One flow file per machine holds the cutting numbers.** Read it before any CNC
   answer; change a number there, never in a copy. Why: numbers copied into notes drift
   and the next session trusts the stale one.
2. **Recommend only tools the project map lists as owned**, or say plainly that a tool is
   a purchase. Why: a plan that needs a missing bit stops at the machine.
3. **Every cutting number is a starting point until it is marked proven** for that
   machine, tool and material. A proven number carries its conditions (tool, material,
   copper weight, hold-down).
4. **First cut in a new material at about 70 % feed override; the first run of a new
   program at 50-70 % with a hand on pause.** Why: CAM errors and wrong numbers show in
   the first seconds; a small tool breaks before anyone can react at full feed.
5. **Simulate every program and every hand move before it runs.** Retract vertically
   into the machine's top travel band, move XY only there, descend only over the work.
   Why: a hand-typed `G0 Z5` from the park position once drove a new bit into the tool
   sensor (see traps).
6. **Never connect a script to the machine without the user's go.** A session prepares
   files and checklists; the user starts the job and confirms every tool prompt.

## Which path for which job

| Job | Design | CAM | Detail |
|---|---|---|---|
| PCB, FR4 or Rogers | KiCad | a converter to closed regions, then the machine's CAM (Makera Studio on Makera machines) | `references/pcb-milling.md` |
| 2.5D or 3D part in metal, plastic, wood | Fusion or other CAD | Fusion with the machine's post and a material tool library | `references/materials-workholding.md`, `references/makera-carvera.md` |
| Quick 2D cut or engraving from DXF / SVG | any | the machine's own CAM, numbers from the material table | `references/materials-workholding.md` |
| Test of a bit, a depth or the copper | a script | raw G-code, single passes | "Test coupons" below |

## A milled PCB, in short

1. **Design for the tool before routing.** The isolation tool sets the minimum gap
   (table below). Use a ground pour, so only the gaps are milled. Holes are not plated:
   few vias, 0.6 mm or larger, rivets or a wire.
2. **Export closed regions, not plots.** Build "board area minus copper" as closed
   regions and mill it with one 2D pocket. A KiCad Gerber is strokes and loose outline
   segments; a CAM that wants closed graphics refuses it, and a 2D contour only traces
   a boundary and leaves copper standing in the gap. Detail:
   `references/pcb-milling.md`.
3. **Read the report and the pictures before CAM:** smallest gap and where, which tools
   fit, the hole table, the time estimate, a picture of what will be removed.
4. **Hold the blank flat, level it, set Z0 at the map's origin** (next section).
5. **Depth from the copper weight**, not from habit (table below).
6. **Order:** pocket (rough, then fine), mask, drilling, inside cutouts, outline outside
   with tabs, last. Detail and numbers: `references/pcb-milling.md`.
7. **Check electrically after a light wet deburr.** Tin or solder soon; bare milled copper
   oxidises.

## Can this board be milled?

| Check | Rule |
|---|---|
| Smallest copper gap | at least the kerf of the isolation tool at the planned depth, plus margin (table below) |
| Gap cut in one pass | is exactly one kerf. A wider gap needs two passes and is as accurate as the machine, not the tool |
| RF gap (coplanar, coupled lines) | draw the gap equal to a tool that cuts it in one pass; recompute the width for that gap |
| Copper to remove | a ground pour leaves only the gaps; no pour means "isolation band" mode (remove a band of fixed width round the copper) |
| Lines | come out narrower than drawn by what the tool removes; edges slope. Fine lines fail by peeling off the glass, not by the cutter |
| Holes | unplated; a drill within 0.1 mm of the hole size, else milled; vias rivetted or wired, 0.6 mm or larger, few |
| Hand-soldered pads | a 1.7 mm land on a 1.0 mm hole worked for a pin header |
| Tool reach | a tool cannot enter a channel narrower than itself: 2.54 mm header pitch with 1.7 mm lands leaves a 0.84 mm channel, so a 1 mm tool reaches only about half of such a board |
| Board edge features | lands that run to the edge need the outline cut outside the line |
| Fine pitch (filters, antennas) | cut a test coupon first and design from its numbers, not from the label |

**V-bit kerf at the surface** = tip + 2 x depth x tan(half angle). It grows with depth:

| Isolation tool | Kerf at 0.05 mm deep | Kerf at 0.08 mm deep | Minimum gap to draw |
|---|---|---|---|
| V-bit 10 deg, 0.1 mm tip | 0.109 mm | 0.114 mm | 0.11 mm |
| V-bit 30 deg, 0.1 mm tip | 0.127 mm | 0.143 mm | 0.15 mm |
| V-bit 30 deg, 0.2 mm tip | 0.227 mm | 0.243 mm | 0.25 mm |
| V-bit 60 deg, 0.1 mm tip | 0.158 mm | 0.192 mm | 0.20 mm |
| Flat micro end mill or corn bit | the tool diameter | same | tool + 0.05 mm |

The 10 deg bit forgives levelling error (0.002 mm wider per 0.01 mm deeper) but has the
weakest tip; the 30 deg bit is sturdier but its kerf grows about three times faster. These are
label values; a coupon gives the real tip and angle.

## Levelling and the Z probe

Depth errors, not feeds, spoil most milled boards. The copper is 18-35 um thick; the
blank's bow and the probe's errors are of the same size.

| Step | Practice |
|---|---|
| Hold flat | tape across the whole back, pressed down, or a vacuum bed with suction on for the whole job. Press the middle before probing: it must not spring. Keep work away from lifting edges |
| Clean | blow out the probe where the stylus enters the body, rocking the stylus; vacuum the area to be probed; wipe residue off the copper |
| Z0 | probe Z0 on the copper at the path origin (lower-left of the cuts), which is the map's first point. A Z0 probed elsewhere shifts every depth by the height difference between the two points |
| Map | cover the whole cut rectangle; points about 10 mm apart or closer; clearance 2 mm; probe a fresh Z0 with every map |
| Check the map | neighbouring points on a taped blank differ by a few um. A step of about 0.09 mm that drops back is dirt in the probe: stop, clean, probe again. A smooth rise towards an edge is a lifting board |
| Fine jobs | map twice; the two maps must agree within 0.01 mm (a third of a 0.03 mm depth) |
| After a crash | re-check the probe with two maps before trusting it; replace it if maps keep scattering after cleaning |

Detail, diagnostics and the uniform-offset fault: `references/levelling-probing.md`.

## Depth from copper thickness

| Copper | Isolation depth (levelled, flat-held board) |
|---|---|
| 18 um (0.5 oz) | 0.03 mm |
| 35 um (1 oz) | 0.05 mm (proven with a 10 deg x 0.1 mm V-bit on FR4) |
| 70 um (2 oz) | 0.09 mm |
| Rogers RF board | copper thickness + 0.03-0.05 mm, no deeper |

- **Do not assume the copper weight of a blank.** One vendor's single-sided FR4 blank,
  sold without a copper spec, measured about 20 um, not 35. Cut a copper-thickness ring
  ladder on each new laminate batch (`references/pcb-milling.md`).
- Too shallow leaves copper in patches: level again before going deeper. Too deep grinds
  the glass, which wears a V-bit tip for fine work and, on RF boards, shifts the response.
- A corn bit may go a little deeper on FR4 (0.08 mm on 35 um): its width does not change
  with depth. Not on RF boards.

## Test coupons

Cut a coupon before a fine design, on each new laminate batch and after any change of
tool type. Write it as raw single-pass G-code, so it measures the bit and the machine,
not the CAM's pocket logic.

| Block | Question it answers | Read with |
|---|---|---|
| Depth row: islands split by one groove at 0.02-0.10 mm | what depth isolates | meter: open = through |
| Comb: interdigital fingers, gap one kerf, pitch ladder | densest pitch that isolates with every finger whole | meter open, microscope |
| Dog-bone lines: two pads, a long line, width ladder | finest line that connects | meter closed, microscope |
| Offset double pass, offset ladder | how accurately a gap wider than one kerf can be set | microscope width |
| Deep grooves into the glass | tip shape, angle | microscope width at the surface |
| Ring ladder: small pads in closed grooves at 0.010-0.050 mm | copper top and bottom, so its thickness | meter: open = through |
| Two ticks 20.000 mm apart in X and Y | microscope calibration | centre to centre |

How to read it:

- Meter readings as cut, then after a light wet deburr; record the deburred value (the
  board you would solder). Burrs bridging a gap are the usual way a fine pitch fails.
- A pitch or line counts only if every coarser one also passed, so a lucky cell cannot
  set a rule.
- Test fine lines as **islands** (a long strip anchored only at its pads). Short strokes
  tied to a copper field at both ends survive where a real trace peels like tape.
- Cut the depth row alone first and look at it before the rest.
- Place a coupon on a part-used sheet at least 5 mm from the edges and from old cuts,
  checked against the real cuts, not their bounding boxes.

Provisional rule from one flat-held FR4 run, 30 deg x 0.1 mm V-bit at 0.05 mm on 35 um
copper (photos only): finest line about 0.12 mm, densest comb 0.26 mm pitch, gap one
kerf. On 18 um copper and 0.04 mm depth, 0.15-0.20 mm lines held with a sharp bit and
0.12 mm was marginal. Re-measure for any other laminate.

## Small spindle, feeds and speeds

- **Power is the limit.** On a 150 W spindle about half reaches the cutter. Take small
  depths at a healthy chip load rather than deep slow cuts.
- **Slow feeds rub.** They heat the tool and are what breaks small cutters. If the spindle
  slows audibly, take less depth, not less feed.
- **Plunge and side load break micro tools.** Ramp in, level the stock, halve the plunge
  after a snapped tool.
- **A V-bit that has cut into the glass is worn for fine work.** Retire it to roughing or
  labels; fit a fresh one for lines of 0.2 mm or less. Sign: lines peel off as copper
  ribbons, block edges are torn and burred.
- Material numbers, signs and what to change: `references/materials-workholding.md`.

## Helper tools (what they do, not where they are)

The project map says where these live on a given machine.

| Tool | What it does |
|---|---|
| Board-to-mill-pack converter | Exports a KiCad board from a temporary copy (pcbnew and kicad-cli write lock and `.kicad_prl` files beside the board) into closed copper-to-remove regions per side, a rough / fine split by tool reach, mask, drill, cutouts and outline files in one frame (lower-left at 0,0), bottom side mirrored, optional alignment-pin holes; reads every file back against the board model; writes check pictures and a report (smallest gap, hole table, fitting tools, time) |
| G-code air-time remover | Rewrites an exported file without moving one XY coordinate: lowers retracts above the work to a given height, raises the plunge feed for moves above the surface, sets the cut feed. It cannot know how tall the workholding is: pass the retract height after measuring |
| Resume at a safe point | After an abort that threw away the controller's resume point, finds the lines where the tool is at safe Z and the next move is a rapid, and writes a new program from one of them with an explicit preamble (units, distance mode, plane, work offset, spindle, feed). It does not know where the tool is: follow its checklist |
| Coupon generator and analyser | Writes coupon G-code with a geometric self-check, a measurement sheet with the expected value of each cell, and fits tip and angle from the measured widths |
| Tool library generator | Builds the CAM tool library and a preset table from one table of numbers per material, so a number changes in one place |
| CAM project file notes | Notes on the CAM's undocumented project format; copy enum values from operations the CAM itself wrote, never guess them |

## Before pressing start

1. Stock size and thickness in CAM equal the piece on the bed.
2. Right collet, tool seated, stick-out as short as the cut allows.
3. Hold-down fits the side load; tabs on every through cut; nothing above the retract
   height.
4. PCB: probe clean, blank flat, Z0 at the path origin, map over the whole cut area,
   suction or tape holding through probing and tool changes.
5. Collector and air set for the material; never blow glass or ceramic dust.
6. The first tool in the file is not the tool already active (see traps).
7. Feed override 50-70 % for the first run, hand on pause.
8. After an abort, resume only at a safe point.

## Traps

| Symptom | Cause | Cure |
|---|---|---|
| The CAM refuses KiCad Gerbers ("non-closed graphic") | plots are strokes and loose outline segments | export closed regions (`references/pcb-milling.md`) |
| Copper stands in a gap after an isolation contour | a 2D contour traces a boundary, it does not sweep a gap | one 2D pocket over the copper-to-remove region |
| Pads milled off by the pocket | the CAM ignored clear polarity (regions with holes) | write the region as abutting hole-free strips |
| Copper survives in patches | the map does not hold, or the copper is thicker than assumed | level again before going deeper; cut the ring ladder |
| Every depth off by the same amount | Z0 probed away from the map's first point | probe offset 0, 0 relative to the path origin |
| The whole job runs in the air, maps agree | uniform Z0 offset in the probe chain (a probe whose pin gives differently on the tool sensor and on copper, often after a crash) | touch off the bit on the copper with a meter; replace the probe |
| Grooves too deep in some places, none in others, map has steps of about 0.09 mm | dust or a chip in the probe's stylus seat, coming and going | blow out the probe, vacuum, map twice |
| Depth varies 25-30 um within a few mm | the blank lifts near an edge; the map cannot follow a springy edge | hold the whole back flat; keep work away from edges |
| Fine lines peel as ribbons, edges torn | worn V-bit (it cut into glass earlier) or too deep | fresh bit; depth from the copper weight |
| A tip broke early and the rest of the job faded out | loose, bowed blank sat above the probed surface | full-back tape pressed down or vacuum on by hand; press the middle before probing |
| A tool change neither prompts nor measures | the file calls the tool already active, so `M6` does nothing | call a tool number that is not active; probing first leaves the probe active |
| Bit driven into the tool sensor or a fixture | hand moves at work Z near the park position | retract vertically to the top band, XY there, descend over the work only |
| Alarm on a retract to the top | an active levelling correction pushed the move past the soft limit | leave headroom below the top limit; re-check position after the alarm |
| A job takes hours, a quarter of it cutting | CAM defaults: ramp height, 15 mm retract, slow plunge | ramp height 0, retract 1-2 mm if nothing stands above the board, faster plunge; or the air-time remover |
| Two features merge when milled | a gap below the tool (a label stroke near a pad) | read the report's smallest-gap line before CAM |
| PTFE smears, a corn bit clogs | PTFE is soft | flat micro end mill for isolation, bright single-flute end mill for routing |
| Tiny holes smear shut | 0.1-0.3 mm holes in PTFE | drill them only in FR4 or RO4000 |
| Small carbide drill snaps | side load: unlevelled board, no spoilboard, peck retract above copper | level, support, full depth in one plunge |
| Blank moves during probing or a tool change on a vacuum bed | collector in auto mode follows the spindle and drops suction | collector on by hand for the whole job (`references/makera-carvera.md`) |
| Glass or ceramic dust in the air | air blast on FR4 or RO4000 | never blow; collector on, wipe down wet |

Machine-family traps (Makera Studio, Carvera / Z1 firmware, Fusion post):
`references/makera-carvera.md`.

## Known and not known

- **Shown on a machine:** 10 deg x 0.1 mm V-bit at 0.05 mm, 400 / 300 mm/min feed /
  plunge, 13000 RPM on 35 um FR4; a converter's region matched a hand-built one within
  0.03 % and the CAM welded its strips back into rings; height maps with ~10 mm spacing,
  Z0 at the path origin, clearance 2 mm.
- **Not shown:** the rough / fine pocket split in practice; a double-sided board with
  dowel pins (the sequence follows a board another owner verified); the vacuum-bed
  collector behaviour (read from firmware source); Rogers numbers (from vendor guides);
  every non-PCB material number (scaled from small-spindle sources).

## References

| File | Read it when |
|---|---|
| `references/pcb-milling.md` | designing a board for milling, exporting closed regions, operations and their numbers, drilling, mask, double-sided, Rogers, coupons in detail |
| `references/levelling-probing.md` | setting up the height map, reading it, a depth fault, a probe fault, alarms around levelling |
| `references/materials-workholding.md` | aluminium, brass, acrylic, plastics, wood; choosing the hold-down; dust; collets and drills |
| `references/makera-carvera.md` | the machine is a Makera (Z1, Carvera): Makera Studio, firmware M-codes and tool change, Fusion post, the project file, sources |

## Next skill

- `pcb-kicad` to change the board (rules, gaps, pours, holes) before milling.
- `pcb-fab` when the board goes to a fab instead of the mill.
- `engineering-3d` for a part designed in CAD; this skill takes over at CAM.
- `engineering-project` for the house rules, the project map and the report format.
