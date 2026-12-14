"""pcb_board_diff.py - item-level diff of two KiCad boards, to prove that an edit did only what
its report says.

Run with KiCad's own Python (it imports pcbnew): "C:\\Program Files\\KiCad\\10.0\\bin\\python.exe" on
Windows (default install), the system python3 with the Linux packages:

    <kicad-python> -I pcb_board_diff.py <before.kicad_pcb> <after.kicad_pcb>
        [--json out.json] [--show N]

Compares:
  * tracks, arcs and vias by UUID: removed, added, changed (net, layer, ends / position, width, drill);
  * footprints by reference: position, orientation, side, board_only, field texts, pad nets;
  * zones by name + net + layers: priority, outline vertices (the fill is not compared);
  * drawings: kind + layer + bounding box, as a multiset;
  * copper layer count and net names.
Prints a summary and the first N items of each list. Exit 0 when the boards are identical in
everything compared, 1 when anything differs (read the lists: an intended edit shows up here too).
Status: run end to end on a KiCad 10.0.6 demo board and a modified copy of it.
"""
import argparse
import collections
import json
import sys

import pcbnew


def mm(v):
    return round(pcbnew.ToMM(v), 4)


def xy(p):
    return (mm(p.x), mm(p.y))


def track_rec(t):
    r = {"class": t.GetClass(), "net": t.GetNetname(), "layer": t.GetLayerName()}
    if t.Type() == pcbnew.PCB_VIA_T:
        r.update(pos=xy(t.GetPosition()), width=mm(t.GetWidth(pcbnew.F_Cu)), drill=mm(t.GetDrillValue()))
    else:
        r.update(start=xy(t.GetStart()), end=xy(t.GetEnd()), width=mm(t.GetWidth()))
    return r


def fp_rec(f):
    fields = {}
    for fld in f.GetFields():
        fields[fld.GetName()] = fld.GetText()
    return {"pos": xy(f.GetPosition()), "rot": round(f.GetOrientationDegrees(), 3), "layer": f.GetLayerName(),
            "board_only": bool(f.IsBoardOnly()), "fields": fields,
            "pads": sorted((p.GetNumber(), p.GetNetname()) for p in f.Pads())}


def zone_rec(z):
    o = z.Outline()
    verts = [xy(o.CVertex(i)) for i in range(o.TotalVertices())]
    return {"priority": z.GetAssignedPriority(), "vertices": verts, "rule_area": bool(z.GetIsRuleArea())}


def zone_key(z):
    return "%s|%s|%s" % (z.GetZoneName(), z.GetNetname(),
                         ",".join(pcbnew.LayerName(l) for l in z.GetLayerSet().Seq()))


def snapshot(path):
    b = pcbnew.LoadBoard(path)
    tracks = {t.m_Uuid.AsString(): track_rec(t) for t in b.GetTracks()}
    fps = {}
    for f in b.GetFootprints():
        fps.setdefault(f.GetReference(), []).append(fp_rec(f))
    zones = {}
    for z in b.Zones():
        zones.setdefault(zone_key(z), []).append(zone_rec(z))
    drawings = collections.Counter()
    for d in b.GetDrawings():
        bb = d.GetBoundingBox()
        drawings[(d.GetClass(), d.GetLayerName(), mm(bb.GetX()), mm(bb.GetY()), mm(bb.GetWidth()),
                  mm(bb.GetHeight()))] += 1
    nets = sorted(str(n) for n in b.GetNetsByName().keys())
    return {"tracks": tracks, "footprints": fps, "zones": zones, "drawings": drawings,
            "copper_layers": b.GetCopperLayerCount(), "nets": [str(n) for n in nets]}


def diff_dict(a, b):
    removed = sorted(set(a) - set(b))
    added = sorted(set(b) - set(a))
    changed = sorted(k for k in set(a) & set(b) if a[k] != b[k])
    return removed, added, changed


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("before")
    ap.add_argument("after")
    ap.add_argument("--json")
    ap.add_argument("--show", type=int, default=15)
    a = ap.parse_args()
    A, B = snapshot(a.before), snapshot(a.after)
    out = {}
    differs = False
    for name in ("tracks", "footprints", "zones"):
        rem, add, chg = diff_dict(A[name], B[name])
        out[name] = {"removed": {k: A[name][k] for k in rem}, "added": {k: B[name][k] for k in add},
                     "changed": {k: [A[name][k], B[name][k]] for k in chg}}
        differs |= bool(rem or add or chg)
        print("%-11s before %5d  after %5d  removed %4d  added %4d  changed %4d" % (
            name, len(A[name]), len(B[name]), len(rem), len(add), len(chg)))
        for label, keys, src in (("-", rem, A[name]), ("+", add, B[name]), ("~", chg, None)):
            for k in keys[:a.show]:
                val = src[k] if src is not None else {"before": A[name][k], "after": B[name][k]}
                print("   %s %s %s" % (label, k, json.dumps(val)[:300]))
            if len(keys) > a.show:
                print("   %s ... %d more" % (label, len(keys) - a.show))
    dr_rem = A["drawings"] - B["drawings"]
    dr_add = B["drawings"] - A["drawings"]
    print("drawings    removed %d  added %d" % (sum(dr_rem.values()), sum(dr_add.values())))
    differs |= bool(dr_rem or dr_add)
    out["drawings"] = {"removed": [list(k) for k in dr_rem.elements()], "added": [list(k) for k in dr_add.elements()]}
    if A["copper_layers"] != B["copper_layers"]:
        print("copper layers %d -> %d" % (A["copper_layers"], B["copper_layers"]))
        differs = True
    nr, na = sorted(set(A["nets"]) - set(B["nets"])), sorted(set(B["nets"]) - set(A["nets"]))
    if nr or na:
        print("nets removed %s added %s" % (nr[:a.show], na[:a.show]))
        differs = True
    out["copper_layers"] = [A["copper_layers"], B["copper_layers"]]
    out["nets"] = {"removed": nr, "added": na}
    print("RESULT: %s" % ("boards differ" if differs else "identical in everything compared"))
    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump(out, f, indent=1)
    return 1 if differs else 0


if __name__ == "__main__":
    sys.exit(main())
