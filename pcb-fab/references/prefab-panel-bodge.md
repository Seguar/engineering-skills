# Panel features, the pre-fab check, the bodge-wire log

Read this when you settle rails, fiducials and tooling holes, run the pre-fab check
before an order, or record connections left open on purpose.

## Rails, fiducials, tooling holes

Machine assembly needs a panel the line can hold and fiducials it can see. Two ways:

| Way | Board files | Order form | Notes |
|---|---|---|---|
| Added by the fab | nothing drawn | "added by fab" options; an order remark | no drawing work; the panel area grows, so does the PCB price |
| Added by you | rails, fiducials, holes drawn in KiCad (through `pcb-kicad`) | "added by customer" | full control of where tabs and fiducials go |

Which way is the user's decision; record it with the date. JLCPCB's numbers (rail width,
fiducial size and position, tooling-hole size) and form names are in `pcb-fab-jlcpcb`.

- **Which sides get rails.** Leave rails off the sides where connectors or parts overhang
  the edge. Say which sides in the remark, with coordinates in the Gerber frame.
- **Parts near an edge.** With a rail on that side, the line holds the panel by the rail,
  so a part close to the board edge is fine for assembly. The remaining risk is
  depaneling: a V-score next to a part can crack it or its joints. Ask for routed tabs
  (mouse bites) on that side and keep the tabs away from the part. If the fab's DFM still
  flags the part, the fallback is to move it inward through `pcb-kicad`.
- **Notches and odd outlines** cannot take a straight V-cut through them; ask for routed
  tabs there.
- **Rails after assembly.** Assembled boards ship with the rails attached unless removal
  is requested (a post-processing fee). If the enclosure needs the bare outline, say so
  in the remark or plan to snap the tabs yourself.
- **Cost.** The added rails enlarge the panel; expect the bare-board price to grow about
  with the area.

Order-remark pattern:

```
Edge rails <w> mm on the <sides> only (<edge> X = .. / Y = .. in the Gerbers), with fiducials and
tooling holes on the rails. No rails on <sides>: <parts> overhang those edges.
<notch / outline note>: route that rail with tabs / mouse bites, not a straight V-cut.
Keep the tabs on <edge> away from Y <a>..<b> mm (<parts> are <d> mm from that edge).
<Please remove the rails after assembly. | Ship with rails.>
```

## Pre-fab check

Run it on every commit you mean to order, after the fab-file export. Write it as a file
(`<project>/notes/pcb/order/prefab_check.md`) headed with the commit and date.

### a. Fab dry run

| item | board | fab limit (layers, copper weight) | status |
|---|---|---|---|
| Layers and files | layer list, job file | stack id | |
| Outline | Edge.Cuts shape, size, corner radii | | |
| Min track | value (count), next values | | |
| Min clearance | rule values, special land rules | | |
| Vias | sizes x counts, ring | min hole / diameter | |
| PTH annular ring | min and where | recommended / absolute | |
| Hole to hole | via-via, via-pad, pad-pad | | |
| PTH / via hole to inner copper | value | | |
| Drill table PTH / NPTH | sizes x counts, slots | | |
| Mask to copper | Board Setup's solder-mask-to-copper clearance (0 turns the check off), then the plotted mask openings to foreign tracks and via lands, and the web between openings | mask registration, min web | |
| Zones | exported with `--check-zones` | | |

Figures come from `kicad-cli pcb export stats --format json`, the drill report
(`--generate-report`) and the DRC. A value between the fab's absolute minimum and its
recommended value is a decision for the user ("Actions for the order"), not a pass.

### b. CPL rotation groups

A table of the polarized packages: package, count, refs with KiCad rotation and side
(B = bottom). Each group gets checked in the assembler's placement preview.

### c. Silkscreen pass

Count references over copper and overlapping, per group. Typical fix: hide the
reference on silk for dense passives and keep it on the Fab layer; move IC references
outside the pad rows; check the fab's minimum text height and line width. Courtyards,
edge clearance and fiducial keep-outs in the same pass. First check that the project does
not set the silk checks to ignore, or DRC 0 hides all of this. Fixes go through `pcb-kicad`
(`routing.md`, layout review).

### d. Actions for the order

A numbered list of what the user must decide or do on the form (ring decisions,
rotation check, consigned parts, order-number option, impedance re-check), each with a
pointer to the note that explains it.

### e. Design closure (new design, before the first order)

DRC, ERC and schematic parity do not read the circuit. Close each item with evidence and a
disposition (fixed, accepted with a reason, open for the user) in the order notes or a
design-closure file:

| item | check against |
|---|---|
| Bias and choke networks | the vendor's evaluation board; an RF choke needs a sweep over the band with bias |
| Strap, mode and host pins | the data sheet's tables; the host's pin mux, bus access and reset sequence. A ball that is both a reset strap and a run-time control: its level during reset from every host-driven signal on that net (a mute or W_DISABLE# pull), and what the strap's internal pull drives meanwhile |
| Clock inputs | the receiver's minimum slew rate and swing against what the source guarantees: a clipped-sine oscillator guarantees no edge rate, and a sine's steepest slope is 2πfA (about 0.1 V/ns at 38.4 MHz and 0.4 V) |
| Capacitance on a regulator's output (and input) | the data sheet's maximum, summed over every capacitor and filter on the net, remote ones too, at +tolerance: on one board an LDO network of 120 uF stood against a 22 uF limit until a review summed it |
| Supply pins with only a capacitor | the pin table (an on-chip regulator output, or a supply input?) and the vendor's reference board; when unsure, leave pads or 0 ohm links to the rail |
| Bring-up procedure | the fitted or DNP state and the test pads that first programming and reset need (a strap resistor fitted that the procedure needs off, a power-down pin with no pad) |
| Analog and ADC inputs | input bias and common mode against the data sheet |
| Land patterns | the maker's package drawing; fine-pitch BGA lands qualified with the vendor or the assembler |
| Seated height | the mechanical limit for each tall part, with the solder standoff at maximum body height |
| Mating dimensions (a board that lands on another board, a connector row, an enclosure) | a measurement of the actual unit the board mates with: a drawing of another revision may differ (on one design an older revision's drawing gave a connector span about 15 mm longer than a photo of the unit in hand showed, and the order was held). Make the dimension a parameter so the board regenerates for the measured value |
| DC margin per rail | IR drop from a solver, divider tolerance and temperature drift, against the load's floor |
| A supply fed by wires | a live-connect simulation with the leads' inductance at the worst gauge and length: on one board ceramic-only input capacitance rang from 12 V to 14.4-17.5 V against a 15 V converter limit. The damping capacitor needs its ESR inside a window (0.08-0.5 ohm for 100 uF); a discrete series resistor takes the plug-in energy (about 7 mJ, 340 W peak, per connect), so a larger low-ESR polymer part went in instead (at least 176 uF there; 220 uF, ESR <= 35 mohm held <= 13.94 V over 96 corners). Until it is fitted, connect the leads with the supply off |
| Links to a separately powered board or host | back-powering: a source that stays live while the other side is off feeds that side's pins through their clamp diodes (an external sync input tied to an FPGA pin by a 0 ohm link). Open a link the design does not need; a removed 0 ohm part can go back on |
| Protection in a fast signal path (a series fuse, clamps, TVS) | its edge cost against the timing budget and the fault current without it: on one board a series fuse cost 62 ps of rise against a 4 ns timing step, and without it a lasting +-15 V fault on the coax drove about 1 A through the clamps, so it stayed |
| Simulations the layout changed | re-run each one whose inputs the routing changed (long clock and sync runs, layer hops, the power input), each against its expected line |
| Matching pads | added only where they fit without moving controlled copper; say where they did not fit |

A margin that rests on a model (a few mV of headroom, a choke not swept on the board) goes
into the first-article list of the hand-over. An untested core assumption (a signal path
run outside the data sheet's range, for example) is an order gate or a risk the user
accepts by name, not only a line under "unproven".

Before the first order of one board, two independent gap reviews by different models, with
one brief and none of the lead's conclusions, found a reset-strap fault and three more
board items that DRC, ERC, parity and this closure list had passed. Check each finding
against its source before acting on it.

## Bodge-wire log

Connections left open on purpose (a spare, a DNP option, a late fix) go into a log so
the DRC's unconnected items are accounted for and the board can be completed by hand.

```
# Open connections left as bodge-wire items (board at <sha>)
| net | open pad (ref.pin, X / Y mm) | needed when | nearest exposed same-net copper | straight distance |

How to wire: per item, from which pad to which copper.
Why they stay open: reason per item.
```

The number of rows must equal the unconnected count in the order DRC.
