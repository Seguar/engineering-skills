# Coordinate frames and transforms

Read this before any placement, import or export, and to write a project's frames block.
Placement bugs in the sources this skill was distilled from were frame bugs, every time: a
card built as the mirror image of the real one, a y-down board read as y-up, a GLB in metres
read as millimetres. A written frame plus numeric proof prevents all three.

## Write a frames block first

Put it at the top of the generator (docstring) or in `<project>/notes/frames.md`, and link it
from the project map. Template:

```text
Frames of <project> (units mm unless stated; right-handed unless stated)

SCENE   x right seen from the FRONT, y up, z toward the front.
        Origin: bottom centre of the enclosure envelope. Used by: generator, web page, viewer.
CAD     z up, front at -Y. Origin: <same point / other>. Used by: hub model.py, STEP exports.
        SCENE -> CAD: +90 deg about X, (x, y, z) -> (x, -z, y).
BOARD   KiCad: X right, Y down (screen), angles counter-clockwise on screen, origin = sheet corner.
        BOARD -> CAD: x = X - X0, y = Y0 - Y, z = z_board_bottom (+ thickness for the top face).
        X0, Y0 = <values> (<why: board centre / mounting hole 1 / ...>), z_board_bottom = <value>.
GLB     kicad-cli export: y up, metres, x = (X - X0_user)/1000, z = (Y - Y0_user)/1000.
        GLB -> CAD: (gx, gy, gz) -> (1000 gx, -1000 gz, 1000 gy + z_board_bottom).
MODEL   KiCad 3D-model frame of one footprint: origin = footprint origin, x = footprint x,
        y = -footprint y, z up from the seat face, mm.
Native  (only if a sub-assembly is built in a convenient frame) how it maps to SCENE, and the
        named functions that convert it.
Proof   which body is compared in which two models, and the numbers that must agree.
```

Rules for the block:

- State units and handedness for every frame. A frame without them is not written down.
- Convert only through named functions (`to_cad()`, `board_to_scene()`), never with inline
  arithmetic scattered through the code. One place to fix when a frame turns out wrong.
- Write labels, notes and part ids in physical terms ("rear panel", "connector side"), not in
  the build frame's axes, so they stay right when a frame is corrected.
- Keep it in step: when an origin or a reflection changes, change the block in the same commit.

## The frames in detail

| Frame | Axes | Unit | Origin | Where it comes from |
|---|---|---|---|---|
| Web scene (three.js) | x right seen from the front, y up, z toward the viewer at the front | mm by convention | bottom centre of the box | the page's own convention |
| CAD / hub | z up, front at -Y | mm | fixed by the project | CadQuery and the hub viewer are z-up |
| KiCad board | X right, Y down, angles CCW on screen | mm | sheet corner (or the drill / grid origin in exports that ask for it) | the `.kicad_pcb` file |
| KiCad 3D model | x = footprint x, y = -footprint y, z up from the seat face | mm | footprint origin | what the footprint's 3D slot expects with zero offset, rotation and scale |
| glTF / GLB | y up, z = KiCad +Y direction | metres | `--user-origin` if given, else KiCad's (0, 0) | glTF convention plus kicad-cli |
| KiCad STEP export | x = KiCad x, y = -KiCad y, z = 0 at the laminate bottom | mm | as the export options set it | the hub's `kicadboard` uses this frame too (see `hammerola` boards.md) |

Checked on a KiCad 10.0.6 demo export (`pcb export glb`, no `--user-origin`): a footprint at
KiCad (110.49, 78.867) became a GLB node translated to (0.11049, seat height, 0.078867), and
the laminate mesh spanned the Edge.Cuts bounds exactly after the GLB-to-CAD transform below.

## Transforms

```text
scene -> CAD        (x, y, z) -> (x, -z, y)                       a proper rotation (+90 deg about X)
CAD -> scene        (x, y, z) -> (x, z, -y)
KiCad -> CAD        x = X - X0,  y = Y0 - Y,  z = z_seat
KiCad -> scene      x = X - X0,  y = z_seat,  z = Y - Y0          (CAD -> scene applied to the line above)
GLB -> CAD          (gx, gy, gz) -> (1000 gx, -1000 gz, 1000 gy + z0)
                    as a 4x4: [[1000,0,0,0],[0,0,-1000,0],[0,1000,0,z0],[0,0,0,1]]
pad in a footprint  X = fx + px cos a + py sin a,  Y = fy - px sin a + py cos a
                    (footprint at (fx, fy, a), pad at (px, py) in footprint coordinates)
part on the board   T(X - X0, Y0 - Y, z_seat) . Rz(a) . [Rx(180) for a bottom-side part]
```

- The pad formula is a counter-clockwise rotation about +z in the y-up frame, written in
  KiCad's y-down coordinates. Checked numerically against that rotation (max error 1e-14).
- A bottom-side part is turned 180 degrees about x after its own rotation, so it hangs under
  the board. Its seat is the board's bottom face, not the laminate's nominal bottom: KiCad
  places parts on the outside of mask and copper. Read both seat heights from an export of the
  same board (the part nodes' z) and use those numbers. In a KiCad 10.0.6 demo export the
  laminate body was 1.51 mm of a 1.6 mm board and the top seat was at 1.595 mm; an earlier
  project measured its bottom seat 0.085 mm under the nominal bottom face.
- Web Euler angles: three.js order `'XYZ'` means `R = Rx * Ry * Rz` (matrix product, angles in
  degrees in the scene JSON, radians in three.js). `scripts/check_overlap.py` uses the same
  convention and its self-test checks it.

## Handedness: a mirror is not a rotation

The worst frame bug in the sources: a sub-assembly was built in a convenient native frame, and
the result was the mirror image of the real part (checked against vendor photos: the built
axes satisfied u x v = -n). An earlier fix had turned it 180 degrees about y. A rotation can
never repair a mirror image; it only moves the error somewhere else.

- Test handedness with a cross product: for the built axes u, v and normal n, `u x v` must
  equal `+n`. Do it once per native frame, in an assert.
- Fix a mirror with exactly one reflection of the whole design on output (for example
  `z -> -z`). Lengths and clearances do not change under a reflection, so the checks stay valid.
- Reflect everything that carries coordinates: box centres, cylinder ends, tube points, ring
  centres and axes, label anchors, route points and both legs of a pair, keep-out centres.
- Rotated boxes need their angles changed too. For a reflection `z -> -z` and Euler XYZ,
  `S R(rx, ry, rz) S = R(-rx, -ry, rz)` with `S = diag(1, 1, -1)` (checked numerically over
  1000 random angles, max error below 1e-15). For other mirror planes derive it the same way
  and check it numerically before use.
- In mesh export, a mirrored object has a world matrix with a negative determinant: swap two
  vertices of every triangle so the normals stay outward.

## Prove a frame with numbers

A frame is only proven by numbers, never by a picture.

1. Pick a body that exists in both models (the board laminate, a connector, a mounting hole).
2. Compute its bounds in both, in the same frame: `python3 scripts/mesh_bounds.py a.stl b.stl
   --compare --tol 0.01` for meshes; `scripts/mesh_bounds.py <board>.glb --items --cad --match
   "<stem>_PCB"` against `scripts/kicad_board.py <board>.kicad_pcb --cad --origin X0,Y0` for a
   board.
3. They must agree within the tolerance you state: 0.01 mm for straight outlines; allow about
   0.02 mm where the outline has arcs (a KiCad 10.0.6 demo board with arcs gave 0.011 mm between
   the GLB laminate and the board file, from tessellation).
4. For placed parts, compare each reference's bounds with KiCad's own export of the same board
   (`--component-filter <refs>`); see `references/board-3d.md`.
5. If they disagree, fix the frame definition or the transform. Never offset a mesh by eye: the
   offset hides the error in one view and breaks the next one.

An external cable or a plug hanging outside the box makes the assembly's bounding box larger
than the enclosure. That is not a frame error; compare a body, not the whole assembly.
