# The board's 3D from KiCad

Read this for board exports (GLB, STEP, STL), the laminate as a CAD body, part models KiCad
lacks, a module placed around the real board, and the size caps of a board's hub model.

Changing the board or its footprint library is not part of this: that goes through `pcb-kicad`
(Konnect first). Here the board file is only read.

## Read the board from a commit

```bash
COMMIT=<sha>; WORK=$(mktemp -d)
git -C <board repo> archive "$COMMIT" <hw dir> | tar -x -C "$WORK"   # the board as committed
kicad-cli pcb export glb ... "$WORK/<hw dir>/<board>.kicad_pcb"
```

- Why a commit: the layout session may have the board open and a second writer corrupts it;
  an export of uncommitted work cannot be traced; the hub commit can then name the board commit.
- Copy the whole project folder of the commit, not only the `.kicad_pcb`: models referenced
  through `${KIPRJMOD}` or a project library are missing otherwise. kicad-cli then still exits
  0 and only logs `Could not add 3D model for <ref>.` per part (seen on a KiCad 10.0.6 demo
  board copied without its library). Grep the export log for that line.
- In Git Bash on Windows, call `kicad-cli.exe` by its path and hand it Windows paths with
  `cygpath -w` (`"$(cygpath -w "$WORK/<hw dir>/<board>.kicad_pcb")"`).
- Name the state in the output manifest: `<repo> <short sha> (<commit date>): <state>`, with the
  date from `git log -1 --format=%cs <sha>`.

## Exports (kicad-cli 10.0.6)

`kicad-cli pcb export glb|step|stl|ply|brep|xao|stpz|u3d|3dpdf` share one option set (`vrml` has
its own, smaller set: `--units`, `--models-dir`, no copper or finish options); the most useful
options, from `--help` of kicad-cli 10.0.6:

| Option | Effect |
|---|---|
| `--subst-models` | use STEP twins for VRML models (better bodies) |
| `--no-dnp` / `--no-unspecified` | leave out DNP parts / parts without a type attribute |
| `--no-board-body` / `--board-only` / `--no-components` | parts only / board only / board without parts |
| `--include-tracks --include-pads --include-zones` | outer copper (slow on a routed board); add `--include-inner-copper` for inner layers, `--net-filter` to limit by net |
| `--include-silkscreen --include-soldermask` | finish layers |
| `--component-filter "U1,J*"` | only these references (comma list, wildcards) |
| `--user-origin 100x80mm` | origin of the export (default unit mm); otherwise KiCad's (0, 0) |
| `--grid-origin` / `--drill-origin` | use the board's grid or drill origin instead |
| `--fuse-shapes`, `--cut-vias-in-body`, `--fill-all-vias`, `--min-distance` | geometry options |
| `-f` / `--force`, `-o FILE`, `-D VAR=VALUE` | overwrite, output, text variables |
| STEP only: `--no-optimize-step` | skip STEP optimisation |

Recipes:

```bash
K=kicad-cli        # Git Bash on Windows: K="/c/Program Files/KiCad/10.0/bin/kicad-cli.exe"
# parts only, origin at the board centre: seconds
"$K" pcb export glb --subst-models --no-board-body --user-origin <X0>x<Y0>mm -f -o parts.glb <board>.kicad_pcb
# copper and finish without parts: minutes on a routed board, run it in the background
"$K" pcb export glb --no-components --include-tracks --include-pads --include-zones \
     --include-silkscreen --include-soldermask --user-origin <X0>x<Y0>mm -f -o board.glb <board>.kicad_pcb
# light document export (what the hub's own board import runs, per the hammerola skill)
"$K" pcb export glb --subst-models --include-silkscreen --include-soldermask --no-dnp -f -o <board>.glb <board>.kicad_pcb
# a STEP for mechanical work
"$K" pcb export step --subst-models --no-dnp -f -o <board>.step <board>.kicad_pcb
```

A parts-only GLB of a small demo board took about 5 s on a workstation. The sources measured
about 10 s for parts and about 6 min for the routed copper of a dense board.

`kicad-cli pcb render` (PNG or JPEG of the 3D view, `--side`, `--rotate`, `--quality`) exists
in 10.0.6; it was not tried when this was written, so check it stays off screen before relying
on it.

## What a kicad-cli GLB contains (checked on KiCad 10.0.6 demo boards)

- glTF 2.0, y up, metres. With `--user-origin X0xY0mm`: x = (X - X0)/1000, z = (Y - Y0)/1000,
  so the CAD transform is `(gx, gy, gz) -> (1000 gx, -1000 gz, 1000 gy + z0)`.
- One unnamed root node. Its children are one node per part, named by reference (`C1`, `U3`),
  translated to the footprint position at the seat height; and the board layers as meshes named
  `<board stem>_PCB` (the laminate), `<board stem>_soldermask` and `<board stem>_silkscreen`
  (top and bottom as separate meshes).
- The laminate body sits from z = 0 up; in the demo it was 1.51 mm of a 1.6 mm board, with mask
  and silk outside its faces and the top part seat at 1.595 mm. Read your board's numbers from
  its own export; do not assume the nominal thickness.
- Parts whose model does not resolve are simply absent.

`python3 scripts/mesh_bounds.py <board>.glb --items --cad` lists each reference and layer with
its bounds in the CAD frame, which is the fastest check of an export.

## The laminate as a CAD body

A hub build needs at least one CAD body, and the laminate is the one body whose geometry is
exact. Build it from the board file, not from the mesh:

- Outline: Edge.Cuts lines and arcs chained into one closed loop. `scripts/kicad_board.py
  <board>.kicad_pcb --cad --origin X0,Y0 --json board.json` reads outline, holes and footprints
  without KiCad; it exits 1 when the outline does not close.
- Extrude from z0 to the laminate top of the GLB, so the exported mask sits on it.
- Cut the non-plated holes (group by diameter, `pushPoints` + `circle` + extrude through with
  0.1 mm overshoot each side). Leave plated holes of fitted parts filled; leave vias out.
- Check in `checks()`: the outline bounds from the board file equal the GLB laminate bounds
  within 0.05 mm (a stale GLB would put parts on a board they no longer sit on); NPTH holes were
  read; each hole is open (a point at mid-thickness in the hole is not inside the laminate).
- A hand-written outline reader that accepts only straight lines should stop on an arc rather
  than skip it (`assert kinds == ["gr_line"]` in the sources); `kicad_board.py` samples arcs.

## The hub and KiCad boards

The `hammerola` skill describes the hub's own board support: documents in `project.json` (the
hub makes a listed `.glb` from the board of the same name on every push, and refuses a push
when the tree also holds that `.glb`), and a `kicadboard` module that loads a board into
`model.py` in KiCad's STEP frame. Read boards.md there before choosing.

A hub instance may run without its KiCad service: on one hub, a project's `model.py` stated
so, and `kicadboard` could not export the board there (from the sources, not re-checked).
That project committed the GLB and built the 3D from it:

- the laminate as a CAD solid from the board file (above);
- parts, mask and silk from the committed GLB, merged into one mesh per colour ("as the hub's
  own board import does, so a click picks the whole board"), colour = `baseColorFactor` rounded
  to 16 levels per channel as `#rrggbb`;
- a view group with `"whole": True` so the board picks as one part.

Check which case holds before you start: read `hammerola` boards.md, then try the documented
route on a dev build (`hammerola build`) and read the log.

## Splitting a GLB for a model or a web viewer

When the board must appear in another project's model or a web viewer, split it yourself
(needs numpy and trimesh, so it runs on the hub or in a virtual environment; making one is an
install, so ask first):

1. Load the GLB as a scene; for each geometry node apply `TO_CAD @ T_node`.
2. Find each node's side: walk up the parents to a node named by a reference (the footprint
   tells the side), else compare its centroid z with the board mid-plane.
3. Colour: nearest palette entry to the material's `baseColorFactor`.
4. Group by (side, colour), concatenate, merge vertices, one STL per group, plus a manifest.
5. Trim to outward faces for copper, mask and silk: keep faces with normal z > 0.5 above the
   mid-plane and < -0.5 below. Slab walls and faces against the laminate were about three
   quarters of the triangles in the sources (1.1 M copper triangles cut to 334 k).
6. Write `board.json` (outline and holes of at least 0.6 mm, vias left out) and a list of
   footprints without a resolved model, skipping mounting holes and test points.

## Size caps

- Hub build output 512 MB covers every view's tessellation plus all documents. With routed
  copper one heavy view of a dense board was 75-90 MB in the sources; a sixth view failed the
  build until the board meshes were trimmed. Measure a view before adding it; drop views the
  hub camera already gives (top and bottom).
- GitHub stores files up to 100 MB. A GLB with copper can exceed it (86-123 MB in the sources),
  so a GLB that goes to a GitHub mirror stays parts-only and the copper lives in the hub views.

## Part models KiCad does not have

1. Model each missing part in CadQuery in KiCad's 3D-model frame: origin = footprint origin,
   x = footprint x, y = -footprint y, z up from the seat face, mm. Then the STEP drops into the
   footprint's 3D slot with zero offset, rotation and scale.
2. Keep them in one `parts_lib.py`: small helpers (box from corners, cylinder from point and
   direction, hexagon, union) and a table footprint id -> (record key, builder, colour, note
   with maker, part number, size and datasheet drawing revision). `--step DIR` writes
   `<footprint name>.step` per type and prints solid count and bounds per model.
3. Check every model against its datasheet drawing, with the footprint's F.Fab outline as the
   second source. Render PDF pages with PyMuPDF (it needs no `pdftoppm`) and read the
   dimensions. In the sources one checker-plus-skeptic pass found 14 real errors across the
   models (lead lengths, bores, flange and thread proportions, heights).
4. Hand the STEPs to the board owner for the library (`pcb-kicad`); do not edit footprints here.
5. Prove the placement: patch the model paths in a scratch copy of the board, export
   `--component-filter <refs>`, and compare per-reference bounds with your own placement
   `T(X - X0, Y0 - Y, z_seat) . Rz(a) . [Rx(180) bottom]`. The sources matched the top side
   within 0.001 mm; the bottom was 0.085 mm off until the seat height was taken from the export.
   Repeat after any model or footprint origin change.

Model only parts the design really has, at datasheet size; place no filler parts (random SMDs
and transistors) for looks (house rule, `SKILL.md`).

## A module around the real board

To show the board inside its enclosure on the board's hub project:

1. Make the module scene and the board share one frame (the board's CAD frame with the same
   X0, Y0 and z), and prove it: the scene's own board body and the exported laminate must have
   equal bounds (`scripts/mesh_bounds.py a.stl b.stl --compare --tol 0.01`). Then no transform
   is needed.
2. Copy the module's exported records (closed pose and the base parts) into a folder of the
   board project with a small import script that refills the folder whole and writes a
   manifest naming the source project and commit.
3. Drop the duplicates: the scene's own copy of the board and of every part the real board
   brings (its connectors, their contacts). When a role mixes them with real module parts, split
   by colour.
4. Leave exploded poses and system views in the module project; copying them added tens of MB.
5. Add `module` and `module-inside` views after the existing ones; keep the existing views.
6. Look at a dev build from two angles and check the fits that matter (card edge in the real
   connector, panel nuts on the real jacks, standoffs reaching the board).
7. Re-run the import after every new module export, so the board project follows the design.

## A case or board fitted to a vendor board

For a board you did not draw (an evaluation board, an add-on card):

- Take the outline, holes and part positions from the vendor's CAD package when there is
  one (an Allegro / ODB++ zip among the board's design files). In ODB++,
  `steps/<step>/layers/comp_+_top/components` lists the parts (`CMP <pkg> x y rot mirror
  ref ...`, `comp_+_bot` the bottom) and `steps/<step>/eda/data` the package boxes (`PKG
  <name> <pitch> xmin ymin xmax ymax`). Rotation is clockwise, a mirrored part flips x
  first, and the units were inches. Keep the reader as a small script in the project and
  check two numbers against the user guide.
- Heights are not in ODB++: mark every height an estimate and name the ones that decide
  the fit (a fan heatsink, a cage) for the user to measure.
- Vendor CAD files stay out of git (licence): cite the package and its revision in the
  README and keep the zips local.
- A drawing of another revision is not the board in hand. Three revisions of a card-mounted
  board were drawn from the vendor's drawing of one revision; the card in hand, one
  revision later, kept the outline and holes but moved the connectors (pitch 8.09 against
  9.10 mm), and a 15 mm mismatch on a scaled photo had been put down to the photo. Confirm
  the revision first. When a photo scaled on a known pitch (edge fingers, a header)
  disagrees, believe the photo until the user measures, and keep the fit parametric (one
  script redraws for a measured span).
- A registered photo gives relative positions well and absolute ones poorly: pitch and
  part-to-part spacing to about +-0.03 mm, positions against the mounting holes only to
  about +-1.5 mm. Place by the relative features and hold the fab for a pad survey. A part
  on no photo (0 ohm links under a heatsink) is found by continuity from the IC pin on the
  unpowered board; OCR of each photo at three rotations reads the silkscreen labels for
  the search.
- A printed part larger than the bed: ask what it must cover before splitting it. Covering
  only the board's components turned a case of two pieces per part into one piece each,
  with an open bay for the add-on cards.
