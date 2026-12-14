#!/usr/bin/env python3
"""example_generator.py: a minimal scene generator to copy when a project starts its own.

It builds a made-up enclosure (floor, walls, lid, a board on four standoffs, a front jack with a
nut and a cable) and writes the two outputs every generator writes:
  <out>/EXAMPLE.json   the scene (schema read by check_overlap.py and by a web viewer)
  <out>/numbers.json   every number a page or report may quote, computed from the geometry

Usage
  python3 example_generator.py OUT_DIR [--force]  (or set $EXAMPLE_OUT_DIR instead of OUT_DIR)
  It refuses to overwrite an existing EXAMPLE.json or numbers.json unless --force is given.
  python3 check_overlap.py OUT_DIR/EXAMPLE.json   must exit 0

Frames (write this block in every generator):
  SCENE  x right seen from the front, y up, z toward the front, mm; origin bottom centre of the box.
  BOARD  KiCad X right, Y down; board -> scene: x = X - X0, y = BOARD_Z, z = Y - Y0.
All numbers below are invented for the example.
"""
import json
import math
import os
import sys

if {"-h", "--help"} & set(sys.argv[1:]):
    print(__doc__)
    sys.exit(0)
# ---- inputs (in a real project: cited from INPUTS.md, one source id each)
BOARD_W, BOARD_D, BOARD_T = 100.0, 80.0, 1.6        # [example] board outline and thickness
JACK_R, JACK_L = 3.2, 16.0                          # [example] jack body radius and length
CABLE_R, CABLE_MIN_BEND = 1.5, 10.0                 # [example] cable radius and minimum bend radius
# ---- layout choices (each logged in the progress file with its reason)
WALL = 2.0
GAP_SIDE = 6.0                                      # board edge to inner wall
STANDOFF_H, STANDOFF_R = 6.0, 2.5
BOX_W = BOARD_W + 2 * (GAP_SIDE + WALL)
BOX_D = BOARD_D + 2 * (GAP_SIDE + WALL)
BOX_H = 30.0
BOARD_Z = WALL + STANDOFF_H                         # board bottom face, scene y

parts, ids = [], set()


def add(p):
    assert p["id"] not in ids, "duplicate id " + p["id"]
    ids.add(p["id"])
    parts.append(p)
    return p


def r3(v):
    return [round(x, 3) for x in v]


def box(pid, cat, lo, hi, **kw):
    c = [(a + b) / 2 for a, b in zip(lo, hi)]
    s = [b - a for a, b in zip(lo, hi)]
    assert all(x > 0 for x in s), pid
    return add(dict(id=pid, cat=cat, kind="box", c=r3(c), s=r3(s), **kw))


def plen(pts):
    return sum(math.dist(pts[i], pts[i - 1]) for i in range(1, len(pts)))


# ---- enclosure
W2, D2 = BOX_W / 2, BOX_D / 2
box("floor", "wall", [-W2, 0, -D2], [W2, WALL, D2], contact=["wall_*"])
box("wall_left", "wall", [-W2, WALL, -D2], [-W2 + WALL, BOX_H - WALL, D2], contact=["lid"])
box("wall_right", "wall", [W2 - WALL, WALL, -D2], [W2, BOX_H - WALL, D2], contact=["lid"])
box("wall_rear", "wall", [-W2 + WALL, WALL, -D2], [W2 - WALL, BOX_H - WALL, -D2 + WALL],
    contact=["lid", "wall_left", "wall_right"])
box("wall_front", "wall", [-W2 + WALL, WALL, D2 - WALL], [W2 - WALL, BOX_H - WALL, D2],
    contact=["lid", "wall_left", "wall_right", "jack_1", "nut_1"])
box("lid", "lid", [-W2, BOX_H - WALL, -D2], [W2, BOX_H, D2])
# ---- board on standoffs
box("board", "board", [-BOARD_W / 2, BOARD_Z, -BOARD_D / 2], [BOARD_W / 2, BOARD_Z + BOARD_T, BOARD_D / 2],
    contact=["standoff_*", "jack_1"])
for i, (sx, sz) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)], 1):
    x, z = sx * (BOARD_W / 2 - 5), sz * (BOARD_D / 2 - 5)
    add(dict(id="standoff_%d" % i, cat="standoff", kind="cyl", a=r3([x, WALL, z]), b=r3([x, BOARD_Z, z]),
             r=STANDOFF_R, contact=["floor"]))
# ---- front jack through the front wall, nut outside, cable to the rear
jy = BOARD_Z + BOARD_T + JACK_R
jz0 = BOARD_D / 2 - 4
add(dict(id="jack_1", cat="jack", kind="cyl", a=r3([0, jy, jz0]), b=r3([0, jy, jz0 + JACK_L]), r=JACK_R))
add(dict(id="nut_1", cat="nut", kind="ring", c=r3([0, jy, D2 + 1.0]), axis=[0, 0, 1], r=5.0, t=2.0, ri=JACK_R,
         contact=["jack_1"]))
cable_pts = [[0, jy, jz0 + JACK_L], [0, jy, D2 + 30], [30, jy, D2 + 30]]
add(dict(id="cable_1", cat="cable", kind="tube", pts=[r3(p) for p in cable_pts], r=CABLE_R, contact=["jack_1", "nut_1"]))
route_len = plen(cable_pts)
keepouts = [dict(id="ko_jack_access", c=r3([0, jy, D2 + 10]), s=[16, 16, 20], allow=["jack_1", "nut_1", "cable_1"],
                 label="Hand access to the front jack", why="the user mates the plug by hand")]

# ---- measurements on the built geometry, then asserts
lid_bottom = BOX_H - WALL
headroom = lid_bottom - (BOARD_Z + BOARD_T)
side_gap = (W2 - WALL) - BOARD_W / 2
assert headroom >= 10.0, "headroom %.2f mm" % headroom
assert side_gap >= 5.0, "side gap %.2f mm" % side_gap
assert abs(parts[[p["id"] for p in parts].index("board")]["c"][1] - (BOARD_Z + BOARD_T / 2)) < 1e-6

metrics = {"box_mm": [BOX_W, BOX_H, BOX_D], "headroom_mm": round(headroom, 2), "side_gap_mm": round(side_gap, 2),
           "cable_route_mm": round(route_len, 1), "cable_part_mm": 5 * math.ceil((route_len + 20) / 5)}
facts = [{"k": "Enclosure (W x H x D)", "v": "%.0f x %.0f x %.0f mm" % tuple(metrics["box_mm"]), "src": "generator, computed"},
         {"k": "Headroom over the board", "v": "%.1f mm" % metrics["headroom_mm"], "src": "lid bottom - board top"},
         {"k": "Cable to order", "v": "%d mm" % metrics["cable_part_mm"], "src": "route + 20 mm slack, 5 mm steps"}]
scene = {"id": "EXAMPLE", "title": "Example enclosure", "units": "mm",
         "frame": "x right seen from the front, y up, z toward the front; origin bottom centre of the box",
         "box": {"W": BOX_W, "H": BOX_H, "D": BOX_D}, "outside_ok": ["jack", "nut", "cable"],
         "keepouts": keepouts,
         "routes": [{"id": "rf_1", "group": "rf", "pts": [r3(p) for p in cable_pts], "r": CABLE_R,
                     "len": round(route_len, 1), "part": "cable_1", "bendR": CABLE_MIN_BEND}],
         "facts": facts, "metrics": metrics, "parts": parts}

args = [a for a in sys.argv[1:] if a != "--force"]
force = "--force" in sys.argv[1:]
out = args[0] if args else os.environ.get("EXAMPLE_OUT_DIR")
if not out:
    sys.exit("name an output folder (argument or EXAMPLE_OUT_DIR); use a scratch folder, not a project folder")
existing = [n for n in ("EXAMPLE.json", "numbers.json") if os.path.exists(os.path.join(out, n))]
if existing and not force:
    sys.exit("%s already holds %s; pass --force to overwrite" % (out, ", ".join(existing)))
os.makedirs(out, exist_ok=True)
for name, obj in (("EXAMPLE.json", scene), ("numbers.json", metrics)):
    with open(os.path.join(out, name), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
print("wrote %s: %d parts, %d keep-outs, %d facts; headroom %.1f mm, cable route %.1f mm" % (
    out, len(parts), len(keepouts), len(facts), headroom, route_len))
