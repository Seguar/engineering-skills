"""kicad_region.py - what lies inside a block rectangle of a KiCad 10 board (read-only).

Run with KiCad's own interpreter, isolated, on an archive copy of the board:
  <kicad python> -I kicad_region.py BOARD.kicad_pcb X1 X2 Y1 Y2
      [--nets N1,N2,...] [--items] [--refill] [--json OUT.json]
<kicad python> is the Python that imports pcbnew (Windows default:
"C:\\Program Files\\KiCad\\10.0\\bin\\python.exe").

Coordinates are KiCad board mm (y down). Output:
  - census: per copper layer and net, filled pour area (mm^2) inside the rectangle, and
    counts of track segments, arcs, vias and pads whose bounding box touches it;
  - with --items: every track / arc / via of the listed nets (or all nets) inside it, so
    two commits can be diffed to prove that a block did not move.
--refill refills the zones in memory before measuring (the file is never saved).
The board file is only read; nothing is written except the optional JSON.
"""
import argparse
import json
import sys

import pcbnew

MM = 1e-6  # KiCad internal unit is nm


def nm(v):
    return int(round(v * 1e6))


def rect_poly(x1, x2, y1, y2):
    ps = pcbnew.SHAPE_POLY_SET()
    ps.NewOutline()
    for x, y in ((x1, y1), (x2, y1), (x2, y2), (x1, y2)):
        ps.Append(nm(x), nm(y))
    return ps


def bbox_hits(bb, x1, x2, y1, y2):
    return not (bb.GetRight() * MM < x1 or bb.GetLeft() * MM > x2 or
                bb.GetBottom() * MM < y1 or bb.GetTop() * MM > y2)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("board")
    ap.add_argument("x1", type=float); ap.add_argument("x2", type=float)
    ap.add_argument("y1", type=float); ap.add_argument("y2", type=float)
    ap.add_argument("--nets", help="comma list; default all nets")
    ap.add_argument("--items", action="store_true", help="list tracks / arcs / vias")
    ap.add_argument("--refill", action="store_true", help="refill zones in memory first")
    ap.add_argument("--json", help="write the result as JSON here")
    a = ap.parse_args(argv)
    x1, x2 = sorted((a.x1, a.x2)); y1, y2 = sorted((a.y1, a.y2))
    want = set(a.nets.split(",")) if a.nets else None

    B = pcbnew.LoadBoard(a.board)
    if a.refill:
        pcbnew.ZONE_FILLER(B).Fill(B.Zones())
    layers = [l for l in range(pcbnew.PCB_LAYER_ID_COUNT)
              if pcbnew.IsCopperLayer(l) and B.IsLayerEnabled(l)]
    names = {l: B.GetLayerName(l) for l in layers}
    rect = rect_poly(x1, x2, y1, y2)
    census = {}

    def cell(layer, net):
        return census.setdefault(names[layer], {}).setdefault(
            net, {"pour_mm2": 0.0, "tracks": 0, "arcs": 0, "vias": 0, "pads": 0})

    for z in B.Zones():
        net = z.GetNetname()
        if want and net not in want:
            continue
        for l in z.GetLayerSet().Seq():
            if l not in names or not z.HasFilledPolysForLayer(l):
                continue
            fp = z.GetFilledPolysList(l).CloneDropTriangulation()
            fp.BooleanIntersection(rect)
            area = fp.Area() * MM * MM
            if area > 0:
                cell(l, net)["pour_mm2"] += area

    items = []
    for t in B.GetTracks():
        net = t.GetNetname()
        if (want and net not in want) or not bbox_hits(t.GetBoundingBox(), x1, x2, y1, y2):
            continue
        cls = t.GetClass()
        if cls == "PCB_VIA":
            v = t.Cast()
            for l in layers:
                if v.IsOnLayer(l):
                    cell(l, net)["vias"] += 1
            p = v.GetPosition()
            items.append({"kind": "via", "net": net, "x": round(p.x * MM, 4), "y": round(p.y * MM, 4),
                          "drill": round(v.GetDrillValue() * MM, 4),
                          "size": round(v.GetWidth(pcbnew.F_Cu) * MM, 4),
                          "layers": [names.get(v.TopLayer()), names.get(v.BottomLayer())]})
        else:
            kind = "arcs" if cls == "PCB_ARC" else "tracks"
            l = t.GetLayer()
            if l in names:
                cell(l, net)[kind] += 1
            s, e = t.GetStart(), t.GetEnd()
            items.append({"kind": kind[:-1], "net": net, "layer": names.get(l),
                          "start": [round(s.x * MM, 4), round(s.y * MM, 4)],
                          "end": [round(e.x * MM, 4), round(e.y * MM, 4)],
                          "width": round(t.GetWidth() * MM, 4)})

    for fpt in B.GetFootprints():
        for pd in fpt.Pads():
            net = pd.GetNetname()
            if (want and net not in want) or not bbox_hits(pd.GetBoundingBox(), x1, x2, y1, y2):
                continue
            for l in pd.GetLayerSet().Seq():
                if l in names:
                    cell(l, net)["pads"] += 1

    for lay in census.values():
        for c in lay.values():
            c["pour_mm2"] = round(c["pour_mm2"], 3)
    out = {"board": a.board, "rect_mm": [x1, x2, y1, y2], "refilled_in_memory": a.refill,
           "census": census}
    if a.items:
        out["items"] = sorted(items, key=lambda d: (d["kind"], d["net"], json.dumps(d)))
    txt = json.dumps(out, indent=1)
    if a.json:
        with open(a.json, "w") as fh:
            fh.write(txt)
    print(txt)
    return 0


if __name__ == "__main__":
    sys.exit(main())
