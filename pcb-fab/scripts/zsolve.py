"""zsolve.py - quasi-static 2D field solver for outer-layer PCB lines (numpy only).

Usage (all lengths in mm):
    python3 zsolve.py --h H --er ER [--t T] [--mask-t MT] [--mask-er MER] [--d CELL] check  --w W
    python3 zsolve.py --h H --er ER ... single --w W [--gap G]
    python3 zsolve.py --h H --er ER ... diff   --w W --s S [--gap G]
    python3 zsolve.py ... --json single --w W     (one JSON object instead of text)

Geometry: rectangular conductors of thickness T on the outer copper, dielectric H (er ER)
between them and a solid reference plane, optional conformal solder mask (thickness MT,
permittivity MER) over the conductors and the gaps, air above. 'single' without --gap is a
plain microstrip; with --gap it is a coplanar waveguide with ground (CPWG), side grounds of
the given gap. 'diff' is an edge-coupled pair (spacing S), optionally with side grounds.

Method: finite-difference Laplace on a uniform grid (cell --d), red-black SOR. Conductors are
fixed-potential cells; the plane is the bottom boundary; the box top and sides are grounded
far away (--box-w, --box-h). Capacitance from the field energy W = 1/2 eps0 sum(er |grad V|^2):
single-ended C = 2W at V = 1; odd mode C = W at +1 / -1; even mode C = W at +1 / +1.
Z = 1 / (c sqrt(C C_air)). No frequency dependence, roughness or etch trapezoid.

'check' compares the solver (no mask, no side grounds) with Hammerstad-Jensen plus the
thickness correction (Wadell 3.3.4). Run it on every new stack and report the offset.
Every result is printed bare and with mask.
"""
import argparse
import json
import math
import sys

import numpy as np

C0 = 299792458.0
E0 = 8.8541878128e-12


def solve(conds, p, mask):
    """conds: list of (x0, x1, V) strips on the outer copper (y = H .. H + T), x centred on 0.
    Returns the field energy per unit length with dielectric and with air."""
    d = p.d
    nx, ny = int(round(p.box_w / d)) + 1, int(round(p.box_h / d)) + 1
    xs = (np.arange(nx) - (nx - 1) / 2) * d
    ys = np.arange(ny) * d
    jh, jt = int(round(p.h / d)), int(round((p.h + p.t) / d))
    if jt <= jh:
        sys.exit("cell --d %.4f is too coarse for copper --t %.4f" % (d, p.t))
    fixed = np.zeros((ny, nx), bool)
    v0 = np.zeros((ny, nx))
    fixed[0, :] = fixed[-1, :] = True
    fixed[:, 0] = fixed[:, -1] = True
    for x0, x1, v in conds:
        ix = (xs >= x0 - 1e-9) & (xs <= x1 + 1e-9)
        fixed[jh:jt + 1, ix] = True
        v0[jh:jt + 1, ix] = v
    out = []
    for diel in (True, False):
        cy = (ys[:-1] + ys[1:]) / 2
        cx = (xs[:-1] + xs[1:]) / 2
        eps = np.ones((ny - 1, nx - 1))
        if diel:
            eps[cy < p.h, :] = p.er
            if mask and p.mask_t > 0:
                cond_x = np.zeros(nx - 1, bool)
                for x0, x1, _ in conds:
                    cond_x |= (cx >= x0) & (cx <= x1)
                for i in range(nx - 1):
                    base = p.h + p.t if cond_x[i] else p.h
                    eps[(cy >= base) & (cy < base + p.mask_t), i] = p.mask_er
        ep = np.pad(eps, ((0, 0), (1, 1)), mode="edge")
        ev = (ep[:, :-1] + ep[:, 1:]) / 2          # vertical links, (ny-1, nx)
        eq = np.pad(eps, ((1, 1), (0, 0)), mode="edge")
        eh = (eq[:-1, :] + eq[1:, :]) / 2          # horizontal links, (ny, nx-1)
        v = v0.copy()
        free = ~fixed
        jj, ii = np.indices((ny, nx))
        red = free & ((jj + ii) % 2 == 0)
        black = free & ((jj + ii) % 2 == 1)
        s = np.zeros((ny, nx))
        s[1:-1, 1:-1] = ev[:-1, 1:-1] + ev[1:, 1:-1] + eh[1:-1, :-1] + eh[1:-1, 1:]
        s[s == 0] = 1
        w = 1.97
        for _ in range(p.maxit):
            dmax = 0.0
            for m in (red, black):
                nb = np.zeros((ny, nx))
                nb[1:-1, 1:-1] = (ev[:-1, 1:-1] * v[:-2, 1:-1] + ev[1:, 1:-1] * v[2:, 1:-1]
                                  + eh[1:-1, :-1] * v[1:-1, :-2] + eh[1:-1, 1:] * v[1:-1, 2:])
                delta = (nb / s - v)[m]
                v[m] += w * delta
                dmax = max(dmax, float(np.abs(delta).max()))
            if dmax < p.tol:
                break
        gx = np.diff(v, axis=1)
        gy = np.diff(v, axis=0)
        out.append(0.5 * E0 * (np.sum(eh * gx ** 2) + np.sum(ev * gy ** 2)))
    return out[0], out[1]


def side_grounds(inner_edge, gap, p):
    far = p.box_w / 2
    return [(-far, -inner_edge - gap, 0.0), (inner_edge + gap, far, 0.0)]


def z_single(w, gap, p, mask):
    conds = [(-w / 2, w / 2, 1.0)]
    if gap is not None:
        conds += side_grounds(w / 2, gap, p)
    wd, wa = solve(conds, p, mask)
    c, ca = 2 * wd, 2 * wa
    return {"z0": 1 / (C0 * math.sqrt(c * ca)), "eeff": c / ca}


def z_diff(w, s, gap, p, mask):
    a = s / 2
    res = {}
    for mode, vn in (("odd", -1.0), ("even", 1.0)):
        conds = [(a, a + w, 1.0), (-a - w, -a, vn)]
        if gap is not None:
            conds += side_grounds(a + w, gap, p)
        wd, wa = solve(conds, p, mask)
        res[mode] = 1 / (C0 * math.sqrt(wd * wa))
    return {"zdiff": 2 * res["odd"], "zcomm": res["even"] / 2,
            "zodd": res["odd"], "zeven": res["even"]}


def hammerstad(w, h, er, t):
    """Microstrip, Hammerstad-Jensen with the thickness correction (Wadell 3.3.4), no mask."""
    dw = t / math.pi * math.log(1 + 4 * math.e / (t / h * (1 / math.tanh(math.sqrt(6.517 * w / h))) ** 2))
    dwr = 0.5 * (1 + 1 / math.cosh(math.sqrt(er - 1))) * dw

    def z0air(u):
        f = 6 + (2 * math.pi - 6) * math.exp(-((30.666 / u) ** 0.7528))
        return 60 * math.log(f / u + math.sqrt(1 + (2 / u) ** 2))

    def eeff(u):
        a = 1 + math.log((u ** 4 + (u / 52) ** 2) / (u ** 4 + 0.432)) / 49 + math.log(1 + (u / 18.1) ** 3) / 18.7
        b = 0.564 * ((er - 0.9) / (er + 3)) ** 0.053
        return (er + 1) / 2 + (er - 1) / 2 * (1 + 10 / u) ** (-a * b)

    u1, ur = (w + dw) / h, (w + dwr) / h
    return z0air(ur) / math.sqrt(eeff(ur) * z0air(u1) / z0air(ur))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--h", type=float, required=True, help="dielectric between line and reference plane, mm")
    ap.add_argument("--er", type=float, required=True, help="relative permittivity of that dielectric")
    ap.add_argument("--t", type=float, default=0.035, help="outer copper thickness, mm (default 0.035 = 1 oz)")
    ap.add_argument("--mask-t", type=float, default=0.010, help="solder mask thickness, mm (default 0.010)")
    ap.add_argument("--mask-er", type=float, default=3.8, help="solder mask permittivity (default 3.8)")
    ap.add_argument("--d", type=float, default=0.005, help="grid cell, mm (default 0.005)")
    ap.add_argument("--box-w", type=float, default=5.0, help="box width, mm (default 5.0)")
    ap.add_argument("--box-h", type=float, default=1.6, help="box height above the plane, mm (default 1.6)")
    ap.add_argument("--tol", type=float, default=2e-6, help="SOR stop criterion (default 2e-6)")
    ap.add_argument("--maxit", type=int, default=40000, help="SOR iteration limit (default 40000)")
    ap.add_argument("--json", action="store_true", help="print one JSON object")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="solver vs Hammerstad-Jensen, plain microstrip, no mask")
    c.add_argument("--w", type=float, required=True)
    s1 = sub.add_parser("single", help="microstrip, or CPWG with --gap")
    s1.add_argument("--w", type=float, required=True)
    s1.add_argument("--gap", type=float, default=None)
    s2 = sub.add_parser("diff", help="edge-coupled pair, optional side grounds with --gap")
    s2.add_argument("--w", type=float, required=True)
    s2.add_argument("--s", type=float, required=True)
    s2.add_argument("--gap", type=float, default=None)
    p = ap.parse_args()

    res = {"stack": {"h": p.h, "er": p.er, "t": p.t, "mask_t": p.mask_t, "mask_er": p.mask_er, "d": p.d},
           "cmd": p.cmd}
    if p.cmd == "check":
        z = z_single(p.w, None, p, mask=False)
        hj = hammerstad(p.w, p.h, p.er, p.t)
        res.update({"w": p.w, "solver_z0": z["z0"], "solver_eeff": z["eeff"], "hammerstad_z0": hj,
                    "offset_pct": 100 * (z["z0"] - hj) / hj})
    elif p.cmd == "single":
        res.update({"w": p.w, "gap": p.gap,
                    "bare": z_single(p.w, p.gap, p, mask=False),
                    "mask": z_single(p.w, p.gap, p, mask=True)})
    else:
        res.update({"w": p.w, "s": p.s, "gap": p.gap,
                    "bare": z_diff(p.w, p.s, p.gap, p, mask=False),
                    "mask": z_diff(p.w, p.s, p.gap, p, mask=True)})

    if p.json:
        print(json.dumps(res, indent=1))
        return
    print("stack: h %.4f er %.2f t %.4f, mask %.4f er %.2f, grid %.4f mm"
          % (p.h, p.er, p.t, p.mask_t, p.mask_er, p.d))
    if p.cmd == "check":
        print("microstrip w %.3f, no mask: solver %.2f ohm (eeff %.3f), Hammerstad-Jensen %.2f ohm, offset %+.1f %%"
              % (p.w, res["solver_z0"], res["solver_eeff"], res["hammerstad_z0"], res["offset_pct"]))
    elif p.cmd == "single":
        kind = "CPWG gap %.3f" % p.gap if p.gap is not None else "microstrip"
        for k in ("bare", "mask"):
            print("%s, w %.3f, %-4s Z0 %.2f ohm  eeff %.3f" % (kind, p.w, k, res[k]["z0"], res[k]["eeff"]))
    else:
        kind = "pair, side ground gap %.3f" % p.gap if p.gap is not None else "pair, no side ground"
        print(kind)
        for k in ("bare", "mask"):
            r = res[k]
            print("w %.3f s %.3f %-5s Zdiff %.2f  Zcomm %.2f  Zodd %.2f  Zeven %.2f ohm"
                  % (p.w, p.s, k, r["zdiff"], r["zcomm"], r["zodd"], r["zeven"]))


if __name__ == "__main__":
    main()
