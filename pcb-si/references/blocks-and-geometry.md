# Blocks and geometry

How to cut a link into blocks, how to describe a block, and how to read the geometry out
of a KiCad 10 board without the GUI. All coordinates in a block spec are KiCad board mm at
one named commit.

## 1. Decomposition

- One block = one discontinuity plus enough straight line on each side for the port mode
  to settle. Put port planes on clean line sections a few mm from the discontinuity; a
  port plane across a pour edge or a via fence gives a wrong port mode.
- Start with the **reference line**: a straight single-ended line and a coupled pair, built
  from bricks on the real stack by script (no import), with the fence vias and the mask
  as the board has them. It proves the stack, the materials and the port set-up against
  the 2D field solver, and its gamma / Zc model every line section in the cascade.
  Script-built geometry carries [ASSUMED] for anything not read from the board (for
  example fence-via pitch); say so.
- Then the **cut-outs** (EDA import): via transition with its return vias, launch at the
  card edge or connector pads, output launch with its lumped parts and jack, and a
  straight **line window** if you need loss per mm on the real copper.
- Pick one representative of each kind (for example the lane with the most vias, the
  longest one, or the one with the tightest launch) and write which one and why.
- Launches with the same signal geometry are not twins when their return vias differ in
  count, distance or the layers they stitch. Run each one, or show that the return vias
  match before one result stands for the others.
- The **cascade** is workstation work: blocks + rebuilt line sections + behavioural part
  models.

### Launch blocks

- Card edge or connector without a vendor model: discrete S-parameter ports (50 ohm each)
  from the pad centre (bottom of the pad copper) down to the top of the reference plane,
  then a multipin waveguide port on the lane a few mm later. Write "no connector model;
  the pads are the port reference" next to every number of that block.

### Output launch with a coax jack

- A full right-angle jack body meshed to about 13 M cells and was dropped. Use a generic
  vertical 50 ohm coax stub (a few mm, PTFE) under a small stand-off, with a coax port on
  the domain face (that face electric, 1.5 mm air on the other side; port frame = coax
  outer radius + about 0.5 mm).
- Coax outer diameter for 50 ohm: `od = pin_d * exp(50 * sqrt(er) / 60)`.
- Above about 3 GHz such numbers depend on the generic body; say so. Replace it with the
  vendor model when the user provides one.
- Lumped parts: `LumpedElement` RLC serial or parallel between two pad points on the
  copper surface. Values are [ASSUMED] unless they come from a datasheet (then
  [datasheet]); a bead can be fitted as R || L || C to its impedance curve.
- **Every two-pad capacitor and resistor inside a cut-out is a lumped part**, found by a
  board probe of the parts in the rectangle. Left out, the decoupling leaves supply nets
  floating and the block rings to the pulse cap. Capacitors of 100 pF and more go in as
  R + L only (a 1 nF series C gave a 100 ns time constant); start the excitation band
  at 0.1 GHz so the DC content of the pulse does not feed their slow L/R loops.
  Inductors, beads and chokes with no part chosen stay open and are listed in the spec
  (`open_parts`).
- **Neighbour nets.** Before solving an as-routed cut-out, list the other nets near the
  RF line (net, edge distance, parallel length) with a board probe. Inside the cut-out
  they end open and resonate: tracks 0.1 to 0.26 mm beside a receive line for 2 to 7 mm
  printed dips of up to 1.4 dB near 4 GHz. Solve a clean variant (RF nets,
  ground and supply planes only) next to the as-routed one to tell the copper's own
  behaviour from the neighbours'.

### Layout what-if without touching the board

CST's PCB database can be edited **before** the 3D import, so a pad or antipad fix can be
tested without a KiCad change (hook function called between `PCB(ldb)` and `import_pcb`):

```python
import cst.eda.pcb_api as pa
from cst.eda.geometry2d import Shape
comp = pcb.component(ref)                      # ref of the part
for ps in comp.padstacks:
    if ps.net.name == net:
        ps.set_pad_geometry(pa.PadType.NONE, [], layers=[pcb.layer('IN1.CU')])  # drop an inner pad
bottom = comp.mount_side == pa.MountSide.BOTTOM
hole = Shape.create_circle((x, y), r)          # enlarge an antipad
lay = pcb.layer('IN1.CU')
lay.subtract_shapes([hole], skip=lay.geo_items(all=True, net=pcb.net(net)))
```

Run it as a `fix` variant (new tag). Once the board carries the fix, a plain re-run of the
block is the fixed launch; the `fix` variant would apply it twice.

## 2. Block spec (keep it as data)

Keep each block in a JSON spec, not in code, so a new commit or a new board only changes
data. Fields that were needed:

```json
{
  "tag": "via_example",
  "commit": "<hash>",
  "nets": ["<P>", "<N>", "GND"],
  "rect_mm": [10.0, 16.0, 20.0, 31.0],
  "ports": [
    {"kind": "multipin", "normal": "y", "at": 20.0, "layer": "F.CU",
     "pins": [["<P>", 13.2], ["<N>", 12.8]], "half_frame_mm": 1.0},
    {"kind": "discrete", "from": "pad centre", "to": "plane top", "z0": 50}
  ],
  "parts": [{"ref": "<C?>", "model": "RLCSerial", "R": 0.05, "L": 0.3e-9, "tag": "ASSUMED"}],
  "density": 1.5
}
```

(The numbers are a format example.) Nets left out of the import still leave their
clearances as voids in the pours; that keeps the real antipads and is intended.

## 3. Reading the board with pcbnew (KiCad 10)

Run with KiCad's own interpreter, isolated, on an archive copy:
`<kicad python> -I script.py <copy>.kicad_pcb ...` (Windows default:
`"C:\Program Files\KiCad\10.0\bin\python.exe"`).
Headless pcbnew is a per-project permission (see `pcb-kicad`); a read-only probe on an
archive copy cannot change the board, but follow the project's rule.

API that worked (internal unit nm; `MM = 1e-6`):

| Need | Call |
|---|---|
| load | `B = pcbnew.LoadBoard(path)` |
| board thickness, outline | `B.GetDesignSettings().GetBoardThickness()`, `B.GetBoardEdgesBoundingBox()` |
| enabled layers | `B.IsLayerEnabled(l)`, `B.GetLayerName(l)` |
| tracks, vias, arcs | `B.GetTracks()`, `t.GetClass()` in `PCB_TRACK` / `PCB_VIA` / `PCB_ARC`, `t.Cast()`; via `GetDrillValue()`, `GetWidth(pcbnew.F_Cu)`, `TopLayer()`, `BottomLayer()`; arc `GetStart/GetEnd/GetMid/GetLength` |
| pads | `fp.Pads()`: `GetNumber`, `GetNetname`, `GetPosition`, `GetSize(pcbnew.F_Cu)`, `ShapeType(pcbnew.F_Cu)`, `GetOrientationDegrees`, `GetDrillSize`, `GetLayerSet().Seq()`, `GetAttribute() == pcbnew.PAD_ATTRIB_PTH` |
| zones | `B.Zones()`: `GetNetname`, `GetLayerSet().Seq()`, `IsFilled()`, `GetLocalClearance()`, `GetZoneName()`, `GetAssignedPriority()`, `HasFilledPolysForLayer(l)`, `GetFilledPolysList(l)` |
| zone area in a rectangle | `GetFilledPolysList(l).CloneDropTriangulation()`, `BooleanIntersection(rect_poly)`, `Area()` |
| refill in memory (not saved) | `pcbnew.ZONE_FILLER(B).Fill(B.Zones())` |
| copper of a net as polygons | `TransformShapeToPolygon(polyset, layer, 0, maxerr, pcbnew.ERROR_INSIDE)` on tracks, flashed via pads (`via.FlashLayer(l)`) and pads (`pad.FlashLayer(l)`); `BooleanAdd`, `Simplify()` |
| polygon read-out | `OutlineCount()`, `Outline(i)`, `HoleCount(i)`, `Hole(i, j)`, `PointCount()`, `CPoint(j)` |
| point tests | `poly.Contains(pcbnew.VECTOR2I(x, y))`, `t.IsOnLayer(l)`, `t.HitTest(p)` |
| net class | `B.FindNet(name).GetNetClassName()` |

Probes that paid off (bundled `scripts/kicad_region.py` does the first two):

- **Region census:** per copper layer, the filled pour area of each net inside the block
  rectangle and the count of tracks, vias and pads per net. It tells you which nets the
  cut-out must include.
  Layer names in its output are the board's own (a renamed layer shows its user name).
- **Items in a rectangle:** tracks (layer, start, end, width) and vias (drill, size) of the
  listed nets. Diff it between two commits to prove a block did not move.
- **Return-via survey:** ground vias within a few mm of a point, sorted by distance.
- **Fill row:** an ASCII row of what covers points along a line per layer (G ground pour,
  Z other pour, T track, V via, `.` nothing). A cheap check of pour edges and antipads at
  a port plane without a GUI.

### Stackup

`B.GetDesignSettings().GetStackupDescriptor().GetList()` raises
`AttributeError: 'SwigPyObject' object has no attribute 'GetList'` in KiCad 10: the
stackup is not wrapped for Python. Read the `(stackup ...)` block of the `.kicad_pcb` as
text (read-only), take it from the IPC-2581 export, or from the fab notes. The CST probe of
the export also lists every layer with elevation and thickness.

### Lengths for the cascade

A cascade needs routed length per lane minus what the blocks already contain. Compute it
with a saved script (per net, per layer, tracks + arcs) and keep its output as
`board/lane_lengths.json`. A survey run once with no saved generator cannot be redone
after a re-route.

## 4. Layer and material names CST sees

A KiCad IPC-2581 export of a 4-layer board came in as `F.CU`, `IN1.CU`, `IN2.CU`, `B.CU`,
`DIELECTRIC_1..3`, `F.MASK`, `B.MASK`, with materials `COPPER` and `VIAS_MATERIAL`. Read the
names from the probe output; do not assume them for another board.
