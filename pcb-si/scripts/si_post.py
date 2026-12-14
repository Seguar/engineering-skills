#!/usr/bin/env python3
"""si_post.py - numpy-only SI post-processing helpers for Touchstone files.

Subcommands (run `si_post.py <cmd> --help` for options):
  ports  FILE.sNp                 port map from CST header comments
  mm     FILE.s4p                 mixed-mode summary (Sdd11, Sdd21, Scd11, Scd21)
  tdr    FILE.sNp                 TDR impedance from S11 or Sdd11 (CSV + min/max)
  line   FILE.s2p|s4p --length L  gamma / Zc / loss per mm / eps_eff of a straight run
  eye    FILE.s2p|s4p --rate G    PRBS7 eye height / width through S21 or Sdd21
  portz  Model.log                last adaptive-pass port Z per port / mode (CST)

Conventions:
  - 4-port pair files are ordered [P1, N1, P2, N2] by default; use --order to remap
    (1-based Touchstone port numbers), or rely on the CST header map (--from-header).
  - Mixed mode: [D1, D2, C1, C2], differential z0 = 2 * z0, common z0 = z0 / 2.
  - TDR: Gaussian step, tr(10-90) = 0.3394 / f3dB, cumulative sum started at -4 tr.
  - Eye: NRZ +-1, PRBS7 (x^7 + x^6 + 1, seed 0x7f) x 4, first 20 bits skipped,
    Gaussian edge tr(10-90) = 1.519 * tr(20-80), optional FFE normalised to sum|taps| = 1.
Only numpy is needed. Tested on synthetic data only; not run end to end on study data.
"""
import argparse
import json
import math
import re
import sys

import numpy as np

UNITS = {"hz": 1.0, "khz": 1e3, "mhz": 1e6, "ghz": 1e9}


# ----------------------------------------------------------------- Touchstone
def read_touchstone(path):
    """Return (f_Hz, S[nf, n, n], z0, header_comments)."""
    m = re.search(r"\.s(\d+)p$", path, re.I)
    if not m:
        raise SystemExit("cannot tell the port count from the extension: %s" % path)
    n = int(m.group(1))
    unit, fmt, z0 = 1e9, "ma", 50.0
    comments, nums = [], []
    seen_option = False
    with open(path, "r", encoding="latin-1") as fh:
        for line in fh:
            s = line.strip()
            if not s:
                continue
            if s.startswith("!"):
                if not seen_option:
                    comments.append(s)
                continue
            if s.startswith("#"):
                seen_option = True
                tok = s[1:].lower().split()
                for i, t in enumerate(tok):
                    if t in UNITS:
                        unit = UNITS[t]
                    elif t in ("ri", "ma", "db"):
                        fmt = t
                    elif t == "r" and i + 1 < len(tok):
                        z0 = float(tok[i + 1])
                continue
            if s.startswith("["):
                raise SystemExit("Touchstone v2 keywords are not supported: %s" % s)
            s = s.split("!")[0]
            nums.extend(float(x) for x in s.split())
    per = 1 + 2 * n * n
    arr = np.array(nums)
    if arr.size % per:
        raise SystemExit("data length %d is not a multiple of %d" % (arr.size, per))
    arr = arr.reshape(-1, per)
    f = arr[:, 0] * unit
    a, b = arr[:, 1::2], arr[:, 2::2]
    if fmt == "ri":
        v = a + 1j * b
    elif fmt == "ma":
        v = a * np.exp(1j * np.deg2rad(b))
    else:
        v = 10 ** (a / 20) * np.exp(1j * np.deg2rad(b))
    S = v.reshape(-1, n, n)
    if n == 2:  # Touchstone v1 2-port order is S11 S21 S12 S22
        S = S.transpose(0, 2, 1)
    return f, S, z0, comments


def write_touchstone(path, f, S, z0=50.0):
    """Write RI Touchstone v1 (GHz)."""
    n = S.shape[1]
    with open(path, "w") as fh:
        fh.write("# GHz S RI R %g\n" % z0)
        for k in range(len(f)):
            M = S[k].T if n == 2 else S[k]
            vals = []
            for v in M.reshape(-1):
                vals += ["%.9e" % v.real, "%.9e" % v.imag]
            fh.write("%.9e %s\n" % (f[k] / 1e9, " ".join(vals)))


def cst_port_map(comments):
    """Parse '! Touchstone port n = CST MWS port k ... mode m' header lines."""
    rows = []
    for c in comments:
        m = re.search(r"Touchstone port\s+(\d+)\s*=\s*CST MWS port\s+(\S+?)\b.*?mode\s+(\d+)", c, re.I)
        if m:
            rows.append((int(m.group(1)), m.group(2), int(m.group(3))))
        else:
            m = re.search(r"Touchstone port\s+(\d+)\s*=\s*CST MWS port\s+(\S+)", c, re.I)
            if m:
                rows.append((int(m.group(1)), m.group(2), 1))
    return rows


def pair_order(args, comments, n):
    if n != 4:
        raise SystemExit("a pair file must have 4 ports, this one has %d" % n)
    if args.order:
        order = [int(x) - 1 for x in args.order.split(",")]
    elif getattr(args, "from_header", False):
        pm = cst_port_map(comments)
        if len(pm) != 4:
            raise SystemExit("header port map has %d entries, need 4; use --order" % len(pm))

        def key(r):
            p = r[1]
            return (int(p) if p.isdigit() else p, r[2])
        order = [r[0] - 1 for r in sorted(pm, key=key)]
    else:
        order = [0, 1, 2, 3]
    return order


def mixed_mode(S, order):
    """[P1, N1, P2, N2] single-ended -> [D1, D2, C1, C2] mixed mode."""
    S = S[:, order][:, :, order]
    r = 1 / math.sqrt(2)
    M = np.array([[r, -r, 0, 0], [0, 0, r, -r], [r, r, 0, 0], [0, 0, r, r]])
    return np.einsum("ij,fjk,lk->fil", M, S, M)


def db(x):
    return 20 * np.log10(np.maximum(np.abs(x), 1e-30))


def at(f, y, fq):
    return complex(np.interp(fq, f, y.real) + 1j * np.interp(fq, f, y.imag))


def uniform_from_dc(f, y, df=None):
    """Resample y(f) on a uniform grid from DC: DC = real part of the first sample."""
    if df is None:
        df = float(np.min(np.diff(f)))
    fg = np.arange(0.0, f[-1] + df / 2, df)
    f2 = np.concatenate([[0.0], f]) if f[0] > 0 else f
    y2 = np.concatenate([[y[0].real + 0j], y]) if f[0] > 0 else y.copy()
    yg = np.interp(fg, f2, y2.real) + 1j * np.interp(fg, f2, y2.imag)
    return fg, yg, df


def gauss(fg, tr):
    f3 = 0.3394 / tr
    return np.exp(-math.log(2) / 2 * (fg / f3) ** 2)


# ----------------------------------------------------------------- TDR
def tdr(f, s11, z0, tr):
    fg, sg, df = uniform_from_dc(f, s11)
    n = len(fg)
    nfft = 1 << int(math.ceil(math.log2(16 * n)))
    spec = np.zeros(nfft // 2 + 1, complex)
    spec[:n] = sg * gauss(fg, tr)
    h = np.fft.irfft(spec, nfft)
    dt = 1.0 / (nfft * df)
    n0 = int(round(4 * tr / dt))
    step = np.cumsum(np.roll(h, n0))[n0:]
    rho = np.clip(step, -0.99, 0.99)
    z = z0 * (1 + rho) / (1 - rho)
    t = np.arange(len(z)) * dt
    return t, z


# ----------------------------------------------------------------- line model
def s_to_abcd(S, z0):
    s11, s12, s21, s22 = S[:, 0, 0], S[:, 0, 1], S[:, 1, 0], S[:, 1, 1]
    d = 2 * s21
    A = ((1 + s11) * (1 - s22) + s12 * s21) / d
    B = z0 * ((1 + s11) * (1 + s22) - s12 * s21) / d
    C = ((1 - s11) * (1 - s22) - s12 * s21) / d / z0
    return A, B, C


def line_model(f, S2, z0, length_m):
    A, B, C = s_to_abcd(S2, z0)
    zc = np.sqrt(B / C)
    zc = np.where(zc.real < 0, -zc, zc)
    e = A + B / zc
    gamma = (np.log(np.abs(e)) + 1j * np.unwrap(np.angle(e))) / length_m
    return zc, gamma


# ----------------------------------------------------------------- eye
def prbs7(nbits, seed=0x7F):
    state, out = seed & 0x7F, []
    for _ in range(nbits):
        new = ((state >> 6) ^ (state >> 5)) & 1
        out.append(state & 1)
        state = ((state << 1) | new) & 0x7F
    return np.array(out)


def eye(f, h21, rate, tr2080, taps, osr=32, reps=4, skip=20):
    bits = np.tile(prbs7(127), reps)
    sym = 2.0 * bits - 1
    if taps:
        t = np.array(taps, float)
        t = t / np.sum(np.abs(t))
        tx = np.zeros_like(sym)
        for k, c in enumerate(t):
            tx += c * np.roll(sym, k - int(np.argmax(np.abs(t))))
    else:
        tx = sym
    x = np.repeat(tx, osr)
    ideal = np.repeat(sym, osr)
    N = len(x)
    fs = rate * osr
    fx = np.fft.rfftfreq(N, 1 / fs)
    fg, hg, _ = uniform_from_dc(f, h21)
    H = np.interp(fx, fg, hg.real, right=0.0) + 1j * np.interp(fx, fg, hg.imag, right=0.0)
    tr1090 = 1.519 * tr2080
    y = np.fft.irfft(np.fft.rfft(x) * H * gauss(fx, tr1090), N)
    xc = np.fft.irfft(np.fft.rfft(y - y.mean()) * np.conj(np.fft.rfft(ideal - ideal.mean())), N)
    lag = int(np.argmax(xc))
    y = np.roll(y, -lag)
    nb = len(bits)
    ones, opens = [], []
    yb = y.reshape(nb, osr)[skip:]
    bb = bits[skip:]
    span = yb[bb == 1].mean() - yb[bb == 0].mean()
    for ph in range(osr):
        v = yb[:, ph]
        opens.append(v[bb == 1].min() - v[bb == 0].max())
    opens = np.array(opens)
    return {
        "height_rel": round(float(max(opens.max(), 0.0) / span), 3),
        "best_phase_ui": round(float(np.argmax(opens)) / osr, 3),
        "width_ui": round(float(np.mean(opens > 0)), 3),
        "delay_ps": round(float((lag % (127 * osr)) / fs * 1e12), 1),
        "height_note": "best opening / mean one-zero distance over all phases; can exceed 1 for a near-ideal channel",
        "osr": osr, "bits": int(nb), "skipped": skip,
    }


# ----------------------------------------------------------------- CLI
def cmd_ports(a):
    _, S, z0, com = read_touchstone(a.file)
    pm = cst_port_map(com)
    print("ports %d, z0 %g" % (S.shape[1], z0))
    if not pm:
        print("no CST port map in the header")
    for tp, cp, mode in pm:
        print("Touchstone port %d = CST port %s mode %d" % (tp, cp, mode))


def cmd_mm(a):
    f, S, z0, com = read_touchstone(a.file)
    Smm = mixed_mode(S, pair_order(a, com, S.shape[1]))
    fmax = a.fmax * 1e9 if a.fmax else f[-1]
    sel = f <= fmax
    out = {"file": a.file, "zdiff": 2 * z0, "zcomm": z0 / 2, "fmax_GHz": fmax / 1e9, "points": {}}
    names = {"Sdd11": (0, 0), "Sdd21": (1, 0), "Scd11": (2, 0), "Scd21": (3, 0)}
    for fq in [float(x) for x in a.at.split(",")]:
        out["points"]["%g GHz" % fq] = {k: round(float(db(at(f, Smm[:, i, j], fq * 1e9))), 2)
                                        for k, (i, j) in names.items()}
    out["worst_Sdd11_dB"] = round(float(db(Smm[sel, 0, 0]).max()), 2)
    out["worst_Scd21_dB"] = round(float(db(Smm[sel, 3, 0]).max()), 2)
    out["min_Sdd21_dB"] = round(float(db(Smm[sel, 1, 0]).min()), 2)
    if a.write:
        write_touchstone(a.write, f, Smm, z0)
        out["written"] = a.write + " (mixed mode [D1, D2, C1, C2]; header z0 is nominal)"
    print(json.dumps(out, indent=1))


def cmd_tdr(a):
    f, S, z0, com = read_touchstone(a.file)
    if a.diff:
        Smm = mixed_mode(S, pair_order(a, com, S.shape[1]))
        i = 0 if a.port == 1 else 1
        s11, zref = Smm[:, i, i], 2 * z0
    else:
        s11, zref = S[:, a.port - 1, a.port - 1], z0
    t, z = tdr(f, s11, zref, a.tr * 1e-12)
    w = (t >= a.t0 * 1e-12) & (t <= a.t1 * 1e-12) if a.t1 else np.ones_like(t, bool)
    k1, k2 = np.argmin(np.where(w, z, np.inf)), np.argmax(np.where(w, z, -np.inf))
    print(json.dumps({"zref": zref, "tr_ps": a.tr, "z_start": round(float(z[0]), 2),
                      "z_end": round(float(z[-1]), 2),
                      "z_min": [round(float(z[k1]), 2), round(float(t[k1] * 1e12), 1)],
                      "z_max": [round(float(z[k2]), 2), round(float(t[k2] * 1e12), 1)],
                      "note": "z_min / z_max as [ohm, round-trip ps]; z_end should settle at zref"}, indent=1))
    if a.csv:
        np.savetxt(a.csv, np.c_[t * 1e12, z], delimiter=",", header="t_roundtrip_ps,z_ohm", comments="")


def cmd_line(a):
    f, S, z0, com = read_touchstone(a.file)
    if S.shape[1] == 4:
        S2 = mixed_mode(S, pair_order(a, com, 4))[:, :2, :2]
        zref = 2 * z0
    else:
        S2, zref = S, z0
    zc, g = line_model(f, S2, zref, a.length * 1e-3)
    rows = []
    for fq in [float(x) for x in a.at.split(",")]:
        k = int(np.argmin(np.abs(f - fq * 1e9)))
        beta = g[k].imag
        rows.append({"f_GHz": round(f[k] / 1e9, 4), "Zc_re": round(float(zc[k].real), 2),
                     "Zc_im": round(float(zc[k].imag), 2),
                     "loss_dB_per_mm": round(float(8.6859 * g[k].real * 1e-3), 4),
                     "eps_eff": round(float((beta * 299792458.0 / (2 * math.pi * f[k])) ** 2), 3)})
    print(json.dumps({"file": a.file, "zref": zref, "length_mm": a.length, "rows": rows}, indent=1))


def cmd_eye(a):
    f, S, z0, com = read_touchstone(a.file)
    if S.shape[1] == 4:
        h = mixed_mode(S, pair_order(a, com, 4))[:, 1, 0]
    else:
        h = S[:, 1, 0]
    taps = [float(x) for x in a.ffe.split(",")] if a.ffe else None
    r = eye(f, h, a.rate * 1e9, a.tr2080 * 1e-12, taps)
    r.update({"rate_Gbps": a.rate, "tr2080_ps": a.tr2080, "ffe": taps,
              "not_modelled": "drivers, compression, crosstalk, power integrity, fab tolerance"})
    print(json.dumps(r, indent=1))


def cmd_portz(a):
    passes, rows = 0, {}
    pat = re.compile(r"^\s*(\d+)\s+(\d+)\s+QTEM\s+(\S+)\s+\S+\s+(\S+)")
    with open(a.file, "r", encoding="latin-1") as fh:
        for line in fh:
            m = re.search(r"Pass (\d+) successfully", line)
            if m:
                passes = int(m.group(1))
            m = pat.match(line)
            if m:
                rows["%s/%s" % (m.group(1), m.group(2))] = m.group(4)
    print("passes %d" % passes)
    for k in sorted(rows, key=lambda s: tuple(int(x) for x in s.split("/"))):
        print("port/mode %-6s Zline %s" % (k, rows[k]))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sp = p.add_subparsers(dest="cmd", required=True)

    def pair_opts(q):
        q.add_argument("--order", help="1-based ports as P1,N1,P2,N2 (default 1,2,3,4)")
        q.add_argument("--from-header", action="store_true",
                       help="order by CST port then mode from the header map")

    q = sp.add_parser("ports"); q.add_argument("file"); q.set_defaults(fn=cmd_ports)
    q = sp.add_parser("mm"); q.add_argument("file"); pair_opts(q)
    q.add_argument("--at", default="1,5,10", help="GHz list for point values")
    q.add_argument("--fmax", type=float, help="GHz limit for worst-case values (default: last f)")
    q.add_argument("--write", help="write the mixed-mode Touchstone here")
    q.set_defaults(fn=cmd_mm)
    q = sp.add_parser("tdr"); q.add_argument("file"); pair_opts(q)
    q.add_argument("--port", type=int, default=1, help="port (or pair side 1/2 with --diff)")
    q.add_argument("--diff", action="store_true", help="use Sdd11 of a 4-port pair file")
    q.add_argument("--tr", type=float, default=25.0, help="10-90 rise time in ps [ASSUMED] (25)")
    q.add_argument("--t0", type=float, default=0.0, help="window start, round-trip ps")
    q.add_argument("--t1", type=float, help="window end, round-trip ps")
    q.add_argument("--csv", help="write t,Z here")
    q.set_defaults(fn=cmd_tdr)
    q = sp.add_parser("line"); q.add_argument("file"); pair_opts(q)
    q.add_argument("--length", type=float, required=True, help="line length between the ports, mm")
    q.add_argument("--at", default="1,5,10", help="GHz list")
    q.set_defaults(fn=cmd_line)
    q = sp.add_parser("eye"); q.add_argument("file"); pair_opts(q)
    q.add_argument("--rate", type=float, required=True, help="Gb/s")
    q.add_argument("--tr2080", type=float, required=True,
                   help="TX 20-80 edge in ps, from the transmitter's datasheet class [ASSUMED]")
    q.add_argument("--ffe", help="FFE taps as --ffe=-0.1,0.8,-0.1 (the = is needed when the first tap is negative; normalised to sum|taps| = 1)")
    q.set_defaults(fn=cmd_eye)
    q = sp.add_parser("portz"); q.add_argument("file", help="CST Result/Model.log")
    q.set_defaults(fn=cmd_portz)
    a = p.parse_args(argv)
    a.fn(a)
    return 0


if __name__ == "__main__":
    sys.exit(main())
