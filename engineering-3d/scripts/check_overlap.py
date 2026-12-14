#!/usr/bin/env python3
"""check_overlap.py: collision, clearance and keep-out check for a parametric 3D scene JSON.

Standard-library Python only (no numpy, no three.js, no CAD kernel).

Usage
  python3 check_overlap.py SCENE.json [SCENE2.json ...]
  python3 check_overlap.py --selftest
Options
  --tol MM        overlap deeper than this is an error (default 0.1)
  --clearance MM  also list non-contact pairs closer than MM (warnings; slower)
  --strict        keep-out intrusions and clearance hits become errors (exit 1)
  --json          print a JSON report instead of text
  --quiet         print only scenes with findings
Exit code
  0 clean; 1 an overlap deeper than --tol, a file that cannot be read or parsed, or (with
  --strict only) a keep-out / clearance hit; 2 scene (schema) errors only.

Scene format (units mm; extra keys are ignored)
  {"id": "...", "units": "mm", "frame": "x right, y up, z to the front; origin bottom centre",
   "box": {"W": 200, "H": 80, "D": 150, "cx": 0},        # optional envelope: x cx+-W/2, y 0..H, z +-D/2
   "boxes": {"<opt>": {...}},                             # optional envelope per option
   "outside_ok": ["jack", "plug", "cable", "nut"],        # categories allowed outside the envelope
   "skip_cats": ["lane"],                                 # overlays that are never solids
   "parts": [
     {"id": "lid", "cat": "lid", "kind": "box", "c": [x, y, z], "s": [sx, sy, sz], "rot": [rx, ry, rz],
      "contact": ["wall_*"]},                             # rot: degrees, Euler XYZ = Rx*Ry*Rz (three.js)
     {"id": "standoff_1", "kind": "cyl", "a": [x, y, z], "b": [x, y, z], "r": 2.5},
     {"id": "nut_1", "kind": "ring", "c": [...], "axis": [0, 0, 1], "r": 4, "t": 2},   # solid disc
     {"id": "coax_1", "kind": "tube", "pts": [[...], [...], ...], "r": 1.5, "opt": "variantA"}],
   "keepouts": [{"id": "ko_access", "c": [...], "s": [...], "rot": [...], "allow": ["plug_*"]}],
   "routes": [{"id": "r1", "pts": [[...], ...], "len": 123.4}]}
  contact: ids or '*' globs of parts this one really touches; those pairs are not checked.
  opt: the part belongs to one design option; each option is checked with the common parts.

Method
  Each part becomes convex primitives (oriented box, finite cylinder, capsule per tube segment;
  a ring is checked as a solid cylinder, which is conservative). For primitives A and B
      g = min over unit n of [hA(n) + hB(-n)]          (h = support function)
  is the penetration depth when g > 0 and minus the clearance when g <= 0. The minimum is
  searched over separating-axis candidates, a Fibonacci sphere and a pattern search, so the
  result is exact for these shapes up to the search tolerance (about 1e-6 mm in the self-test).
"""
import argparse
import fnmatch
import json
import math
import sys

REPORT_MIN = 0.001          # depths below 1 um count as touching
DEFAULT_OUTSIDE_OK = ["jack", "plug", "cable", "nut"]
DEFAULT_SKIP = ["lane"]


# ------------------------------------------------------------------ vectors
def sub(a, b): return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
def add(a, b): return [a[0] + b[0], a[1] + b[1], a[2] + b[2]]
def mul(a, s): return [a[0] * s, a[1] * s, a[2] * s]
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def cross(a, b): return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
def norm(a): return math.sqrt(dot(a, a))
def neg(a): return [-a[0], -a[1], -a[2]]


def unit(a):
    n = norm(a)
    return [a[0] / n, a[1] / n, a[2] / n] if n > 1e-12 else None


def mat_xyz(deg):
    """Rotation matrix for Euler XYZ in degrees (R = Rx * Ry * Rz, three.js order 'XYZ')."""
    r = [math.radians(d or 0.0) for d in (deg or [0, 0, 0])]
    a, b = math.cos(r[0]), math.sin(r[0])
    c, d = math.cos(r[1]), math.sin(r[1])
    e, f = math.cos(r[2]), math.sin(r[2])
    ae, af, be, bf = a * e, a * f, b * e, b * f
    return [[c * e, -c * f, d], [af + be * d, ae - bf * d, -b * c], [bf - ae * d, be + af * d, a * c]]


# ------------------------------------------------------------------ primitives
def obb(c, s, rot=None):
    m = mat_xyz(rot)
    return {"t": "obb", "c": list(c), "e": [s[0] / 2, s[1] / 2, s[2] / 2],
            "u": [[m[0][k], m[1][k], m[2][k]] for k in range(3)]}


def cyl(a, b, r):
    v = sub(b, a)
    return {"t": "cyl", "a": list(a), "b": list(b), "m": mul(add(a, b), 0.5), "d": unit(v), "hl": norm(v) / 2, "r": r}


def cap(a, b, r):
    return {"t": "cap", "a": list(a), "b": list(b), "d": unit(sub(b, a)), "r": r}


def sup(p, n):
    if p["t"] == "obb":
        return dot(n, p["c"]) + sum(p["e"][i] * abs(dot(n, p["u"][i])) for i in range(3))
    if p["t"] == "cyl":
        k = dot(n, p["d"])
        return dot(n, p["m"]) + p["hl"] * abs(k) + p["r"] * math.sqrt(max(0.0, 1 - k * k))
    return max(dot(n, p["a"]), dot(n, p["b"])) + p["r"]


def aabb(p):
    lo, hi = [0.0] * 3, [0.0] * 3
    for k in range(3):
        if p["t"] == "obb":
            x = sum(p["e"][i] * abs(p["u"][i][k]) for i in range(3))
            lo[k], hi[k] = p["c"][k] - x, p["c"][k] + x
        elif p["t"] == "cyl":
            x = p["hl"] * abs(p["d"][k]) + p["r"] * math.sqrt(max(0.0, 1 - p["d"][k] ** 2))
            lo[k], hi[k] = p["m"][k] - x, p["m"][k] + x
        else:
            lo[k] = min(p["a"][k], p["b"][k]) - p["r"]
            hi[k] = max(p["a"][k], p["b"][k]) + p["r"]
    return lo, hi


def axes_of(p):
    if p["t"] == "obb":
        return p["u"]
    return [p["d"]] if p.get("d") else []


def centre_of(p):
    if p["t"] == "obb":
        return p["c"]
    if p["t"] == "cyl":
        return p["m"]
    return mul(add(p["a"], p["b"]), 0.5)


def core_proj(p, x):
    """Closest point of the primitive's core (the box itself, or the axis segment) to x."""
    if p["t"] == "obb":
        v = sub(x, p["c"])
        q = list(p["c"])
        for i in range(3):
            q = add(q, mul(p["u"][i], max(-p["e"][i], min(p["e"][i], dot(v, p["u"][i])))))
        return q
    ab = sub(p["b"], p["a"])
    l2 = dot(ab, ab)
    t = max(0.0, min(1.0, dot(sub(x, p["a"]), ab) / l2)) if l2 > 1e-18 else 0.0
    return add(p["a"], mul(ab, t))


def box_gap(a, b):
    """AABB gap: > 0 apart (a lower bound of the true distance), <= 0 overlapping."""
    return max(max(a[0][k] - b[1][k], b[0][k] - a[1][k]) for k in range(3))


def _fib(n=160):
    out, ga = [], math.pi * (3 - math.sqrt(5))
    for i in range(n):
        y = 1 - 2 * (i + 0.5) / n
        r = math.sqrt(1 - y * y)
        out.append([math.cos(ga * i) * r, y, math.sin(ga * i) * r])
    return out


FIB = _fib()
WORLD = [[1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0]]
_seed = [12345]


def rnd():
    _seed[0] = (_seed[0] * 1664525 + 1013904223) % 4294967296
    return _seed[0] / 4294967296


def tangents(n):
    h = [1.0, 0, 0] if abs(n[0]) < 0.9 else [0, 1.0, 0]
    t1 = unit(cross(n, h))
    return t1, cross(n, t1)


def depth(A, B, stop=0.0):
    """Signed depth g (> 0 penetration, <= 0 minus clearance).

    Returns early as soon as a direction proves g <= -stop: stop=0 answers 'overlap or not',
    stop=c answers 'clearance at least c or not'."""
    def F(n):
        return sup(A, n) + sup(B, neg(n))
    axa, axb = axes_of(A), axes_of(B)
    kinks = axa + axb
    cands = []

    def push(v):
        u = unit(v) if v else None
        if u:
            cands.append(u)
            cands.append(neg(u))
    pa = centre_of(A)
    qb = core_proj(B, pa)
    for _ in range(40):
        pa = core_proj(A, qb)
        q2 = core_proj(B, pa)
        if norm(sub(q2, qb)) < 1e-12:
            qb = q2
            break
        qb = q2
    for v in (sub(qb, pa), sub(centre_of(B), centre_of(A))):
        push(v)
        for w in kinks:
            push(sub(v, mul(w, dot(v, w))))
    for w in kinks:
        push(w)
    for a in axa:
        for b in axb:
            push(cross(a, b))
    for w in WORLD:
        push(w)
    best, scored = math.inf, []
    for n in cands + FIB:
        f = F(n)
        if f <= -stop:
            return f
        best = min(best, f)
        scored.append((f, n))
    scored.sort(key=lambda x: x[0])
    starts = []
    for s in scored:
        if all(dot(t[1], s[1]) < math.cos(0.1) for t in starts):
            starts.append(s)
        if len(starts) >= 4:
            break
    for f, n in starts:
        step, fails, it = 0.25, 0, 0
        while step > 1e-9 and it < 3000:
            it += 1
            t1, t2 = tangents(n)
            ph = rnd() * math.pi / 4
            moved = False
            for k in range(8):
                ang = ph + k * math.pi / 4
                m = unit(add(n, add(mul(t1, step * math.cos(ang)), mul(t2, step * math.sin(ang)))))
                tries = [m]
                for w in kinks:
                    s2 = unit(sub(m, mul(w, dot(m, w))))
                    if s2:
                        tries.append(s2)
                for q in tries:
                    fq = F(q)
                    if fq < f - 1e-13:
                        f, n, moved = fq, q, True
                        break
                if moved:
                    break
            if f <= -stop:
                return f
            if moved:
                fails = 0
            else:
                fails += 1
                if fails >= 2:
                    step *= 0.5
                    fails = 0
        best = min(best, f)
    return best


# ------------------------------------------------------------------ scene handling
def is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def is_v3(v):
    return isinstance(v, list) and len(v) == 3 and all(is_num(x) for x in v)


def prims_of(p, errs):
    pid = p.get("id")
    kind = p.get("kind")

    def bad(msg):
        errs.append("part %s: %s" % (pid, msg))
        return None
    if kind == "box":
        if not is_v3(p.get("c")) or not is_v3(p.get("s")):
            return bad("box needs c [x,y,z] and s [sx,sy,sz]")
        if any(x <= 0 for x in p["s"]):
            return bad("box sizes must be > 0")
        if p.get("rot") is not None and not is_v3(p["rot"]):
            return bad("rot must be [rx,ry,rz] in degrees")
        return [obb(p["c"], p["s"], p.get("rot"))]
    if kind == "cyl":
        if not is_v3(p.get("a")) or not is_v3(p.get("b")) or not is_num(p.get("r")):
            return bad("cyl needs a, b, r")
        if p["r"] <= 0 or norm(sub(p["b"], p["a"])) < 1e-9:
            return bad("cyl needs r > 0 and a != b")
        return [cyl(p["a"], p["b"], p["r"])]
    if kind == "ring":
        if not (is_v3(p.get("c")) and is_v3(p.get("axis")) and is_num(p.get("r")) and is_num(p.get("t"))):
            return bad("ring needs c, axis, r, t")
        ax = unit(p["axis"])
        if not ax or p["r"] <= 0 or p["t"] <= 0:
            return bad("ring needs a non-zero axis, r > 0, t > 0")
        return [cyl(sub(p["c"], mul(ax, p["t"] / 2)), add(p["c"], mul(ax, p["t"] / 2)), p["r"])]
    if kind == "tube":
        pts = p.get("pts")
        if not (isinstance(pts, list) and len(pts) >= 2 and all(is_v3(x) for x in pts) and is_num(p.get("r")) and p["r"] > 0):
            return bad("tube needs pts (>= 2 points) and r > 0")
        out = []
        for i in range(1, len(pts)):
            if norm(sub(pts[i], pts[i - 1])) < 1e-9 and len(pts) > 2:
                continue
            c = cap(pts[i - 1], pts[i], p["r"])
            c["seg"] = i - 1
            out.append(c)
        return out
    return bad("unknown kind %r (box, cyl, ring, tube)" % kind)


def matches(pattern, pid):
    return fnmatch.fnmatchcase(pid, pattern)


def validate(scene, errs, warns):
    if not isinstance(scene.get("parts"), list):
        errs.append("scene has no parts list")
        return
    if scene.get("units", "mm") != "mm":
        errs.append("units must be 'mm' (found %r)" % scene.get("units"))
    if not isinstance(scene.get("frame"), str):
        warns.append("no 'frame' string: write down the axes, the origin and the unit")
    ids = []
    for p in scene["parts"]:
        if not isinstance(p, dict) or not isinstance(p.get("id"), str):
            errs.append("a part without a string id")
            continue
        ids.append(p["id"])
    seen = set()
    for i in ids:
        if i in seen:
            errs.append("duplicate id %s" % i)
        seen.add(i)
    for p in scene["parts"]:
        for c in (p.get("contact") or []) if isinstance(p, dict) else []:
            if not any(matches(c, i) for i in ids):
                warns.append("contact %r of %s matches no part" % (c, p.get("id")))
    for k in scene.get("keepouts") or []:
        if not (isinstance(k, dict) and is_v3(k.get("c")) and is_v3(k.get("s")) and all(x > 0 for x in k["s"])):
            errs.append("keep-out %s needs c and s > 0" % (k.get("id") if isinstance(k, dict) else k))
            continue
        for a in k.get("allow") or []:
            if not any(matches(a, i) for i in ids):
                warns.append("keep-out %s: allow %r matches no part" % (k.get("id"), a))
    for r in scene.get("routes") or []:
        pts = r.get("pts") if isinstance(r, dict) else None
        if not (isinstance(pts, list) and len(pts) >= 2 and all(is_v3(x) for x in pts)):
            continue
        plen = sum(norm(sub(pts[i], pts[i - 1])) for i in range(1, len(pts)))
        if is_num(r.get("len")) and abs(r["len"] - plen) > max(1.0, 0.03 * plen):
            warns.append("route %s: len %.1f mm but its polyline is %.1f mm" % (r.get("id"), r["len"], plen))


def envelope(scene, opt):
    def ok(b):
        return isinstance(b, dict) and all(is_num(b.get(k)) and b[k] > 0 for k in ("W", "H", "D"))
    boxes = scene.get("boxes") or {}
    if opt and ok(boxes.get(opt)):
        return boxes[opt]
    return scene["box"] if ok(scene.get("box")) else None


def check_option(scene, opt, tol, clearance):
    errs, parts = [], []
    skip = set(scene.get("skip_cats", DEFAULT_SKIP))
    for p in scene["parts"]:
        if not isinstance(p, dict) or not isinstance(p.get("id"), str):
            continue
        if opt and p.get("opt") and p["opt"] != opt:
            continue
        if p.get("cat") in skip:
            continue
        prims = prims_of(p, errs)
        if not prims:
            continue
        for q in prims:
            q["bb"] = aabb(q)
        lo = [min(q["bb"][0][k] for q in prims) for k in range(3)]
        hi = [max(q["bb"][1][k] for q in prims) for k in range(3)]
        parts.append({"p": p, "prims": prims, "bb": (lo, hi), "contact": list(p.get("contact") or [])})

    def is_contact(A, B):
        return any(matches(c, B["p"]["id"]) for c in A["contact"]) or any(matches(c, A["p"]["id"]) for c in B["contact"])
    parts.sort(key=lambda x: x["bb"][0][0])
    reach = max(clearance or 0.0, 0.0)
    hits, near = [], []
    for i, A in enumerate(parts):
        for B in parts[i + 1:]:
            if B["bb"][0][0] > A["bb"][1][0] + reach:
                break
            if box_gap(A["bb"], B["bb"]) > max(-REPORT_MIN, reach) or is_contact(A, B):
                continue
            worst, where = -math.inf, None
            for a in A["prims"]:
                for b in B["prims"]:
                    if box_gap(a["bb"], b["bb"]) > max(-REPORT_MIN, reach):
                        continue
                    g = depth(a, b, stop=reach)
                    if g > worst:
                        worst, where = g, (a.get("seg"), b.get("seg"))
            if worst > REPORT_MIN:
                hits.append({"a": A["p"]["id"], "b": B["p"]["id"], "depth": round(worst, 3),
                             "segA": where[0], "segB": where[1], "error": worst > tol})
            elif reach > 0 and worst > -reach:
                near.append({"a": A["p"]["id"], "b": B["p"]["id"], "clearance": round(-worst, 3)})
    warns = []
    by_id = {x["p"]["id"]: x for x in parts}
    for A in parts:
        for c in A["contact"]:
            if "*" in c or "?" in c or "[" in c or c not in by_id:
                continue
            g = box_gap(A["bb"], by_id[c]["bb"])
            if g > 0.5:
                warns.append("stale contact %s - %s: bounding boxes %.2f mm apart" % (A["p"]["id"], c, g))
    env = envelope(scene, opt)
    if env:
        ok_out = set(scene.get("outside_ok", DEFAULT_OUTSIDE_OK))
        cx = env["cx"] if is_num(env.get("cx")) else 0.0
        lim = ([cx - env["W"] / 2, 0.0, -env["D"] / 2], [cx + env["W"] / 2, env["H"], env["D"] / 2])
        for x in parts:
            if x["p"].get("cat") in ok_out:
                continue
            out = max(max(lim[0][k] - x["bb"][0][k], x["bb"][1][k] - lim[1][k]) for k in range(3))
            if out > 0.05:
                warns.append("%s (%s) extends %.2f mm outside the envelope" % (x["p"]["id"], x["p"].get("cat"), out))
    keep = []
    for k in scene.get("keepouts") or []:
        if not (isinstance(k, dict) and is_v3(k.get("c")) and is_v3(k.get("s")) and all(v > 0 for v in k["s"])):
            continue
        if opt and k.get("opt") and k["opt"] != opt:
            continue
        K = obb(k["c"], k["s"], k.get("rot") if is_v3(k.get("rot")) else None)
        kb = aabb(K)
        allow = list(k.get("allow") or [])
        found = []
        for x in parts:
            if any(matches(a, x["p"]["id"]) for a in allow) or box_gap(x["bb"], kb) > -tol:
                continue
            worst = -math.inf
            for q in x["prims"]:
                if box_gap(q["bb"], kb) <= -tol:
                    worst = max(worst, depth(q, K))
            if worst > tol:
                found.append("%s %.2f mm" % (x["p"]["id"], worst))
        if found:
            more = ", +%d more" % (len(found) - 6) if len(found) > 6 else ""
            keep.append("keep-out %s: intruded by %s%s" % (k.get("id"), ", ".join(found[:6]), more))
    hits.sort(key=lambda h: -h["depth"])
    near.sort(key=lambda h: h["clearance"])
    return {"opt": opt, "solids": len(parts), "hits": hits, "near": near, "errs": errs, "warns": warns, "keepouts": keep}


def check_scene(path, tol, clearance):
    rep = {"file": path, "errors": [], "warnings": [], "keepouts": [], "options": []}
    try:
        with open(path, encoding="utf-8") as fh:
            scene = json.load(fh)
    except (OSError, ValueError) as e:
        rep["errors"].append("cannot read / parse: %s" % e)
        rep["fatal"] = True
        return rep
    rep["id"] = scene.get("id")
    validate(scene, rep["errors"], rep["warnings"])
    if not isinstance(scene.get("parts"), list):
        return rep
    opts = sorted({p["opt"] for p in scene["parts"] if isinstance(p, dict) and isinstance(p.get("opt"), str)})
    seen_e, seen_w = set(), set()
    for o in opts or [None]:
        r = check_option(scene, o, tol, clearance)
        for e in r["errs"]:
            if e not in seen_e:
                seen_e.add(e)
                rep["errors"].append(e)
        for w in r["warns"]:
            if w not in seen_w:
                seen_w.add(w)
                rep["warnings"].append(w)
        for w in r["keepouts"]:
            if w not in seen_w:
                seen_w.add(w)
                rep["keepouts"].append(w)
        rep["options"].append({"opt": o, "solids": r["solids"], "hits": r["hits"], "near": r["near"]})
    return rep


# ------------------------------------------------------------------ self-test
def selftest():
    cases = []

    def T(name, g, want):
        ok = g <= 0 if want == "sep" else (g > 1 if want == "deep" else abs(g - want) <= 2e-3)
        cases.append((name, g, want, ok))
    T("boxes overlap 0.3 in x", depth(obb([0, 0, 0], [10, 10, 10]), obb([9.7, 2, 1], [10, 4, 4])), 0.3)
    T("boxes 0.05 apart", depth(obb([0, 0, 0], [10, 10, 10]), obb([10.05, 0, 0], [10, 10, 10])), "sep")
    T("45 deg corner 0.2 into a face",
      depth(obb([0, 0, 0], [10, 10, 10]), obb([5 + 5 * math.sqrt(2) - 0.2, 0, 0], [10, 10, 10], [0, 0, 45])), 0.2)
    T("45 deg corner 0.05 short of a face",
      depth(obb([0, 0, 0], [10, 10, 10]), obb([5 + 5 * math.sqrt(2) + 0.05, 0, 0], [10, 10, 10], [0, 0, 45])), "sep")
    T("parallel cylinders 0.3 deep", depth(cyl([0, 0, 0], [0, 0, 20], 2), cyl([3.7, 0, 5], [3.7, 0, 30], 2)), 0.3)
    T("parallel cylinders 0.05 apart", depth(cyl([0, 0, 0], [0, 0, 20], 2), cyl([4.05, 0, 5], [4.05, 0, 30], 2)), "sep")
    T("staggered cylinders apart", depth(cyl([0, 0, 0], [0, 0, 10], 4.6), cyl([6.45, 7.2, 0], [6.45, 7.2, 10], 4.6)), "sep")
    s = 1.9 / math.sqrt(2)
    T("cylinder 0.1 into a box edge (diagonal)",
      depth(obb([5, 5, 0], [10, 10, 20]), cyl([10 + s, 10 + s, -5], [10 + s, 10 + s, 5], 2)), 0.1)
    s = 2.05 / math.sqrt(2)
    T("cylinder 0.05 off a box edge (diagonal)",
      depth(obb([5, 5, 0], [10, 10, 20]), cyl([10 + s, 10 + s, -5], [10 + s, 10 + s, 5], 2)), "sep")
    T("capsule 0.5 into a box top", depth(obb([0, 0, 0], [20, 2, 20]), cap([-30, 1.5, 3], [30, 1.5, -2], 1)), 0.5)
    T("crossed cylinders 0.2 deep", depth(cyl([-10, 0, 0], [10, 0, 0], 1), cyl([0, 1.8, -10], [0, 1.8, 10], 1)), 0.2)
    T("crossed cylinders 0.02 apart", depth(cyl([-10, 0, 0], [10, 0, 0], 1), cyl([0, 2.02, -10], [0, 2.02, 10], 1)), "sep")
    T("cylinder starting inside a tilted box: deep",
      depth(obb([0, 0, 0], [10, 10, 10], [30, 20, 10]), cyl([0, 0, 0], [0, 0, 30], 1)), "deep")
    T("rot [0,90,0] turns the long x side to z: overlap 0.7",
      depth(obb([0, 0, 0], [10, 1, 1], [0, 90, 0]), obb([0, 0, 4.8], [1, 1, 1])), 0.7)
    T("rot [0,90,0]: nothing left at x 4.8", depth(obb([0, 0, 0], [10, 1, 1], [0, 90, 0]), obb([4.8, 0, 0], [1, 1, 1])), "sep")
    T("rot [0,15,0] corner vs box 0.1 short",
      depth(obb([30, 32, 50], [1.6, 40, 20], [0, 15, 0]), obb([30, 32, 59.87 + 0.1 + 1], [10, 10, 2])), "sep")
    T("full search: boxes 0.7 apart give clearance 0.7",
      -depth(obb([0, 0, 0], [10, 10, 10]), obb([10.7, 3, 0], [10, 10, 10]), stop=5.0), 0.7)
    T("full search: crossed cylinders 0.4 apart give clearance 0.4",
      -depth(cyl([-10, 0, 0], [10, 0, 0], 1), cyl([0, 2.4, -10], [0, 2.4, 10], 1), stop=5.0), 0.4)
    r = [math.radians(d) for d in (20, 30, 40)]
    Rx = [[1, 0, 0], [0, math.cos(r[0]), -math.sin(r[0])], [0, math.sin(r[0]), math.cos(r[0])]]
    Ry = [[math.cos(r[1]), 0, math.sin(r[1])], [0, 1, 0], [-math.sin(r[1]), 0, math.cos(r[1])]]
    Rz = [[math.cos(r[2]), -math.sin(r[2]), 0], [math.sin(r[2]), math.cos(r[2]), 0], [0, 0, 1]]

    def mm(A, B):
        return [[sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    P, M = mm(mm(Rx, Ry), Rz), mat_xyz([20, 30, 40])
    err = max(abs(P[i][j] - M[i][j]) for i in range(3) for j in range(3))
    cases.append(("mat_xyz == Rx*Ry*Rz", err, 0, err < 1e-12))
    fails = 0
    for name, g, want, ok in cases:
        fails += 0 if ok else 1
        print("%s  %s: g = %.5f (want %s)" % ("ok  " if ok else "FAIL", name, g, want))
    print("%d of %d self-tests FAILED" % (fails, len(cases)) if fails else "all %d self-tests passed" % len(cases))
    return 1 if fails else 0


# ------------------------------------------------------------------ CLI
def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("scenes", nargs="*")
    ap.add_argument("--tol", type=float, default=0.1)
    ap.add_argument("--clearance", type=float, default=0.0)
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if not a.scenes:
        ap.error("name at least one scene JSON (or --selftest)")
    reps = [check_scene(f, a.tol, a.clearance) for f in a.scenes]
    code = 0
    for r in reps:
        over = any(h["error"] for o in r["options"] for h in o["hits"])
        near = any(o["near"] for o in r["options"])
        if r.get("fatal") or over or (a.strict and (r["keepouts"] or near)):
            code = 1
        elif r["errors"] and code == 0:
            code = 2
    if a.json:
        print(json.dumps(reps, indent=1))
        return code
    for r in reps:
        findings = r["errors"] or r["warnings"] or r["keepouts"] or any(o["hits"] or o["near"] for o in r["options"])
        if a.quiet and not findings:
            continue
        print("== %s (%s)" % (r["file"], r.get("id")))
        for e in r["errors"]:
            print("  ERROR   %s" % e)
        for o in r["options"]:
            tag = "option %s" % o["opt"] if o["opt"] else "scene"
            print("  %s: %d solids, %d overlaps, %d close pairs" % (tag, o["solids"], len(o["hits"]), len(o["near"])))
            for h in o["hits"]:
                print("    %s %s <-> %s  %.3f mm" % ("OVERLAP" if h["error"] else "minor  ", h["a"], h["b"], h["depth"]))
            for n in o["near"]:
                print("    close   %s <-> %s  clearance %.3f mm" % (n["a"], n["b"], n["clearance"]))
        for w in r["keepouts"]:
            print("  %s %s" % ("ERROR  " if a.strict else "warning", w))
        for w in r["warnings"]:
            print("  warning %s" % w)
    print("exit %d (0 clean, 1 overlap%s, 2 scene errors)" % (code, " / keep-out / clearance" if a.strict else ""))
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
