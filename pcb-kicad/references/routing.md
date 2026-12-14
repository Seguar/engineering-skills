# Placement and routing: off-board design, live replay, autorouting

## Contents

1. The loop
2. Design JSON
3. Live replay rules
4. Pours, holes and stitching
5. Rip-up and stub trims
6. Rules and net classes
7. Freerouting (DSN / SES round trip)
8. Organising the work
9. High-speed pairs: the hand-routed look
10. Layout review: connected is not finished

## 1. The loop

Do larger placement or routing work in four steps:

1. **Design on a scratch copy** (a script places and routes into the copy with pcbnew).
2. **Prove it with kicad-cli** (DRC + per-net compare against the baseline).
3. **Replay it on the live board** as numbered Konnect batches
   (`references/konnect-live.md`).
4. **Read it back** from the saved board and compare with the design.

Why: the design step can be iterated fast and thrown away; the live board only ever sees
copper that already passed DRC, and the batches are the record of what was done.

## 2. Design JSON

One file per group (an area, a function, a bus). Keys that worked:

```json
{"group": "<group>",
 "placements": [{"ref": "U1", "x": 50.0, "y": 30.0, "rot": 0, "side": "F"}],
 "tracks": [{"net": "<net>", "layer": "F.Cu", "width": 0.3, "x1": 50.0, "y1": 30.0, "x2": 55.0, "y2": 30.0}],
 "vias": [{"net": "GND", "x": 52.0, "y": 31.0, "drill": 0.3, "pad": 0.6}],
 "zones": [{"name": "<zone>", "net": "GND", "layer": "In1.Cu", "priority": 1, "clearance": 0.3,
            "min_width": 0.25, "pad_connection": "solid", "points": [[0, 0], [40, 0], [40, 20], [0, 20]]}],
 "delete": [{"uuid": "<uuid>", "kind": "track", "net": "<net>", "layer": "F.Cu",
             "x1": 1.0, "y1": 2.0, "x2": 3.0, "y2": 2.0}],
 "handoff": [{"net": "<net>", "x": 60.0, "y": 40.0, "layer": "F.Cu", "to": "<other group>"}],
 "notes": "decisions, datasheet references, open points"}
```

- `x, y` of a placement is the footprint **origin**, not the body centre. On B.Cu, `rot` is
  the B.Cu orientation; check pin 1 after a flip.
- One straight track segment = one `route_trace`. No arcs: chamfer with short 45 degree
  segments.
- Vias: through only (Konnect 0.13 places no blind or buried vias).
- One zone = one `add_copper_pour` on one layer.
- **Net ownership:** every net belongs to one group. Agree in the notes before you put
  copper on another group's net, so two designs never fight over the same net.
- Check what a placement script does with parts it does not own: one parked every unplaced
  part off-board unless told not to.

## 3. Live replay rules

- Order inside an item: `delete_trace {board, uuid}` rip-ups first, then copper parts
  (`_p1 .. _pK`, at most ~240 calls each), then each pour in its own batch, then a save batch.
- Each copper batch saves **before** its `query_traces` read-backs.
- A batch that depends on a new custom rule runs only after the user-approved rule is in
  `.kicad_dru`.
- After the run, a check script confirms every deleted UUID is gone and every added item
  is there.
- **Replay proof:** rebuild each item from the batch files themselves on a fresh copy of the
  base (deletes -> tracks / vias -> pours -> refill all zones -> kicad-cli DRC). It must equal
  the design board.
- Konnect has no via delete; a design that removes vias goes the headless way
  (`references/headless.md`).
- **Dead ends:** when a net has no legal path, write why with measured numbers in the series
  README, and solve it in a later round (headless, placement change, or a GUI push-and-shove
  session by the user). Do not force it with a rule change on your own.
- Leftovers on spare or DNP functions can become bodge-wire items (`pcb-fab`), by the user's
  decision.

## 4. Pours, holes and stitching

- `add_copper_pour` takes one outline polygon without holes. Join each hole to the outline
  with a zero-width slit; KiCad's own `SHAPE_POLY_SET::Fracture()` produces exactly that.
  Proof: read the saved points back, XOR with the intended region (about 0, only 1 nm
  slivers), after refill one fill polygon per plane, and 0 mm2 of copper in the voids.
- Do not split one plane into overlapping same-net polygons with the same priority: KiCad 10
  DRC reports `zones_intersect`. Use one polygon, or give one zone another priority
  (headless `SetAssignedPriority`; Konnect 0.13 cannot edit, move or delete a zone).
- `pad_connection: "thermal"` on outer-layer pours starved small SMD pads
  (`starved_thermal`) and cut some off; `"solid"` gave none. KiCad's "thermal reliefs for
  PTH only" mode is GUI-only.
- Metrics after a plane: pad clusters per plane net (pcbnew, zones filled) = 1; dangling vias
  on the plane net = 0; board unconnected count not higher.
- KiCad computes net lengths including via heights. Equal via counts on both legs of a pair
  make track-length matching equal to matching with via heights.

- **IR drop before routing on.** After a power floorplan (regulators, plane islands) and
  before the rest of the routing, extract the copper of each rail and solve the DC drop at
  the load balls. Long track feeds on 0.5 oz inner copper failed a ±3 % FPGA rail by
  40-170 mV once and starved an LDO's headroom; moving the LDOs next to the FPGA with plane
  islands at the balls fixed it. Re-run after every power-floorplan change.
- **Re-check planes and margins after every fix round.** A review round that adds parts
  can split a plane that was whole and eat a rail's margin: one round left a 1.8 V plane
  in 22 pieces, the largest 24.5 % (base: 5 pieces, 94 % in one), and cut a PLL rail from
  +12.3 to +1.3 mV when its regulator moved to another input. Before accepting the round,
  compare against the base branch: fill pieces and the largest piece's share per plane
  net, unconnected count, and the DC margin table.
- **An own stitcher** (a via per plane-net SMD pad, placed by a script; 1720 vias on one
  8-layer board). Accept a via spot only when the plane zone on the target layer contains
  it, it clears every keep-out, it keeps hole-to-hole clearance to every via, the same net
  included (the hole rule ignores nets), and it clears other copper. A grid index for that
  copper test must look in every cell the clearance disc touches: looking only in the
  spot's own cell missed copper near cell edges. Count the pads left without a spot and
  hand them to the router. In a generated board, build the planes and the stitching after
  placement and any replayed routes, before the autorouter (see "Stitch first" in
  section 7).

## 5. Rip-up and stub trims

- Rip-ups through Konnect: `delete_trace {board, uuid}` at the head of the first batch, on
  live track segments only.
- **Dangling flags lie.** New routes often join an old segment mid-span, so a segment DRC
  flags as dangling can still carry connectivity. Deleting flagged segments wholesale once
  raised the unconnected count from 4 to 18. Trim back to the last junction under the guard
  in `references/headless.md` section 5.
- A piece 0.05 to 0.35 mm long whose two ends touch the same neighbour still counts as
  dangling for KiCad.
- KiCad flags a via as `via_dangling` when everything it connects is on one layer, even with
  two or more items.

## 6. Rules and net classes

- Net classes: Konnect `create_netclass` and `assign_net_to_class`; read back with
  `get_netclasses(board_source="live")`.
- Board minimums (hole clearance, copper-to-edge): live in the `.kicad_pro`. One project
  wrote them headless through `GetDesignSettings()` (save without skip-settings); Konnect's
  `set_design_rules` may cover them too, check its schema first.
- Custom rules in `<name>.kicad_dru`:
  - Pasted into Board Setup > Custom Rules (GUI, with its syntax check), or appended as text
    with KiCad closed and the user's OK.
  - Scope per footprint with `A.memberOfFootprint('<lib>:<footprint>')` and per-pad rules.
    `A.Parent.Reference` makes KiCad 10 drop the whole rules file, and kicad-cli says
    nothing. Condition forms that worked in a KiCad 10 rules file (names and values are
    placeholders):

    ```
    (version 1)
    (rule "<pads of one part>"
      (condition "A.Type == 'Pad' && A.memberOfFootprint('<lib>:<footprint>')")
      (constraint clearance (min <d>mm)))
    (rule "<pad to pad inside one part>"
      (condition "A.Type == 'Pad' && B.Type == 'Pad' && A.Parent == B.Parent && A.memberOfFootprint('<lib>:<footprint>') && B.memberOfFootprint('<lib>:<footprint>')")
      (constraint clearance (min <d>mm)))
    (rule "<keep-out around a hole>"
      (condition "A.Type == 'Footprint' && B.Type == 'Footprint' && (A.Reference == '<H1>' || B.Reference == '<H1>')")
      (constraint courtyard_clearance (min <d>mm)))
    (rule "<class> width on <inner layer>"
      (layer "<In2.Cu>")
      (condition "A.hasNetclass('<class>')")
      (constraint track_width (min <w>mm) (opt <w>mm) (max <w>mm)))
    ```

    Other constraints used: `hole_clearance`, `disallow via`, and `(layer outer)` /
    `(layer inner)` to limit a rule to outer or inner copper. The per-layer width rule
    stops a controlled line that changes layer from keeping its outer width on an inner
    layer, where it is far off target (`pcb-fab/references/stackup-impedance.md`).
  - Prove a rule: kicad-cli DRC on a copy; the targeted items disappear and nothing else
    changes. In the GUI, Inspect > Clearance Resolution shows which rule won.
  - Prove a rule that adds a check, such as the width rule above, the other way round. Run
    it on a copy from before the fix: it must flag exactly the known bad items (a negative
    control). Then run it on the fixed board, which must show none. In one fix, the
    negative control flagged exactly the four inner segments that were too wide.
  - Keep-outs over hole tops can be `courtyard_clearance` custom rules instead of named
    rule areas (Konnect cannot create rule areas).
  - Deliberate fine-pitch exceptions: write the proposed rules into a separate
    `<proposal>.dru` text file first; the user accepts them before they go into the
    `.kicad_dru`.

## 7. Freerouting (DSN / SES round trip)

Konnect's `export_specctra_dsn` handles only bare 2-layer boards. For more layers:

1. On a copy, with KiCad's python: `pcbnew.ExportSpecctraDSN(board, "work.dsn")`.
2. **Before exporting**, set net classes, pair rules, hole clearance and copper-to-edge
   clearance; otherwise the router routes supplies as thin signal tracks, pairs as single
   tracks, and violates hole / edge clearance.
3. **Stitch first:** give every SMD pad of a plane net a short stub and a via before
   routing. Without it, most failed connections ended "because some of their layers are
   disabled" (the router could not drop plane-net pads onto plane layers with fan-out off),
   each costing 1 to 2 minutes of search. **Keep the router off the planes:** the DSN export
   typed every copper layer `(type signal)`, and Freerouting routed tracks across the inner
   plane layers. Retype the plane layers `(type power)` in the DSN; match each name both
   quoted and bare, because a custom layer name such as `L4` is written without quotes and a
   quoted-only pattern leaves it a signal layer. It still does not fan
   out to them in dense cells, so the stitching via per plane-net pad stays necessary; give
   fine-pitch (QFN) supply pins fixed stubs as well (6-layer board).
4. Run headless (Freerouting 2.5.0 jar with the JRE that ships with it; a system Java 8
   fails on the 2.5 jar):

   ```
   java -Xmx<N>g -jar freerouting-2.5.0.jar -de work.dsn -do work.ses -da \
     --gui.enabled=false --user_data_path=<run>/ud \
     --logging.file.location=<run>/freerouting.log --logging.file.level=INFO \
     --router.fanout.enabled=false --router.optimizer.enabled=false \
     --router.job_timeout=10:00:00 --router.autorouter.max_passes=100 > console.log 2>&1
   ```

   Other CLI flags: `-dr <rules>`, `-mp <passes>`, `-mt <threads>`, `-us greedy|global|hybrid`,
   `-h`. Write a `run.txt` with start time, PID and exit; a wrapper may kill only the PID it
   started. "GUI is disabled and you don't have a console available" means all feedback is in
   the log.
5. Read the log: passes oscillate, then plateau; the router stops on "best score not
   improved" and writes the SES. `Unknown settings property` / `Failed to apply CLI router
   setting` means a wrong key: a warning, the run goes on without it.
6. Import on another copy: `pcbnew.ImportSpecctraSES(board, "work.ses")`, assert footprints
   and zones unchanged, `SaveBoard` to a new file, never over the input.
7. DRC the import against the base. Typical new errors: `hole_clearance`, `track_width`
   (router neck-downs at fine pads), `copper_edge_clearance`, more `solder_mask_bridge`.
   The optimiser also leaves crumbs (unlocked segments of 0.001 to 0.14 mm, also on nets
   you locked) and imports some vias with a ring below the rule (0.075 mm seen): widen the
   neck-downs to the board minimum, reset the via sizes and delete the crumbs in the import
   script, before the DRC. The opposite fault at fine-pitch parts: wide net-class tracks
   (power) keep their width up to the pad and clip the neighbouring pins. At 0.5 mm-pitch
   regulators that made 6 of 12 DRC items and one real short, a switch node onto another
   rail. Narrow each track to the pad width (not below the board minimum) over its last
   segment into the pad, in the same script, after every pass. Never apply an unclean
   import; fix the rules and rerun, or take only the clean nets.

**Run in stages, not one long run.** Long runs with many passes made Freerouting rip up
its own earlier tracks and end worse. What worked: a first run of a few passes, then
several short one-pass runs, each started from the board the run before imported
(`SRC=<previous run dir>` in a wrapper script), with a DRC / open-link count after each.
To keep what is already on the board (hand-laid fast nets, plane vias, earlier stages)
fixed, rewrite the DSN before the run: `sed -i 's/(type route)/(type protect)/g' work.dsn`.

**On a mostly routed board, give the router only what is open.** With the whole board in
the DSN, Freerouting took many finished KiCad nets for incomplete and spent more than 23
minutes per pass (6-layer card). Instead: list the open pads from
`kicad-cli pcb drc --severity-all --format json` (`unconnected_items`, descriptions "Pad
<n> [...] of <ref> on ..."), and in the DSN `(network ...)` cut every net's `(pins ...)`
to those pads, or to one pin when it has none open, so the router sees nothing to do there.
Export the existing copper protected, import the SES into a scratch copy, and add back only
the tracks and vias the board does not already have (key: net, layer and end points rounded
to 1 um). The existing copper then stays bit-exact; a full round trip rounds it to 0.1 um.

**On a big unrouted board, route in net groups.** A whole-board run on an 8-layer card
with 1000 nets (2698 open links) was still on pass 1 after 5 h 13 min and was stopped.
Split the nets by function and board region (for example one group per bus and side,
control, power last). Run groups in separate regions side by side from the same base
board. Replay each finished group into a rebuilt board and DRC it with the project's
rules, so later groups start from the board that has it. Two groups in their own regions
(144 nets each) finished with nothing open in 15-17 min. The dense groups still had about
50 open after 2-3 passes of 45 min each; those go to a later clean-up group. What the
rest of that board taught:

- **Cap the passes of a dense group.** 30-pass runs stalled at the same open count as 4
  passes (about 40 min each), so the cap became 4. A run that hits Freerouting's job limit
  ends `TIMED_OUT` with its best pass written; on the control group that was pass 1 (pass 2
  traded clearance violations for open links, pass 3 gained nothing).
- **Replay only complete nets.** Keep the copper of a net only when all its pads end on one
  copper island; drop the partial copper of open nets and list them (`left_open`) for the
  clean-up group, which then routes them from scratch instead of around stubs.
- **Groups that share board area go one after another.** The control group (415 nets,
  spread over the board) ran beside the dense groups from the same base. Replayed on top
  of them it gave 106 shorts, 105 crossings and 77 clearance errors; the 33 nets named in
  an error were dropped to the clean-up group. Side by side is only for separate regions;
  everything else starts from the latest replayed board.
- **Power pads to planes by script, after the signal groups.** A stitcher that drops each
  plane-net pad onto its plane before routing (straight stub to a via spot within about
  1.1 mm) left about 500 dense IC pins, and Freerouting needed more than 5 h a pass on them.
  A fan-out stage after the routed groups, on the filled board: for each plane-net pad not
  yet on its plane's copper island, try (a) a straight stub to the nearest same-net copper
  already on the plane within 2.5 mm, else (b) a stub to a new through via whose centre
  lies in the filled copper of a same-net zone on another layer, searched in 24 directions
  out to 3 mm, the via at the normal size, then at the board minimum. Check every candidate
  against the exact copper shapes of other nets (`GetEffectiveShape`) at the clearance plus
  10 um, hole to hole, and against no-via rule areas; the shortest clear one wins, the rest
  are logged. It tied 299 of 510 pads (262 vias, 37 joins; open links 1212 -> 913). A
  cluster of leftover pads of one rail with no plane of their net within reach is a plane
  floor-plan gap (96 supply pins of one chip there), not a routing job: give them traces
  or extend the plane.

Tricks for rules the router does not know:

- **Hole-to-copper clearance.** Freerouting knows only pad clearance. When the fab wants
  more from a via hole to foreign copper, export the vias wider (drill + 2 x the missing
  margin) so the router's clearance lands at the fab's figure, and set them back to the
  real diameter after the SES import.
- **Nets you will finish yourself** (for example BGA ground balls that get a pour and vias
  after routing): set those pads to net 0 on the export copy (`pad.SetNetCode(0)`); the
  router treats them as copper to avoid and leaves them alone.

**A small grid router of your own, before and after Freerouting.** On a dense BGA board
Freerouting walled balls in, then stalled with a few dozen links open and began ripping
up its own tracks. A plain grid router script fixed both (2 open links and 0 rule errors
on a 6-layer BGA card, about 50 min for the whole chain):

- The router: a shortest-path search on a fine grid (0.05 mm) over the signal layers,
  with the fab's rules built into the grid (copper to copper, via hole to foreign copper,
  hole to hole, copper to edge). It edits the board file in place through pcbnew; KiCad's
  DRC judges the result, so the router only has to be right, not clever. Count open links
  the way KiCad does, or the router and the DRC disagree about what is still open.
- **Before** the autorouter: the escape stubs out of the BGA field and up from connector
  fingers, plus the long nets of the BGA and other critical parts. Freerouting gets them
  as protected copper and cannot wall a ball in.
- **After** it: close the remaining links one at a time, first without moving any existing
  copper, then allowed to rip up and re-route what a forced net displaces (keep that
  change only when the DRC count improves); then the BGA ground vias, the ground pour, and
  a last pass that may borrow an inner plane layer. Report the track length that pass
  leaves on the plane next to the open-link count: those tracks cut the return path of
  the lines above them (one repair series ended with 216 mm on a ground plane).
- Run the whole chain from one wrapper script on scratch copies (`route_all.sh <work dir>`
  style); the project board changes only when the checked result is copied back.
- Make the chain resumable: a marker file per finished step (`e0/done`) and a
  `BASE=<dir>` input for the unrouted board, so a re-run or a trial placement reuses the
  finished escape step instead of repeating it.
- **Open links that all start at one connector are a placement problem.** On a 6-layer
  card the last open links all started at the edge-connector fingers. A plain
  re-run left as many open on other nets; routing the connector's nets first did worse.
  The series resistors and buffers on those lines sat far up the board, across the BGA's
  tracks, so the bundle closed the area in front of the fingers on every layer. Move such
  parts into a strip next to the connector before routing: the grid-router step then
  closed 160 links with one net failing, against 152 with three or four, and the full run
  ended at 2 open links instead of 6.
- **The last few links** (same card, 2 -> 0 open), in this order:
  1. Re-run with the nets that failed in the escape step routed first (a priority list
     for the grid router). It closed the failed net and left two BGA ground balls open.
  2. A BGA ground ball fenced in by one net's track: take that net out, join the ball to
     a neighbouring ground ball, route the net again. A small script per case (board,
     ball, neighbour, net) is cheaper than another full run.
  3. Do not let the grid router force its way through occupied cells: it made shorts.
- **A grid router must not give up a net because one group of its copper is walled in.**
  Set that group aside and still join the net's other groups; a router that dropped the
  whole net left 22 ground links open on a two-chip board.
- **Order of the escape step on a board with more than one dense chip** (best of three
  full runs on a two-chip card: 12 open links against 16): the BGA's
  outermost balls get their stubs and routes first, the other dense chips (a clock
  generator) get escape stubs too, and the short links between neighbouring parts
  (within about 3.5 mm) go in before the long nets cross them.
- **A BGA side whose balls are walled in on every run needs a planned exit.** On a
  two-chip card the same bottom-row balls stayed closed in on every run.
  Routing the failed nets first only left 3 to 7 other nets open (seven trials), and
  local repairs did the same. The cause: 22 slow nets left that side, and each
  neighbour took the shortest way to its own via, across the next ball's stub end,
  although the layers had room. A generated exit, locked like the diff pairs, cured it:
  the two outer rows leave on the top layer through the gaps in the outermost row, each
  to its own via, the vias in two staggered rows; the next two rows get a via in the
  ball pad and leave on inner layers. On the next full run that side was fully
  connected (first-step open nets 6 -> 3). Via in pad needs filled and capped vias:
  put it in the fab notes (`pcb-fab`).
  Plan an exit for every side that carries many slow nets before the full run, not one
  side per run: once one side was cured, the last two open links of that card circled
  the opposite side's balls, and twelve more local repair rounds did not close them.
- **More layers do not free a pad that is walled in on its own side.** Before you add
  layers or blind and buried vias to close the last open links, look at each open end.
  A one-sided two-chip card stuck at 11 open links on 6 layers went to 8 layers, with a
  re-placement, and ended at 13. The new stack gave one more usable signal
  layer; the other new layers went to ground, power and a dielectric too thin for
  controlled lines. The open ends were mostly pads boxed in by neighbouring parts on the
  crowded top side, plus plane-net links whose tracks would cut a plane. Count the usable
  signal layers of a new stack before you price it. Options that act on the cause: free
  space on the crowded side (optional debug parts and test points), via in pad on the
  boxed-in parts (filled and capped; fine on 0402, marginal on 0201), or the last few
  links by hand. Free the space first (same card): via in pad alone would
  have closed one of its 13 open links. With 24 optional parts removed (debug taps, a
  status LED, most test points; the user approved the list), filled vias in the
  boxed-in pads closed all 13. Only two vias needed a smaller size (0.20 / 0.10 mm),
  where the standard one broke a clearance. Keep an inventory of the filled and the
  small vias (pad, net, position, drill) for the fab notes: the fab must accept them.
- **Keep other nets off 50 ohm lines.** A field simulation found tracks of
  other nets 0.1 to 0.26 mm beside RF lines for 2 to 7 mm. They acted as resonators
  (dips near 4 GHz). The grid router now keeps other nets 0.4 mm, edge to edge, from a
  50 ohm line on the same layer, except within about 0.6 mm of a pad of another net, so
  the pins next to an RF pin can still get out. Only a pad earns that exception, never a
  via: a router and checker that counted vias as pads reported 1 offending net where an
  exact-geometry check found 7. Check a grid-based checker once against
  exact geometry. Freerouting knows no such rule: give the RF net class a wide clearance
  on the export, or let your own router handle those nets. After routing, list
  offenders with a script (net, distance), take out only their copper near the line
  (within about 3 mm) and route them again, the ones that fail first. Taking whole nets
  out also tore their exits out of the BGA field. A via may use a pad's
  exception only when its whole pad lies inside it. 0.6 mm was the target; 0.4 mm was
  what a dense small card could route. Do not exempt plane nets as a whole: a checker that
  skipped every plane net missed a 1.8 V supply track 0.108 mm from a 50 ohm line.
  Plane nets have tracks too; check them like any other net. Designed
  return stitches (the ground-via gate in the layout review) trip this check: exempt each
  stitch only against its own line, from a list of stitch positions, never the ground net
  as a whole.
- **Long chains run detached.** A full chain took 2.5 to 3 hours on a card of about 400 parts.
  Start it in a transient user unit (`systemd-run --user`; `setsid nohup` dies when the
  agent runtime restarts, see `engineering-project/references/environment.md`) and resume
  from the step markers. A background wait or watcher stops at its 2-hour limit while the
  detached run goes on; restart the watcher.
- **A variant derived from a routed board keeps the parent's placement** of every zone
  that does not change (a positions file), and only the new parts are placed. Placing the
  whole zone afresh scattered it; a reset gate ended up in the far corner.
- **Traps of an own grid router** (one card's close-out):
  - KiCad returns the open links in a varying order, so two replays of one script gave
    different boards (2 opens and a short). Sort the links before routing.
  - A router may end a track anywhere inside a pad. A length audit that matches track ends
    within 50 µm of the pad centre loses the net; match by pad area.
  - Give each controlled net a layer list. A 50 ohm clock went to a ground-plane layer
    with two vias until the router was told F.Cu only.
  - Check the reference plane under a controlled line. The antipad voids of a plated-hole
    row left about 10 mm of a clock with no ground beneath it. Read the plane from KiCad's
    own filled-zone polygons: a shapely check on exported outlines misread the fractured
    fills. Refill the zones before you judge a trial position.
  - Pours count as much as tracks. A review fix poured supply islands into the ground
    layer under a BGA. That left 205 mm of analog and clock tracks on the next layer over
    non-ground copper (58 mm before), and the gate missed it because it counted only
    tracks on that layer. Measure each signal track's length over anything but its
    reference net, after every change to the power pours.
  - Waive the plane check only inside a stated box (across a pin row) and give the waived
    length and its time (about 2 mm, 12 ps). Then straighten the 45-degree staircase into
    direct segments. Together they took a 117 mm route to 98 mm.
  - A via mover must check every layer: moving vias 0.85 mm shorted them to inner-layer
    tracks. And a trial copy outside the project folder ran DRC without the project's rules,
    so its counts meant nothing (`verification.md`, section 1).
  - A single-layer stub checks only its own layer: an obstacle index without layers
    reported false clashes between an outer-layer stub and the inner runs under it.
  - Copper reused from a donor board: copy each via as a via, with its own centre, size and
    drill, not from the end of a track that touches it. The track ends sat up to 0.07 mm off
    the centre, and DRC then flagged the fan-out via pairs as too close.

Dense boards: `java.lang.OutOfMemoryError: Java heap space` in pass 1 can persist even with a
large heap; a bigger heap alone is not the cure. Stitch the plane nets first (step 3), then
retry. A constant "violations" count in Freerouting's own log can be pre-existing items in
its input (close same-net stitching vias), not new ones.

## 8. Organising the work

- One area at a time, sequentially, with `<project>/progress/route_<area>.md` checkpoints:
  what is routed, what is left, the last batch number.
- Agents work from compact tables extracted by scripts (pads, free channels, DRC deltas) and
  never `Read` the board file.
- After every batch: per-net unconnected counts, DRC items outside the accepted classes,
  keep-out hits.
- Leftovers the batch router cannot close go to a user GUI session (push-and-shove) or to a
  placement change.

## 9. High-speed pairs: the hand-routed look

House rule: high-speed pairs are routed the traditional way, per the converter's and
the FPGA vendor's layout guides, and must look hand-routed. Why: reviewers judge
high-speed layout by eye; a first LVDS result that was DRC-clean but looked machine-made
(single-ended, wandering, odd shapes at the BGA pads) was rejected. This holds for any
LVDS, SerDes or other diff-pair routing in any project.

- P and N coupled as a true differential pair all the way, from fanout to fanout.
- 0, 45 and 90 degree pieces only; no any-angle segments.
- In a corridor, one parallel, nested 45 degree bend per pair, not a staircase.
- A regular quadrant dog-bone fanout under the BGA.
- P/N skew matched by one compact serpentine close to the mismatch, not a long sawtooth.
- Keep high-speed digital vias well away from analog-input vias (the project sets the
  distance).

Artefacts that read as "strange" even with a clean DRC: grid ladders where routed pieces
join, V-notches, loops around vias, long sawtooth serpentines.

**Every lane, not only the fast pairs.** On one maze-routed card the reviewer found sharp,
spiky corners on every lane, not only on the fast serial pairs. Make the shape a counted
gate after any grid router: odd-angle segments, right-angle joints and acute joints,
before and after a clean-up. What fixed that card was a smoothing pass, run last and
followed by the full checks. It removed duplicate tracks, same-net loops and dead stubs.
It then redrew each faulty chain at 45 degrees inside a 0.6 mm corridor around the old
path, keeping a new path only when it scored better. Odd angles fell 368 -> 86, right
angles 111 -> 50, acute 49 -> 6. Draw length-matching bumps as trapezoids, not triangles.
A channel model built on the old bump shape no longer describes the board, so re-run it.

**A bus between two BGAs: order and polarity first.** Clean escapes at each end do not
prove the bus joins. In one trial both ends escaped cleanly, but six pairs
flipped P/N between the ends, one pair was trapped inside another pair's loop, and one
group left in a different order. On one layer, pair order and P/N order cannot change
between the ends. Derive one order and polarity per layer from the ball maps first (the
more constrained end decides). Give the router one exit window per pair leg, spaced at
least a pair pitch plus the gap, and forbid cells past the exit line. Then join escapes
and bus in one trial copy and check connectivity ball to ball.

Before showing a routing result, and before writing it to the live board, render the copy
(`kicad-cli pcb export svg` on the relevant layers, then convert to PNG, for example with
`rsvg-convert`), look at it for those artefacts and show the render to the user first.

## 10. Layout review: connected is not finished

0 open links, 0 rule errors and schematic parity 0 say the board is connected. They do not
say it is ready for fab. A generated 6-layer card with all three at zero failed a review
against the vendors' layout guidelines:

- the buck converter's inductor sat 28 mm from the regulator, its switch node a 0.09 mm
  track;
- analog differential pairs were routed as unrelated single nets, legs up to 57 mm apart;
- the BGA's supply capacitors sat 6 to 12 mm from the balls they serve;
- op-amp feedback paths and a DAC reference resistor were long.

The cause was the placer, not the router: it put each part's neighbours by net, not by
function, so local edits could not fix it. The board was placed and routed again.

- **Review before you call a routed board done.** Take the layout section of each chip's
  data sheet and the SoC vendor's hardware checklist, item by item, and measure from the
  board file (pcbnew, after a zone fill): per pair the widths, gap, length, skew, vias and
  layers; per switching regulator the switch-node length and width; per supply ball the
  distance to its capacitor; feedback and reference path lengths; tracks left on plane
  layers. Two independent reviewers worked well, one for pairs and fast nets, one for
  vendor guidelines, power and placement.
- **Place by function.** A power stage sits tight round its regulator: switch node short
  and wide, no vias (after the re-placement 0.9 x 0.5 mm). One capacitor per supply ball,
  in a ring at the BGA edge when the board has parts on one side only (3.3 to 4.8 mm
  there). Loads, filters and terminations sit next to the pins they serve (DAC loads about
  2 mm from the balls).
- **Route pairs as pairs**, both legs together (section 9 for the look). Across 28 pairs
  the worst skew fell to 0.23 mm.
- **Turn the review into gates** in the project's check script, so a later run cannot slip
  back: pair width, gap and skew; one capacitor per supply ball within a set distance;
  pin-to-partner distance; switch node within its size with no via; no bottom-side parts
  on a one-sided board; plane layers carrying only their net; a ground via within about
  1 mm of every via on an RF or controlled line (an antenna launch with none within 2.3 mm
  resonated at 9 to 11 GHz; two ground vias at 0.5 mm cured it, `pcb-si`); no via in
  connector contact lands; no dangling tracks or vias. A layout wish the user states becomes a gate too (a
  connector row mirror-symmetric about the board's centre line: every part in the strip
  has a mirrored twin, or it moves out of the strip).
- After a re-placement, list what is left in the same terms: dangling stubs, plane layers
  cut by signal tracks (track length per plane), long reference or clock nets.
- **Silkscreen is part of the review.** A project can carry `silk_overlap`,
  `silk_over_copper` and `silk_edge_clearance` set to ignore, and then DRC 0 says nothing
  about labels. Set those, `text_height` and `text_thickness` to error with the fab's
  minimums (1.0 mm text, 0.15 mm stroke and silk clearance at one fab). Put each designator
  at a legal spot by its own part and hide one that sits nearer another part's courtyard
  than its own (61 of 177 did on one board); the rest go on an assembly drawing. Hide
  fields that print by accident (price, MPN, manufacturer). Group names, such as channel
  names, can sit on the bottom silk by their contacts.
