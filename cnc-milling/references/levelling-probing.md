# Levelling, the Z probe and depth faults

Depth for the levelling section of `SKILL.md`. Copper is 18-35 um thick; a bowed blank,
a dirty probe or a Z0 in the wrong place each cause errors of that size or larger.

## 1. How a height map works

- The controller probes a grid over a rectangle and corrects Z while cutting, by
  interpolating between the grid points (bilinear on Makera / Carvera firmware).
- The map is **relative to its first point**, the path origin (lower-left of the cuts).
  Z0 must be probed at that same point; a Z0 probed elsewhere shifts every depth by the
  copper height difference between the two points.
- The map corrects only inside the probed rectangle: it must cover every cut.
- Probe a fresh Z0 with every map. A map without a fresh Z0 is relative to a stale zero.
- Spacing about 10 mm or less (9 x 9 points for a 60 x 50 mm area, 15 x 15 only on a
  whole 100 x 150 mm blank). On a curved edge, interpolation between points 4 mm apart
  can still be off by about 0.007 mm.
- Clearance height between points: 2 mm on a flat blank with nothing above it.

## 2. Hold the blank flat

| Hold | Result |
|---|---|
| Tape only at the edges | the sheet came loose and bowed above the probed surface; depths wrong, tips broke |
| Tape across the whole back, pressed down | even grooves, depth row split cleanly |
| Vacuum bed with suction on for the whole job | flat, if suction does not drop during probing and tool changes |
| Reused, bowed sheet with its own map | real depth still varied 0.04-0.05 mm over 15 mm |
| Work near a lifting edge | 25-30 um depth spread within 6 mm under one map |

Press the middle of the blank before probing: it must not spring (a loose sheet can also
give under the probe and read low). Keep fine work away from edges that lift.

## 3. Probe hygiene

- A grain of FR4 dust or a copper chip in the stylus seat made a wired pressure probe
  read about 0.085-0.09 mm high. The error came and went over runs of touches, so the map
  got steps that the correction turned into 0.09 mm depth errors: no cut in places, glass
  in others.
- Before every levelling run: blow out the probe where the stylus enters the body,
  rocking the stylus gently; vacuum the area to be probed; wipe residue off the copper.
  One reading beside an earlier cut once accounted for most of a map's spread; cleaning
  the surface halved it.
- After cleaning, 25 touches within 1 mm repeated to about 0.005 mm, and a 70 x 35 mm map
  was a smooth 0.07 mm tilt.
- After a crash the probe may stay unreliable (dust pushed in, a sticking pin). Two maps,
  cleaning, two maps again; replace it if they still scatter by 0.03-0.05 mm.

## 4. Read the map before cutting

| Map shows | Meaning | Do |
|---|---|---|
| Neighbours a few um apart, a smooth tilt | good | cut |
| A step of about 0.09 mm that drops back, or a run of points offset as a block | dirt in the probe | stop, clean the probe, probe again |
| A smooth rise towards one edge or corner | the blank lifts there | hold it down, or keep work away from that edge |
| Two maps differ by more than 0.01 mm somewhere | the probe does not repeat well enough for a 0.03 mm depth | clean and repeat; do not cut fine work |

A single "largest step" number cannot tell a lifting edge from a probe fault: a smoothly
curved board can exceed a step limit at a corner. Look at the shape. A useful automatic
gate scores noise (deviation from a smooth surface) and the largest neighbour step, and
pauses for a human when either is high.

## 5. Uniform depth faults

| Symptom | Cause | Check |
|---|---|---|
| Every depth off by the same amount, map fine | Z0 probed away from the path origin | probe offset 0, 0 relative to the path origin |
| The whole path runs in the air (or too deep), two maps agree | the Z0 chain: the probe sets Z0 on copper, the bit's length comes from the tool sensor; a probe whose pin gives way by different amounts on each puts Z0 off the copper | touch the bit off on the copper with a meter (continuity, slow descent); replace a suspect probe |
| A new bit cuts like a 1 mm flat at shallow depth | the tip broke before its length was measured, or a wrong tool was fitted | look at the tip under a loupe before the job; one sensor touch did not blunt a new bit |
| Tool lengths of ring-seated bits differ by 0.01-0.025 mm | normal stick-out repeat with depth rings | none; the machine measures each bit |

## 6. Moves and limits around levelling

- **Hand moves:** retract vertically into the verified top travel band, move XY there,
  descend only over the work. Work Z5 is only 5 mm above the board; outside the board it
  can be below the tool sensor, fences, rulers and screw heads. The park position after a
  job can sit a millimetre or so from the tool sensor.
- **Soft limit with an active correction:** the top of travel is a soft limit, and a
  positive levelling correction can push even a machine-coordinate move past it, so the
  retract ends in an alarm. Leave headroom below the top (a retract to 3 mm under the top
  limit worked where 1 mm failed). During such an alarm the machine may report the
  requested position while the tool is still low: check clearance by eye.
- **The correction survives homing** on Makera firmware. A map cached by another program
  can outlive the controller's grid. Check which map is active before travel or another
  levelling run.
- **A tool-check or probe-test file** must call a tool number that is not active, or it
  runs with the old tool's length (see `makera-carvera.md`).
