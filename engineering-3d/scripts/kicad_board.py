#!/usr/bin/env python3
"""kicad_board.py: footprints, board outline and holes from a .kicad_pcb file, without KiCad.

Standard-library Python only; it reads the file as text and never writes it. Run it on a copy
taken from a commit (git archive), not on a board someone has open.

Usage
  python3 kicad_board.py BOARD.kicad_pcb                       summary
  python3 kicad_board.py BOARD.kicad_pcb --json out.json       full dump
  python3 kicad_board.py BOARD.kicad_pcb --cad --origin 100,80 --json out.json
  python3 kicad_board.py BOARD.kicad_pcb --refs "J*" --refs U1  print selected footprints
Options
  --cad            convert to the CAD frame: x = X - X0, y = Y0 - Y (z up, mm). Without it, values
                   stay in KiCad's frame (X right, Y down, mm, angles counter-clockwise on screen).
  --origin X0,Y0   origin for --cad in KiCad mm (default: the centre of the Edge.Cuts bounds)
  --refs GLOB      print these footprints (repeatable)
  --min-hole MM    holes smaller than this are left out of the hole list (default 0)
  --json FILE      write everything as JSON ('-' for stdout)
Output (JSON): source, frame, origin, thickness, outline {bounds, loops [[pts]], open_ends},
  footprints [{ref, value, lib_id, x, y, angle, side, dnp, attrs, models}],
  holes [{x, y, d, w, h, plated, ref, pad}].
A pad's board position is X = fx + px cos a + py sin a, Y = fy - px sin a + py cos a, with the
footprint at (fx, fy, a) and the pad at (px, py) in footprint coordinates (KiCad's y points down
and angles turn counter-clockwise as seen on screen). Arcs of the outline are sampled every 5
degrees. Only the board's own Edge.Cuts graphics are read, not Edge.Cuts lines inside footprints.
"""
import argparse
import fnmatch
import json
import math
import re
import sys

SEXPR_ATOM = re.compile(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+')
UNESC = re.compile(r'\\(.)', re.S)       # KiCad string escapes; keeps non-ASCII text intact


def parse(text):
    """S-expression to nested lists; strings keep no quotes."""
    stack, cur = [], []
    for m in SEXPR_ATOM.finditer(text):
        t = m.group(0)
        if t == "(":
            stack.append(cur)
            cur = []
        elif t == ")":
            done, cur = cur, stack.pop()
            cur.append(done)
        elif t[0] == '"':
            cur.append(UNESC.sub(lambda e: {"n": "\n", "t": "\t"}.get(e.group(1), e.group(1)), t[1:-1]))
        else:
            cur.append(t)
    return cur[0]


def kids(node, name):
    return [c for c in node[1:] if isinstance(c, list) and c and c[0] == name]


def kid(node, name):
    k = kids(node, name)
    return k[0] if k else None


def nums(node):
    return [float(x) for x in node[1:] if isinstance(x, str) and re.fullmatch(r"-?[\d.]+(e-?\d+)?", x)]


def layer_of(node):
    lay = kid(node, "layer")
    return lay[1] if lay else None


def arc_points(s, m, e, step_deg=5.0):
    """Points of the circular arc through start s, mid m, end e (2D)."""
    ax, ay = s
    bx, by = m
    cx, cy = e
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    if abs(d) < 1e-12:
        return [s, e]
    ux = ((ax * ax + ay * ay) * (by - cy) + (bx * bx + by * by) * (cy - ay) + (cx * cx + cy * cy) * (ay - by)) / d
    uy = ((ax * ax + ay * ay) * (cx - bx) + (bx * bx + by * by) * (ax - cx) + (cx * cx + cy * cy) * (bx - ax)) / d
    r = math.hypot(ax - ux, ay - uy)
    a0, a1, am = (math.atan2(p[1] - uy, p[0] - ux) for p in (s, e, m))

    def ccw(a, b):
        return (b - a) % (2 * math.pi)
    sweep = ccw(a0, a1)
    if ccw(a0, am) > sweep:          # the mid point is on the other way round
        sweep -= 2 * math.pi
    n = max(2, int(abs(math.degrees(sweep)) / step_deg) + 1)
    return [(ux + r * math.cos(a0 + sweep * i / n), uy + r * math.sin(a0 + sweep * i / n)) for i in range(n + 1)]


def outline(board):
    segs = []
    for g in board[1:]:
        if not (isinstance(g, list) and g and g[0] in ("gr_line", "gr_arc", "gr_rect", "gr_circle", "gr_poly")):
            continue
        if layer_of(g) != "Edge.Cuts":
            continue
        st = nums(kid(g, "start")) if kid(g, "start") else None
        en = nums(kid(g, "end")) if kid(g, "end") else None
        if g[0] == "gr_line":
            segs.append([tuple(st), tuple(en)])
        elif g[0] == "gr_arc":
            segs.append(arc_points(tuple(st), tuple(nums(kid(g, "mid"))), tuple(en)))
        elif g[0] == "gr_rect":
            (x0, y0), (x1, y1) = st, en
            segs.append([(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)])
        elif g[0] == "gr_circle":
            c, p = st, en
            r = math.hypot(p[0] - c[0], p[1] - c[1])
            segs.append([(c[0] + r * math.cos(math.radians(a)), c[1] + r * math.sin(math.radians(a))) for a in range(0, 361, 5)])
        elif g[0] == "gr_poly":
            pts = [tuple(nums(xy)) for xy in kids(kid(g, "pts"), "xy")]
            segs.append(pts + pts[:1])
    loops, open_ends = chain(segs)
    allp = [p for s in segs for p in s]
    bounds = [min(p[0] for p in allp), min(p[1] for p in allp), max(p[0] for p in allp), max(p[1] for p in allp)] if allp else None
    return {"bounds": bounds, "loops": loops, "open_ends": open_ends, "segments": len(segs)}


def chain(segs, tol=1e-3):
    """Join polyline pieces end to end into loops; returns (loops, number of unmatched ends)."""
    left = [list(s) for s in segs]
    loops, open_ends = [], 0

    def near(a, b):
        return abs(a[0] - b[0]) <= tol and abs(a[1] - b[1]) <= tol
    while left:
        cur = left.pop(0)
        grown = True
        while grown and not near(cur[0], cur[-1]):
            grown = False
            for i, s in enumerate(left):
                if near(cur[-1], s[0]):
                    cur += s[1:]
                elif near(cur[-1], s[-1]):
                    cur += s[-2::-1]
                elif near(cur[0], s[-1]):
                    cur = s[:-1] + cur
                elif near(cur[0], s[0]):
                    cur = s[:0:-1] + cur
                else:
                    continue
                left.pop(i)
                grown = True
                break
        if not near(cur[0], cur[-1]):
            open_ends += 2
        loops.append(cur)
    return loops, open_ends


def footprints(board, min_hole):
    fps, holes = [], []
    for fp in kids(board, "footprint"):
        at = nums(kid(fp, "at"))
        fx, fy = at[0], at[1]
        a = at[2] if len(at) > 2 else 0.0
        props = {p[1]: p[2] for p in kids(fp, "property") if len(p) > 2 and isinstance(p[2], str)}
        ref = props.get("Reference")
        if ref is None:                                # older files: (fp_text reference "R1" ...)
            for t in kids(fp, "fp_text"):
                if len(t) > 2 and t[1] == "reference":
                    ref = t[2]
        attr = kid(fp, "attr")
        attrs = [x for x in attr[1:] if isinstance(x, str)] if attr else []
        dnp_node = kid(fp, "dnp")
        dnp = "dnp" in attrs or bool(dnp_node and len(dnp_node) > 1 and dnp_node[1] == "yes")
        models = []
        for m in kids(fp, "model"):
            hide = kid(m, "hide")
            models.append({"file": m[1], "hidden": bool(hide and (len(hide) == 1 or hide[1] == "yes")) or "hide" in m,
                           "offset": nums(kid(kid(m, "offset"), "xyz")) if kid(m, "offset") else [0, 0, 0],
                           "rotate": nums(kid(kid(m, "rotate"), "xyz")) if kid(m, "rotate") else [0, 0, 0],
                           "scale": nums(kid(kid(m, "scale"), "xyz")) if kid(m, "scale") else [1, 1, 1]})
        side = "B" if layer_of(fp) == "B.Cu" else "F"
        fps.append({"ref": ref, "value": props.get("Value"), "lib_id": fp[1], "x": fx, "y": fy, "angle": a,
                    "side": side, "dnp": dnp, "attrs": attrs, "models": models})
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        for pd in kids(fp, "pad"):
            dr = kid(pd, "drill")
            if not dr:
                continue
            vals = nums(dr)
            if not vals:
                continue
            oval = "oval" in dr
            w, h = (vals[0], vals[1] if len(vals) > 1 else vals[0]) if oval else (vals[0], vals[0])
            if min(w, h) < min_hole:
                continue
            p = nums(kid(pd, "at"))
            px, py = p[0], p[1]
            holes.append({"x": fx + px * ca + py * sa, "y": fy - px * sa + py * ca, "d": min(w, h), "w": w, "h": h,
                          "plated": pd[2] != "np_thru_hole", "ref": ref, "pad": pd[1]})
    return fps, holes


def to_cad(data, x0, y0):
    data["frame"] = "CAD: x = X - X0, y = Y0 - Y, z up, mm (angles counter-clockwise seen from +z)"
    data["origin"] = [x0, y0]
    o = data["outline"]
    if o["bounds"]:
        b = o["bounds"]
        o["bounds"] = [b[0] - x0, y0 - b[3], b[2] - x0, y0 - b[1]]
    o["loops"] = [[(p[0] - x0, y0 - p[1]) for p in lp] for lp in o["loops"]]
    for f in data["footprints"] + data["holes"]:
        f["x"], f["y"] = f["x"] - x0, y0 - f["y"]
    return data


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("board")
    ap.add_argument("--cad", action="store_true")
    ap.add_argument("--origin")
    ap.add_argument("--refs", action="append", default=[])
    ap.add_argument("--min-hole", type=float, default=0.0)
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    with open(a.board, encoding="utf-8") as fh:
        board = parse(fh.read())
    if not board or board[0] != "kicad_pcb":
        ap.error("%s is not a .kicad_pcb file" % a.board)
    gen = kid(board, "general")
    th = kid(gen, "thickness") if gen else None
    fps, holes = footprints(board, a.min_hole)
    data = {"source": a.board, "frame": "KiCad: X right, Y down, mm, angles counter-clockwise on screen",
            "origin": [0.0, 0.0], "version": (kid(board, "version") or [None, None])[1],
            "thickness": float(th[1]) if th else None, "outline": outline(board), "footprints": fps, "holes": holes}
    if a.cad:
        b = data["outline"]["bounds"]
        if a.origin:
            x0, y0 = (float(v) for v in a.origin.split(","))
        elif b:
            x0, y0 = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        else:
            ap.error("no Edge.Cuts outline: give --origin X0,Y0")
        to_cad(data, x0, y0)
    o = data["outline"]
    nmod = sum(1 for f in fps if any(not m["hidden"] for m in f["models"]))
    print("board %s (file version %s), thickness %s mm" % (a.board, data["version"], data["thickness"]))
    print("frame: %s; origin %s" % (data["frame"], data["origin"]))
    if o["bounds"]:
        b = o["bounds"]
        print("outline: %d pieces, %d loop(s), %d open end(s); bounds x %.4f .. %.4f, y %.4f .. %.4f (%.4f x %.4f mm)" % (
            o["segments"], len(o["loops"]), o["open_ends"], b[0], b[2], b[1], b[3], b[2] - b[0], b[3] - b[1]))
    else:
        print("outline: none on Edge.Cuts")
    print("footprints: %d (%d top, %d bottom, %d DNP, %d with a visible 3D model)" % (
        len(fps), sum(f["side"] == "F" for f in fps), sum(f["side"] == "B" for f in fps), sum(f["dnp"] for f in fps), nmod))
    print("holes: %d (%d non-plated)" % (len(holes), sum(not h["plated"] for h in holes)))
    for f in fps:
        if a.refs and f["ref"] and any(fnmatch.fnmatchcase(f["ref"], g) for g in a.refs):
            print("  %-8s %-40s x %9.4f y %9.4f a %7.2f %s%s  models: %s" % (
                f["ref"], f["lib_id"][:40], f["x"], f["y"], f["angle"], f["side"], " DNP" if f["dnp"] else "",
                ", ".join(m["file"].split("/")[-1] for m in f["models"]) or "-"))
    if a.json:
        txt = json.dumps(data, indent=1)
        if a.json == "-":
            print(txt)
        else:
            with open(a.json, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(txt + "\n")
            print("wrote %s" % a.json)
    return 1 if o["open_ends"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
