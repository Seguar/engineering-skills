# PCB lines and S-parameters in ADS (netlist path)

Read this when you simulate controlled lines, a stackup check or a routed channel in
ADS. Tested on ADS 2027 (`hpeesofsim` on the server): 59 decks, made up of the
smoke rungs, 1 mm line coupons on several fab stackups, and routed-channel cascades. ADS
agreed with an independent 2D finite-difference solver within 5 % on 77 line and stack
rows.

## Netlist forms

```
Options ResourceUsage=yes UseNutmegFormat=no
model Sub MSUB H=0.1 mm Er=4.0 T=0.035 mm Cond=5.8e7 TanD=0.02
MLIN:X1 p1 p2 Subst="Sub" W=0.2 mm L=1 mm
Port:P1 p1 0 Num=1 Z=50 Ohm
Port:P2 p2 0 Num=2 Z=50 Ohm
S_Param:SP1 CalcS=yes SweepVar="freq" SweepPlan="S1"
SweepPlan:S1 Start=0.1 GHz Stop=10 GHz Step=0.1 GHz
```

- A substrate is a model: `model <name> <type> ...`. Every line element points at it with
  `Subst="<name>"`. A `Subst` that names an undeclared model fails during flattening, and
  the log can still end "Simulation finished". Judge it with `scripts/ads_log_check.py`
  or `scripts/sp_raw.py`.
- One deck can hold several coupons, one per net class, each with its own ports. Every
  port needs a unique `Num`. For a pair, give each leg half the differential target
  (`Z=42.5` for 85 Ω), so the differential reference equals the target.
- A multilayer cross-section uses `Substrate` + `PC_Line`. Example: an offset stripline
  pair, conductors on layer 2 of 3:

```
model Sub1 Substrate N=3 Er[1]=4 H[1]=.12 mm TanD[1]=.02 Er[2]=4 H[2]=.15 mm TanD[2]=.02 T[1]=.015 mm Cond[1]=5.8e7 LayerType[1]="ground" T[2]=.015 mm Cond[2]=5.8e7 LayerType[2]="signal" T[3]=.015 mm Cond[3]=5.8e7 LayerType[3]="ground"
PC_Line:X p1 p2 p3 p4 Subst="Sub1" N=2 Length=1 mm W[1]=.09 mm W[2]=.09 mm S[1]=.15 mm Layer[1]=2 Layer[2]=2
```

## Which element for which geometry

| Geometry | Element on substrate | Geometry inputs |
|---|---|---|
| Open microstrip; edge-coupled microstrip pair | `MLIN`, `MCLIN` on `MSUB` | W, L, pair gap S; H, T, Er, Cond, TanD on the substrate |
| Grounded coplanar (CPWG) | `CPWG` on `CPWSUB` | W, G to each side ground, L; substrate H and T |
| Centred stripline; same-layer pair | `SLIN`, `SCLIN` on `SSUB` | W, L, pair S; plane spacing B on the substrate |
| Offset stripline | `SLINO` on `SSUB` or `SSUBO` | W, L, S |
| Broadside or laterally offset coupled stripline | `SOCLIN` | W, WO, S, L; the conductors may be on different layers |
| A conductor at its real height in a stack, coated surface lines, pairs at any height | `PC_Line` on `Substrate` | N, Length, indexed W, S, Layer; indexed H, Er, TanD, T, Cond, LayerType |

Keysight's installed component documentation and `hpeesofsim -help` list the parameters.

- `SCLIN` ignores the `SSUBO` offset in circuit analysis. For a pair that is off centre
  between its planes, use `PC_Line` with the real stack. An unused signal layer then
  becomes a dielectric interface.
- Solder mask: `PC_Line` models a flat coat up to a set height above the foil. A
  conformal-mask 2D solver puts less mask between the traces, and the fab's calculator
  adds an etch taper and its own outer foil thickness. Give the mask model with each
  number. Bare `MLIN` / `MCLIN` runs show how much the coat moves the result. A fab
  impedance coupon settles what is left.
- Microstrip or CPWG: decide per section from the routed copper, using the distance from
  the trace edge to ground fill at the section midpoint. No ground within a few widths
  means microstrip. Ground on both sides at similar gaps (within a factor of two) means
  `CPWG` with the mean gap. Asymmetric side ground stays an approximation: say so.

## Pin order: prove it before reducing

- `MCLIN` and `PC_Line` with N=2 number their pins around the perimeter: pin 1 goes
  through to pin 4 (line 1), pin 2 to pin 3 (line 2). The near end is (1, 2) and the far
  end is (4, 3). Wire them as `MCLIN:X n_near1 n_near2 n_far2 n_far1`. The S2 smoke rung
  proved this for `PC_Line` on ADS 2027. For `MCLIN` the evidence is that its pairs matched
  the 2D solver.
- For any 4-port element you have not used before, run a low-frequency through test
  first (|S| of the through path close to 1) and set the port map from it. A wrong pin
  order gives plausible mode impedances that are wrong.

## From S to Z0 and gamma (coupon method)

- Simulate a short uniform coupon (1 mm) with ports at a nominal reference. A short
  coupon avoids phase wrap over a 10 GHz sweep.
- ABCD from a reciprocal two-port with equal references z0:
  `B = z0((1+S11)(1+S22) - S12 S21) / (2 S21)`,
  `C = ((1-S11)(1-S22) - S12 S21) / (2 S21 z0)`,
  `Zc = sqrt(B/C)` (take the root with a positive real part),
  `gamma = acosh((1 - S11 S22 + S12 S21) / (2 S21)) / L`.
  Loss in dB per unit length is 8.686 Re(gamma).
- Pairs: order the four ports (near1, near2, far1, far2) and apply the power-normalised
  mixed-mode transform. The differential reference is twice the per-leg reference and the
  common reference is half of it (100 Ω and 25 Ω for 50 Ω legs). Report Zdiff and Zcomm at
  one stated frequency (for example 1 GHz).
- Check every S matrix for reciprocity (S equals its transpose within 1e-5) and passivity
  (largest singular value at most 1.002), check that the frequency grid is the requested
  one, and check that the log is clean.

## Routed channels as a cascade

- Read the routed geometry from the board: layer, width, length and gap per section, and
  the via path. Build each leg in electrical order through its layer changes. Model a pair
  as coupled sections over its common parallel length, and bends, unequal widths and
  fanouts as single lines.
- A through via needs a model. A nominal pi (series L per mm of traversed depth, shunt C
  split between the ends) is an assumption: tag it so and run a ±25 % sensitivity on L and
  C. If the sensitivity moves a verdict across its limit, the verdict needs a 3D
  extraction (`pcb-si`) and a measured launch.
- Prove your own ABCD cascade first: it must reproduce the nominal ADS reflection. Only
  then vary the parasitics with it.
- Pads, connector bodies, part parasitics, via stubs, return-path breaks and coupling to
  other nets are outside this model. Say so in the report, and state that limits nobody
  approved are proposals.

## The raw file of an S-parameter run

- `spectra.raw` holds a text header (the variables `freq`, `S[i,j]` and `PORTZ[i]`, each
  with `type=`), the marker `Binary:8:GFEDCBA@` and a newline, then one record per
  frequency: every variable as little-endian complex128, then one newline byte. The data
  ends with `#\n\n`. If the `#` is missing, or the length is not a whole number of
  records, the run did not finish.
- `scripts/mds_raw.py` reads real (transient) data only. `scripts/sp_raw.py` reads this
  complex layout, checks it, and returns `freq` and `S[f, i, j]`.

## Run mechanics that held

- Use a fresh remote folder per job, and check that no other session's `hpeesofsim` is
  running before you start (the server is shared). Two jobs in parallel were fine.
- Compare the remote netlist hash with the local one for every deck you keep.
- Fetch `.out`, `.err`, `spectra.raw` and the stopwatch time, then remove the remote
  folder.
- Timing: about 10 s for a coupon deck and 15-16 s for a 4-port smoke rung, mostly
  start-up.
