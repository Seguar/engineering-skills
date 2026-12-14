"""pcb_apply_copper.py - guarded headless delete / add of tracks and vias from a design JSON.

Run with KiCad's own Python (a separately installed Python has no pcbnew), KiCad closed, on a copy
first. <kicad-python> is "C:\\Program Files\\KiCad\\10.0\\bin\\python.exe" on Windows (default install),
the system python3 with the Linux packages:

    <kicad-python> -I pcb_apply_copper.py <board.kicad_pcb> <design.json>
        (--dry-run | --out OTHER.kicad_pcb | --in-place) [--refill] [--board-save] [--report report.json]

design.json (mm, degrees; any key may be missing):
  {"delete": [{"uuid": "...", "kind": "track", "net": "N", "layer": "F.Cu", "x1":..,"y1":..,"x2":..,"y2":..},
              {"uuid": "...", "kind": "via", "net": "N", "x":.., "y":..}],
   "tracks": [{"net": "N", "layer": "F.Cu", "width": 0.2, "x1":..,"y1":..,"x2":..,"y2":..}],
   "vias":   [{"net": "N", "x":.., "y":.., "drill": 0.3, "pad": 0.6}]}       (through vias only)

Rules:
  * every delete is checked against the loaded board BEFORE anything changes: the UUID exists and
    kind, net, layer and geometry match within 0.002 mm (track ends in either order); any mismatch
    -> exit 2, nothing written;
  * every net must exist on the board (FindNet); unknown net -> exit 2, nothing written;
  * exactly one of: --dry-run (writes nothing), --out (writes a copy), --in-place (overwrites the
    input board; use it only after the proof on a copy, with KiCad closed);
  * a UUID listed twice under "delete" -> exit 2, nothing written;
  * save = pcbnew.SaveBoard(path, board, True): aSkipSettings leaves the .kicad_pro untouched.
    --board-save uses board.Save() instead, which rewrites the project settings too;
  * zones are NOT refilled unless --refill (ZONE_FILLER on all non-rule-area zones).
Load the board from next to its .kicad_pro, else default rules end up in the saved board.
Status: run end to end on a copy of a KiCad 10.0.6 demo board (delete + add, dry run and --out).
"""
import argparse
import json
import os
import sys

import pcbnew

TOL_MM = 0.002


def mm(v):
    return pcbnew.ToMM(v)


def pt(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(float(x)), pcbnew.FromMM(float(y)))


def close(a, b):
    return abs(a - b) <= TOL_MM


def check_delete(item, d):
    """Return a list of mismatch strings (empty = the board item is the recorded one)."""
    bad = []
    is_via = item.Type() == pcbnew.PCB_VIA_T
    kind = d.get("kind", "via" if "x" in d else "track")
    if (kind == "via") != is_via:
        bad.append("kind %s on board, %s recorded" % ("via" if is_via else item.GetClass(), kind))
    if "net" in d and item.GetNetname() != d["net"]:
        bad.append("net %r on board, %r recorded" % (item.GetNetname(), d["net"]))
    if is_via:
        p = item.GetPosition()
        if "x" in d and not (close(mm(p.x), d["x"]) and close(mm(p.y), d["y"])):
            bad.append("via at (%.4f, %.4f), recorded (%s, %s)" % (mm(p.x), mm(p.y), d["x"], d["y"]))
    else:
        if "layer" in d and item.GetLayerName() != d["layer"]:
            bad.append("layer %s on board, %s recorded" % (item.GetLayerName(), d["layer"]))
        if "x1" in d:
            s, e = item.GetStart(), item.GetEnd()
            a = (mm(s.x), mm(s.y), mm(e.x), mm(e.y))
            want = (d["x1"], d["y1"], d["x2"], d["y2"])
            fwd = all(close(p, q) for p, q in zip(a, want))
            rev = all(close(p, q) for p, q in zip((a[2], a[3], a[0], a[1]), want))
            if not (fwd or rev):
                bad.append("track (%.4f, %.4f)-(%.4f, %.4f), recorded %s" % (a + (want,)))
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("board")
    ap.add_argument("design")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--in-place", action="store_true", help="overwrite the input board")
    ap.add_argument("--refill", action="store_true")
    ap.add_argument("--board-save", action="store_true")
    ap.add_argument("--report")
    a = ap.parse_args()
    if sum((a.dry_run, bool(a.out), a.in_place)) != 1:
        ap.error("give exactly one of --dry-run, --out PATH, --in-place")
    if a.out and os.path.normcase(os.path.abspath(a.out)) == os.path.normcase(os.path.abspath(a.board)):
        ap.error("--out is the input board; use --in-place to overwrite it")

    design = json.load(open(a.design, encoding="utf-8"))
    b = pcbnew.LoadBoard(a.board)
    by_uuid = {t.m_Uuid.AsString(): t for t in b.GetTracks()}
    errors = []

    # 1. check everything before changing anything
    to_delete = []
    seen = set()
    for d in design.get("delete", []):
        if d.get("uuid") in seen:
            errors.append("delete %s: listed twice" % d.get("uuid"))
            continue
        seen.add(d.get("uuid"))
        item = by_uuid.get(d.get("uuid"))
        if item is None:
            errors.append("delete %s: uuid not on the board" % d.get("uuid"))
            continue
        mism = check_delete(item, d)
        if mism:
            errors.append("delete %s: %s" % (d["uuid"], "; ".join(mism)))
        else:
            to_delete.append(item)
    nets = {}
    for rec in design.get("tracks", []) + design.get("vias", []):
        n = rec.get("net")
        if n not in nets:
            ni = b.FindNet(n) if n is not None else None
            if ni is None or ni.GetNetCode() <= 0:
                errors.append("unknown net %r" % n)
            nets[n] = ni
    for t in design.get("tracks", []):
        if b.GetLayerID(t["layer"]) < 0:
            errors.append("unknown layer %r" % t["layer"])
    if errors:
        print("REFUSED, nothing changed:")
        for e in errors:
            print("  " + e)
        return 2

    # 2. apply
    removed_len = 0.0
    for item in to_delete:
        if item.Type() != pcbnew.PCB_VIA_T:
            removed_len += mm(item.GetLength())
        b.Remove(item)
    added = []
    for t in design.get("tracks", []):
        tr = pcbnew.PCB_TRACK(b)
        tr.SetStart(pt(t["x1"], t["y1"]))
        tr.SetEnd(pt(t["x2"], t["y2"]))
        tr.SetWidth(pcbnew.FromMM(float(t["width"])))
        tr.SetLayer(b.GetLayerID(t["layer"]))
        b.Add(tr)
        tr.SetNet(nets[t["net"]])
        added.append(tr)
    for v in design.get("vias", []):
        via = pcbnew.PCB_VIA(b)
        via.SetViaType(pcbnew.VIATYPE_THROUGH)
        via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        via.SetPosition(pt(v["x"], v["y"]))
        via.SetDrill(pcbnew.FromMM(float(v["drill"])))
        via.SetWidth(pcbnew.FromMM(float(v["pad"])))
        b.Add(via)
        via.SetNet(nets[v["net"]])
        added.append(via)
    if a.refill:
        pcbnew.ZONE_FILLER(b).Fill([z for z in b.Zones() if not z.GetIsRuleArea()])
    b.BuildConnectivity()

    report = {"board": a.board, "deleted": [i.m_Uuid.AsString() for i in to_delete],
              "removed_track_length_mm": round(removed_len, 4),
              "added": [{"uuid": i.m_Uuid.AsString(), "class": i.GetClass(), "net": i.GetNetname()} for i in added],
              "unconnected_after": b.GetConnectivity().GetUnconnectedCount(True),
              "dry_run": a.dry_run, "refilled": a.refill}
    target = a.out or (a.board if a.in_place else None)
    if target:
        ok = b.Save(target) if a.board_save else pcbnew.SaveBoard(target, b, True)
        report["saved"] = target
        if ok is False:
            print("save FAILED: %s" % target)
            return 1
    print(json.dumps(report, indent=1))
    if a.report:
        with open(a.report, "w", encoding="utf-8", newline="\n") as f:
            json.dump(report, f, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
