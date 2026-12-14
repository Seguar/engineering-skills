"""drc_compare.py - compare two kicad-cli DRC JSON reports (before / after a change).

    python3 drc_compare.py <before drc.json> <after drc.json> [--json out.json] [--show N]

Prints:
  * counts per (type, severity), before / after / delta; counts of exactly 199 per type or
    499 unconnected are KiCad report caps and are marked "CAP" (they prove nothing);
  * new and gone violations, matched as a multiset on (type, description, item descriptions);
    positions are not part of the key, so a moved item with the same description is not "new";
  * unconnected items as edges: net + both ends, a pad end as REF.PAD, any other end by its kind
    (Track / Via / Zone ...) only. DRC may name either of two tracks that end at the same anchor
    (a tie), so track identity and position are left out on purpose;
  * unconnected count per net, and the nets that got worse;
  * schematic parity counts.
Exit 1 when a new violation appeared, the unconnected total rose, a net got worse or parity
rose; else 0. Both reports must come from boards refilled the same way (--refill-zones).
Status: run on reports from a KiCad 10.0.6 demo board and a modified copy of it.
"""
import argparse
import collections
import json
import re
import sys

NET_RE = re.compile(r"\[([^\]]*)\]")
PAD_RE = re.compile(r"^Pad\s+(\S+)\s+\[[^\]]*\]\s+of\s+(\S+)")
CAP_TYPE, CAP_UNCONN = 199, 499


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def vkey(v):
    return (v.get("type", ""), v.get("description", ""),
            tuple(sorted(i.get("description", "") for i in v.get("items", []))))


def end_key(item):
    d = item.get("description", "")
    m = PAD_RE.match(d)
    if m:
        return "%s.%s" % (m.group(2), m.group(1))
    return d.split(" ", 1)[0] or "?"


def edge(u):
    items = u.get("items", [])
    net = ""
    for i in items:
        m = NET_RE.search(i.get("description", ""))
        if m:
            net = m.group(1)
            break
    return (net, tuple(sorted(end_key(i) for i in items)))


def compare(before, after):
    res = {}
    cb = collections.Counter((v.get("type"), v.get("severity")) for v in before.get("violations", []))
    ca = collections.Counter((v.get("type"), v.get("severity")) for v in after.get("violations", []))
    rows = []
    for k in sorted(set(cb) | set(ca), key=lambda x: (str(x[1]), str(x[0]))):
        b, a = cb.get(k, 0), ca.get(k, 0)
        rows.append({"type": k[0], "severity": k[1], "before": b, "after": a, "delta": a - b,
                     "cap": CAP_TYPE in (a, b)})
    res["types"] = rows
    vb = collections.Counter(vkey(v) for v in before.get("violations", []))
    va = collections.Counter(vkey(v) for v in after.get("violations", []))
    res["new"] = [list(k) for k in (va - vb).elements()]
    res["gone"] = [list(k) for k in (vb - va).elements()]
    ub, ua = before.get("unconnected_items", []), after.get("unconnected_items", [])
    eb = collections.Counter(edge(u) for u in ub)
    ea = collections.Counter(edge(u) for u in ua)
    res["unconnected"] = {"before": len(ub), "after": len(ua),
                          "cap": CAP_UNCONN in (len(ub), len(ua)),
                          "new_edges": [list(k) for k in (ea - eb).elements()],
                          "gone_edges": [list(k) for k in (eb - ea).elements()]}
    nb = collections.Counter(e[0] for e in eb.elements())
    na = collections.Counter(e[0] for e in ea.elements())
    res["nets_worse"] = {n: [nb.get(n, 0), na[n]] for n in na if na[n] > nb.get(n, 0)}
    res["nets_better"] = {n: [nb[n], na.get(n, 0)] for n in nb if na.get(n, 0) < nb[n]}
    res["parity"] = {"before": len(before.get("schematic_parity", [])),
                     "after": len(after.get("schematic_parity", []))}
    res["fail"] = bool(res["new"] or len(ua) > len(ub) or res["nets_worse"]
                       or res["parity"]["after"] > res["parity"]["before"])
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("before")
    ap.add_argument("after")
    ap.add_argument("--json", help="write the full comparison here")
    ap.add_argument("--show", type=int, default=20, help="list at most N new / gone items per section")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    r = compare(load(a.before), load(a.after))
    print("%-34s %-9s %7s %7s %7s" % ("type", "severity", "before", "after", "delta"))
    for t in r["types"]:
        print("%-34s %-9s %7d %7d %+7d%s" % (t["type"], t["severity"], t["before"], t["after"], t["delta"],
                                            "  CAP" if t["cap"] else ""))
    u = r["unconnected"]
    print("unconnected: %d -> %d%s" % (u["before"], u["after"], "  CAP (count with pcbnew)" if u["cap"] else ""))
    print("parity: %d -> %d" % (r["parity"]["before"], r["parity"]["after"]))
    for title, items in (("NEW violations", r["new"]), ("gone violations", r["gone"]),
                         ("NEW unconnected edges", u["new_edges"]), ("gone unconnected edges", u["gone_edges"])):
        if items:
            print("%s: %d" % (title, len(items)))
            for it in items[:a.show]:
                print("  " + json.dumps(it, ensure_ascii=False))
            if len(items) > a.show:
                print("  ... %d more" % (len(items) - a.show))
    if r["nets_worse"]:
        print("nets with MORE unconnected items: " + ", ".join(
            "%s %d->%d" % (n, b, c) for n, (b, c) in sorted(r["nets_worse"].items())))
    if r["nets_better"]:
        print("nets with fewer unconnected items: " + ", ".join(
            "%s %d->%d" % (n, b, c) for n, (b, c) in sorted(r["nets_better"].items())))
    print("RESULT: %s" % ("FAIL (something new or worse)" if r["fail"] else "no new findings"))
    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump(r, f, indent=1, ensure_ascii=False)
    return 1 if r["fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
