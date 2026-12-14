# Stackup and controlled impedance

Read this when you choose a stack, size a controlled-impedance line, or write the
impedance request for the order.

## Choosing the stack

- Use one of the fab's published stackups and copy its id exactly from the fab's stackup
  page into the notes (JLCPCB ids start with `JLC`, then layer count, thickness code and
  prepreg type). Until the order
  captures it, an id read from the fab's page is a candidate, not a production stack.
- Enter the stack in KiCad's Board Setup (thickness, material, er, loss tangent per
  layer) through `pcb-kicad`, so DRC and the solver use the same numbers.
- Check that the board file really holds the stack: a native `(stackup ...)` block, not
  only a title block or a fab note. Importers (IPC-2581, field solvers) read only the
  native block (`pcb-si`). Compare every dielectric with the fab's template: thickness, er,
  and core or prepreg. A note copied from an older template carries stale er values, and
  the type fields can run core / prepreg in the wrong order.
- **Choose the template before you fix the widths.** At the same finished thickness, more
  layers means thinner dielectrics, the outer one included. An outer 50 Ω width taken from
  a 6-layer 0.8 mm stack came out near 38 Ω on every 8-layer 0.8 mm template of the same
  fab. Re-size every controlled class when the layer count or the template changes.
- Thin boards: suffixed variants of one template can differ in finished thickness (0.76 to
  0.85 mm in one 8-layer 0.8 mm family), so pick by the stated finished value. A card-edge
  connector can need a tighter range than the fab's tolerance (an M.2 card wants
  0.8 +-0.08 mm at the fingers; a fab may give 0.7-0.9 mm). Put the allowed finished range
  at the fingers in the order notes and get the fab's agreement.
- A symmetric stack gives the same impedance on the top and bottom outer layers; say so
  in the note, it halves the work.
- Cost options that ride on the stack (layer count, finish, via covering) are the user's
  decision. Give the price delta of each; for JLCPCB see `pcb-fab-jlcpcb`. A request for
  the cheapest stackup is a typical answer; it does not override a finish the fine-pitch
  pads need, so present that conflict instead of resolving it.
- **A layer cut is a redesign.** Taking a routed 6-layer board to 4 layers took: a solid
  ground plane right under the outer layer's controlled lines (gaps only at pad entries
  and the board edge), the supplies as separate copper regions on one inner layer, the
  displaced routing on the bottom layer, the controlled widths re-sized for the thinner
  dielectric; then DRC, unconnected and schematic parity at zero, the IR drop per rail
  again (on one board the worst rail went from 1.17 to 1.81 % of a 2 % budget), the
  return-path picture and the board's simulations. Price both stacks with the same
  options (via fill, inner copper weight): fewer layers can cost more. Keep the original
  as the board of record until the user picks.

## Sizing a line

Get each width from a field solver for the chosen stack, not from a table or a rule of
thumb. Two routes exist, and a third can cross-check them; record which you used.

1. **Own 2D solver** (`scripts/zsolve.py`, outer-layer lines):

   ```
   python3 scripts/zsolve.py --h 0.20 --er 4.3 --t 0.035 check --w 0.36
   python3 scripts/zsolve.py --h 0.20 --er 4.3 --t 0.035 single --w 0.30 --gap 0.20
   python3 scripts/zsolve.py --h 0.20 --er 4.3 --t 0.035 diff --w 0.22 --s 0.20 --gap 0.20
   ```

   (made-up example numbers, not a recommendation; take h, er and t from the fab's
   stackup page for the chosen id). `--h` is the dielectric
   between the line and its reference plane, `--t` the outer copper, `--mask-t` /
   `--mask-er` the solder mask (default 0.010 mm, er 3.8). `single` without `--gap` is a
   plain microstrip, with `--gap` a coplanar waveguide with ground (CPWG); `diff` gives
   Zdiff, Zcomm, Zodd and Zeven. Every command prints bare and with-mask results.
   `check` compares the solver with Hammerstad-Jensen for a plain microstrip without mask;
   run it first on every new stack. The cell size `--d` (default 0.005 mm) sets accuracy
   and time: at 0.010 a call takes seconds, at 0.005 about three minutes.
   Size at 0.010, then confirm the final geometry once at 0.005 to see the result settle. In earlier use
   the solver read 2-3 % below Hammerstad-Jensen on the check case; state the offset you
   measure in the note and correct the conclusions by it.

2. **The fab's calculator.** JLCPCB's impedance calculator models a trapezoid trace (top
   narrower than the bottom by an etch increment) and a conformal mask with its own
   thickness over substrate, over trace and between traces. Its inner-layer convention
   splits the dielectric into the core under the trace and the prepreg plus trace
   thickness on the other side. Re-check your geometries there at order time even when
   you sized them with the solver; the fab controls to its own model.

3. **A circuit simulator's line models**, as an independent check: ADS `MLIN`, `MCLIN`,
   `CPWG` or `PC_Line` on the real stack (`keysight-ads/references/lines-sparams.md`).
   In one study ADS agreed with a 2D finite-difference solver within 5 % on 77 rows. The
   mask models differ: a flat coat in ADS, a conformal coat in the solver, an etch taper
   in the fab's calculator. Name the mask model with each number; a fab impedance coupon
   settles what is left.

What the solver does: quasi-static finite-difference Laplace on a uniform grid with
red-black over-relaxation; capacitance from field energy with and without dielectric;
Z = 1 / (c * sqrt(C * C_air)). Rectangular trace, conformal mask, reference plane as the
bottom boundary, box grounded far away. It is good to about the Hammerstad-Jensen
agreement it prints, well inside a usual +-10 % fab tolerance; it has no frequency dependence, no roughness, no etch trapezoid.
For launches, via transitions and anything 3D, use `pcb-si`.

## What to check per controlled class

- The geometry as routed (the board's net-class width and gap), bare and with mask.
- The routed copper per layer, not only the net class. List every segment of each
  controlled net with its layer, width and length. A line that changes layer can keep its
  outer width on an inner layer, where it is far off target: an outer 50 Ω width gave
  about 38 Ω as stripline in one 6-layer stack. In one review, two short stubs like that
  were the only real inner-layer fault. After the fix, a per-layer width rule in the
  `.kicad_dru` keeps it from coming back (`pcb-kicad`, custom rules).
- The gap of each pair as routed, not only the class gap, above all after a stack change
  re-spaced the pairs. Uniform coupons do not prove the routed pairs. On one re-spaced
  board, all 20 coupons passed. Only about 30 % of the analog pair copper held the nominal
  gap: fan-outs, length-match bends and feedback branches kept their own spacing. Local
  Zdiff ranged about 70-109 Ω on the analog pairs and 69-97 Ω on PCIe. Report the share
  of each pair at the nominal gap and the local Zdiff range, and judge them against the
  signal's band. On that board it was harmless for the analog pairs, which carry less
  than 100 MHz.
- Coplanar pour pulled back or absent: a CPWG whose side ground goes away becomes a plain
  microstrip and its impedance rises. Solve that case and say whether the routing keeps
  the pour at the designed gap.
- For pairs: the pour at the designed gap, at a larger gap, and absent. A pour beside an
  edge-coupled pair moves Zdiff only a little, because the odd-mode field sits between
  the two lines; a pour beside a single-ended CPWG moves it a lot.
- That the reference plane under every controlled line is solid (no split, no power
  island) on the adjacent layer.

## Stackup-note template

```
# Stackup and controlled impedance (<fab> <stack id>)

## Stackup
| layer | KiCad | use | thickness | material | er | tan d |

## Impedance per net class
| class | nets | geometry (mm) | target | computed, bare | computed, with mask |

## Checks
| case | result |
(pour pulled back / no pour / plain microstrip; solver vs Hammerstad-Jensen)

Solver: <scripts/zsolve.py or fab calculator>, grid <d>, accuracy statement.
Re-check in the fab calculator at order time: <done date / open>.

## Impedance request (order remark)
Order with impedance control and this table, re-checked in the fab calculator for <stack id>
(outer layer, coated):
<target> <structure> w <w> / gap or s <g>, layers <L1, Ln>, reference <L2, Ln-1>; ...

## Rules that go with the stack
| class | track | clearance | via d / drill |
```

Keep the "rules that go with the stack" table in step with the board's net classes; a
width changed in KiCad without re-solving is the usual drift.
