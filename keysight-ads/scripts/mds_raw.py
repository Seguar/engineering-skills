"""mds_raw.py - read the 'spectra.raw' file that Keysight ADS hpeesofsim writes into its run folder.

Format (seen with ADS 2027, transient runs; header says "File Format: MDS", "Revision: 2.01"):
  text header lines ("Plotname:", "No. Variables:", "Variables:" then tab-indented rows
  "index<TAB>name<TAB>type ..."), then "Binary:8:" + an 8-byte byte-order marker + newline,
  then one row per time point: nvar little-endian float64 values followed by ONE byte,
  0x0A after every row and 0x23 ('#') after the last row of the block. Several plots can
  follow each other (each starts with "File Format:"). A block that does not end in '#'
  means the simulator stopped while writing (short run).

Needs numpy only, so it runs with the ADS-bundled Python on the server (python.exe -I ...)
or with any local Python that has numpy.

Usage:
  mds_raw.py dump   RAW                                  # every plot: vectors, points, first/last value
  mds_raw.py reduce RAW NAME --tstop T [--dt 1e-12] [--plot -1] [--keep-tranorder]
        -> NAME.npz (uniform time grid + every vector) and NAME_check.txt; exit 1 if the run
           did not reach tstop. Run it on the server: the .npz is far smaller than the raw file.
Library:  import mds_raw; plots = mds_raw.read(path)  ->  [(plotname, {name: ndarray})]
"""
from __future__ import annotations

import argparse
import sys

import numpy as np

ROW_END, BLOCK_END = 0x0A, 0x23


def read(path: str):
    """Return [(plotname, {vector name: float64 array})] for every plot in the raw file."""
    d = open(path, "rb").read()
    pos, out = 0, []
    while pos < len(d):
        start = d.find(b"File Format:", pos)
        if start < 0:
            break                                   # trailing newlines after the last block
        pos = start
        hdr: dict[str, str] = {}
        names: list[str] = []
        while True:
            e = d.index(b"\n", pos)
            line = d[pos:e].decode(errors="replace")
            pos = e + 1
            if line.startswith("Binary:"):
                break
            if line.startswith("Variables:") or line.startswith("\t\t"):
                f = [x for x in line.split("\t")[1 if line.startswith("Variables:") else 0:] if x != ""]
                if len(f) >= 2:
                    names.append(f[1])
            elif ":" in line:
                k, v = line.split(":", 1)
                hdr[k.strip()] = v.strip()
        nv = len(names)
        if nv == 0:
            raise ValueError(f"{path}: plot without variables")
        rl = 8 * nv + 1
        nxt = d.find(b"File Format:", pos)
        end = len(d) if nxt < 0 else nxt
        n = (end - pos) // rl
        if n == 0:
            raise ValueError(f"{path}: plot '{hdr.get('Plotname', '')}' has no data rows (short run?)")
        raw = np.frombuffer(d[pos:pos + n * rl], dtype=np.uint8).reshape(n, rl)
        if not np.isin(raw[:, -1], (ROW_END, BLOCK_END)).all():
            raise ValueError(f"{path}: row terminator mismatch (not an MDS Binary:8 block?)")
        if raw[-1, -1] != BLOCK_END:
            raise ValueError(f"{path}: data block not closed with '#' (short run?)")
        a = raw[:, :-1].copy().view("<f8").reshape(n, nv)
        out.append((hdr.get("Plotname", ""), {nm: a[:, i].copy() for i, nm in enumerate(names)}))
        pos = end
    return out


def _dump(args) -> int:
    for i, (pn, v) in enumerate(read(args.raw)):
        print(f"[{i}] {pn}")
        for k, x in v.items():
            print(f"    {k:24s} n={len(x):7d}  first={x[0]: .6e}  last={x[-1]: .6e}  max|x|={np.abs(x).max():.6e}")
    return 0


def _reduce(args) -> int:
    plots = read(args.raw)
    pn, v = plots[args.plot]
    if "time" not in v:
        print(f"no 'time' vector in plot '{pn}' (not a transient?)", file=sys.stderr)
        return 2
    t = v.pop("time")
    if not args.keep_tranorder:
        v.pop("tranorder", None)                     # integration order per step, not a signal
    ok = bool(t[-1] >= 0.999 * args.tstop)          # guard against silent short runs
    tg = np.arange(0.0, args.tstop, args.dt)
    out = {k: np.interp(tg, t, x) for k, x in v.items()}
    out["time"] = tg
    np.savez_compressed(args.name + ".npz", **out)
    with open(args.name + "_check.txt", "w", newline="\n") as fh:
        fh.write(f"plot={pn}\nlast_time={t[-1]:.6e}\ntstop={args.tstop:.6e}\npoints={len(t)}\n"
                 f"vectors={','.join(sorted(v))}\nreached_end={ok}\n")
    print(f"{args.name}: last time {t[-1]:.4e} s of {args.tstop:.4e} s, {len(t)} points, "
          f"{len(v)} vectors, reached_end={ok}")
    return 0 if ok else 1


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("dump")
    d.add_argument("raw")
    r = sub.add_parser("reduce")
    r.add_argument("raw")
    r.add_argument("name")
    r.add_argument("--tstop", type=float, required=True, help="Tran StopTime in seconds")
    r.add_argument("--dt", type=float, default=1e-12, help="uniform output grid step in s (default 1 ps)")
    r.add_argument("--plot", type=int, default=-1, help="plot index (default: last)")
    r.add_argument("--keep-tranorder", action="store_true")
    a = p.parse_args(argv)
    return _dump(a) if a.cmd == "dump" else _reduce(a)


if __name__ == "__main__":
    sys.exit(main())
