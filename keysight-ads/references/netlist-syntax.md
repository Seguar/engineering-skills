# ADS netlist syntax for headless transient work

Everything here was seen in netlists that ran in hpeesofsim (ADS 2027), or in the
translator's own output. It is the subset those netlists used, not the full language. For
anything else, generate a schematic netlist from ADS (see `gui-evidence.md`, headless
workspace) or check the Keysight documentation, and prove it on a smoke run.

## General form

| Item | Form | Note |
|---|---|---|
| Comment | `; text` | whole line |
| Instance | `Type:Name node1 node2 ... Param=value ...` | ground is `0` |
| Model card | `model NAME Diode Is=.. Rs=.. ...` | instance: `NAME:D1 anode cathode` |
| Continuation | trailing ` \` | a long `pwl(...)` over many lines parsed fine (3.6k-line test) |
| Include | `#include "<work>/<dir>/<file>.net"` | absolute path with forward slashes (`<work>` as `C:/...`), file must be on the server |
| Units | `R=1000 Ohm`, `C=1 pF`, `C=1p`, `StopTime=10 nsec`, `MaxTimeStep=5 psec`, or plain `5e-9` | |
| Case | names are case-sensitive | `L=LX1` does not find `lx1=` |
| Reserved | `pi` | a subcircuit parameter named `pi` must be renamed |
| Options | `Options ResourceUsage=yes UseNutmegFormat=no TopDesignName="x" Temp=27 Tnom=27` | `ResourceUsage=yes` prints the stopwatch block; `TopDesignName` names the `<x>_data\` folder |

Write files with `\n` line ends from a generator, never by hand-editing a large netlist.

## Sources

```
V_Source:V1 n1 0 V_Tran=pwl(time, 0,0, 1n,0, 1.01n,1, 10n,1)   ; time/value pairs
V_Source:Vd dd 0 Vdc=0.1                                        ; DC
```

The parameter is `V_Tran`. `Tran=` is accepted with a warning and ignored, leaving a dead
source (see the traps table in SKILL.md).

## Passive and line elements

```
R:R1 a b R=50
L:L1 a 0 L=1n
C:C1 a 0 C=25.33p InitCond=1          ; initial voltage, needs UseInitCond=yes on Tran
TLIN4:T1 a 0 b 0 Z=50 E=(1e-10)*360 F=1
```

`TLIN4` is an ideal 4-terminal line: `Z` ohms, electrical length `E` in degrees at
frequency `F` in Hz. With `F=1`, `E = delay_s * 360` gives the delay directly (a smoke run
reproduced the set delay to 0.01 ps). Unlike a lossless SPICE `T` line, it holds a DC
value without drift (`crosscheck.md`).

## Behavioural sources (SDD)

Symbolically defined device; ports are node pairs, `_v1`, `_v2` are the port voltages.
`F[k,0]=expr` defines port k implicitly (expr = 0); `I[k,0]=expr` defines its current.

```
; SPICE  B1 out 0 V={tanh(V(x))}    (and E1 out 0 VALUE={...})
SDD:B1 out 0 x 0 F[1,0]=(tanh(_v2))-_v1 I[2,0]=0
; SPICE  E1 out+ out- ctl+ ctl- 10        (VCVS; port 1 = control, port 2 = output, as spicetoads writes it)
SDD:E1 ctl+ ctl- out+ out- I[1,0]=0 F[2,0]=(10*_v1)-_v2
```

Conditionals: `if(_v2<0) then (-1) else (1) endif`. `I[2,0]=0` makes a port draw no
current.

## Semiconductors

```
model DX Diode Is=1e-14 Rs=1 N=1 Cjo=1p Vj=0.7 M=0.5 Eg=1.11 Xti=3 Bv=100 Ibv=1e-10 Tt=0 Nbv=1 Tnom=27
DX:D1 a k Temp=27
```

(values here are placeholders.) SPICE `.model X D(...)` maps parameter by parameter:
IS->Is, RS->Rs, N->N, CJO/CJ0->Cjo, VJ->Vj, M->M, EG->Eg, XTI->Xti, BV->Bv, IBV->Ibv,
TT->Tt. Set `Nbv=1` (the SPICE default) and `Tnom=27`, `Temp=27` explicitly.

## Currents

- Source currents are saved by default as `V1.i` (negative while the source delivers
  current, SPICE convention).
- Current through a branch: insert `Short:Id a b Mode=0 SaveCurrent=yes`; it appears as
  `Id.i` and can be named in an OutputPlan as `CurrentName[1]="Id.i"`.

## Subcircuits

```
define amp ( in out vcc vee )
  R:R1 in n1 R=100
  ...
  gain=10                     ; local parameter line
end amp
amp:X1 a b vp vn  par=value
```

Write local parameter lines without a leading blank where the translator put them at the
end of a block (hpeesofsim rejected two such lines; the same form at the top of a block
was fine). Subcircuit nodes appear in results as `X1.node`. Check the pin order against
the reference copy of the model: vendor files and simplified copies can differ.

## Output control

```
OutputPlan:Plan1 Type="Output" UseNodeNestLevel=no UseEquationNestLevel=no UseSavedEquationNestLevel=no UseDeviceCurrentNestLevel=no UseCurrentNestLevel=no NodeName[1]="n4" NodeName[2]="n5"
Tran:Tran1 ... OutputPlan="Plan1"
```

- Without a plan: every node voltage, every source current, `time` and `tranorder`
  (integration order per step).
- With a plan named by the analysis: exactly the listed nodes (no source currents) plus
  `time`, `tranorder`. A plan the analysis does not name is ignored.
- A listed node that does not exist gives a warning, and the vector is simply missing.

## Transient analysis

```
Tran:Tran1 StartTime=0 StopTime=50 nsec MaxTimeStep=1 psec IntegMethod=0 OutputPlan="Plan1"
Tran:Tran1 ... IntegMethod=1 MaxGearOrder=2 UseInitCond=yes
```

| Parameter | Meaning (as observed on ADS 2027) |
|---|---|
| `MaxTimeStep` | step ceiling; match it to the SPICE `tstep` when comparing. `TimeStep` does not exist |
| `IntegMethod` | integer. 0 = trapezoidal (the default); 1 = Gear (with `MaxGearOrder=2`); 2 gave results bit-identical to 1. A string is a fatal error |
| `UseInitCond=yes` | honours `InitCond` on capacitors |

The DC operating point is solved first. "Pt DC convergence is used." with lines like
`t=2.796e+10` and `dcSourceLevel=1.000000e+00` is ADS's pseudo-transient DC solver, not
an error. Progress lines: `t=2.994e-08   47%  0:02 remaining`.

## SPICE line -> ADS line (hand translation table)

| SPICE | ADS |
|---|---|
| `R1 a b 1000` / `L` / `C` | `R:R1 a b R=1000` / `L:` / `C:` (values copied; those netlists only used the suffixes f, n, p, which parse the same in both tools; prove any other suffix on a smoke run) |
| `T1 a 0 b 0 Z0=50 TD=100p` | `TLIN4:T1 a 0 b 0 Z=50 E=(100e-12)*360 F=1` |
| `D1 a k DX` + `.model DX D(...)` | `DX:D1 a k Temp=27` + `model DX Diode ... Nbv=1 Tnom=27` |
| `B1 o 0 V={expr(V(x))}` | `SDD:B1 o 0 x 0 F[1,0]=(expr with _v2)-_v1 I[2,0]=0` |
| `E1 o+ o- c+ c- g` | `SDD:E1 c+ c- o+ o- I[1,0]=0 F[2,0]=(g*_v1)-_v2` |
| `V1 a 0 DC 1` / `PWL(...)` | `V_Source:V1 a 0 Vdc=1` / `V_Tran=pwl(time, ...)` |
| `I1 a b DC x` | spicetoads keeps the node order; check the sign on a smoke run |
| `X1 ... vendor_part` | the vendor's ORIGINAL model through spicetoads (`vendor-models.md`), `#include`d |
| `.tran tstep tstop` | `Tran:Tran1 StartTime=0 StopTime=tstop MaxTimeStep=tstep` |

A translator function should raise on any line it does not know ("untranslated line"),
never pass it through silently.
