#!/usr/bin/env python3
"""mesh_bounds.py: bounding boxes of STL and GLB files, whole or per item, optionally in the CAD frame.

Standard-library Python only. Use it to prove that two models share a frame (the same body must
have the same bounds in both) and to check a kicad-cli GLB export against the board file.

Usage
  python3 mesh_bounds.py FILE [FILE ...]                 whole-file bounds (STL: mm as stored)
  python3 mesh_bounds.py board.glb --items                one line per item (KiCad: per reference,
                                                          board layers by mesh name)
  python3 mesh_bounds.py board.glb --items --match "U*" --cad --z0 0
  python3 mesh_bounds.py a.stl b.stl --compare --tol 0.01 exit 1 when b's bounds differ from a's
Options
  --cad        convert glTF (y up, metres) to the CAD frame (z up, mm):
               (gx, gy, gz) -> (1000 gx, -1000 gz, 1000 gy + z0). STL files are left as they are.
  --z0 MM      z offset added in --cad (default 0)
  --items      per item instead of per file (GLB only)
  --match GLOB keep items whose name matches (fnmatch, case-sensitive; repeatable)
  --compare    compare every file's whole bounds with the first file's
  --tol MM     tolerance for --compare (default 0.01, in output units)
  --json       JSON output
Limits: GLB with Draco or meshopt compression and sparse accessors are not read (an error says so).
"""
import argparse
import fnmatch
import json
import math
import struct
import sys

COMP = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


class Box:
    def __init__(self):
        self.lo = [math.inf] * 3
        self.hi = [-math.inf] * 3
        self.tris = 0

    def add(self, p):
        for k in range(3):
            if p[k] < self.lo[k]:
                self.lo[k] = p[k]
            if p[k] > self.hi[k]:
                self.hi[k] = p[k]

    def merge(self, o):
        for k in range(3):
            self.lo[k] = min(self.lo[k], o.lo[k])
            self.hi[k] = max(self.hi[k], o.hi[k])
        self.tris += o.tris

    def empty(self):
        return self.lo[0] > self.hi[0]

    def as_dict(self):
        r = lambda v: round(v, 6)
        return {"min": [r(v) for v in self.lo], "max": [r(v) for v in self.hi],
                "size": [r(self.hi[k] - self.lo[k]) for k in range(3)], "tris": self.tris}


# ------------------------------------------------------------------ STL
def stl_box(path):
    with open(path, "rb") as fh:
        data = fh.read()
    box = Box()
    if len(data) >= 84:
        n = struct.unpack_from("<I", data, 80)[0]
        if len(data) == 84 + 50 * n:
            for i in range(n):
                v = struct.unpack_from("<12f", data, 84 + 50 * i)
                box.add(v[3:6])
                box.add(v[6:9])
                box.add(v[9:12])
            box.tris = n
            return box
    for line in data.decode("ascii", "replace").splitlines():
        t = line.split()
        if len(t) == 4 and t[0] == "vertex":
            box.add([float(x) for x in t[1:]])
        elif t[:1] == ["endfacet"]:
            box.tris += 1
    return box


# ------------------------------------------------------------------ GLB
def mat_mul(a, b):
    """4x4 column-major (glTF) product a*b."""
    return [sum(a[k * 4 + r] * b[c * 4 + k] for k in range(4)) for c in range(4) for r in range(4)]


def node_matrix(nd):
    if "matrix" in nd:
        return list(nd["matrix"])
    t = nd.get("translation", [0, 0, 0])
    x, y, z, w = nd.get("rotation", [0, 0, 0, 1])
    s = nd.get("scale", [1, 1, 1])
    r = [1 - 2 * (y * y + z * z), 2 * (x * y + z * w), 2 * (x * z - y * w),
         2 * (x * y - z * w), 1 - 2 * (x * x + z * z), 2 * (y * z + x * w),
         2 * (x * z + y * w), 2 * (y * z - x * w), 1 - 2 * (x * x + y * y)]
    return [r[0] * s[0], r[1] * s[0], r[2] * s[0], 0,
            r[3] * s[1], r[4] * s[1], r[5] * s[1], 0,
            r[6] * s[2], r[7] * s[2], r[8] * s[2], 0,
            t[0], t[1], t[2], 1]


def apply(m, p):
    return [m[0] * p[0] + m[4] * p[1] + m[8] * p[2] + m[12],
            m[1] * p[0] + m[5] * p[1] + m[9] * p[2] + m[13],
            m[2] * p[0] + m[6] * p[1] + m[10] * p[2] + m[14]]


def read_glb(path):
    with open(path, "rb") as fh:
        data = fh.read()
    magic, version, _ = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF" or version != 2:
        raise ValueError("%s is not a binary glTF 2.0 file" % path)
    off, js, binc = 12, None, b""
    while off < len(data):
        n, kind = struct.unpack_from("<I4s", data, off)
        chunk = data[off + 8:off + 8 + n]
        if kind == b"JSON":
            js = json.loads(chunk.decode("utf-8"))
        elif kind == b"BIN\x00":
            binc = chunk
        off += 8 + n
    for ext in js.get("extensionsRequired", []):
        raise ValueError("%s needs extension %s, which this script does not read" % (path, ext))
    return js, binc


def accessor_points(js, binc, idx):
    acc = js["accessors"][idx]
    if "sparse" in acc or "bufferView" not in acc:
        raise ValueError("sparse or bufferView-less accessors are not supported")
    bv = js["bufferViews"][acc["bufferView"]]
    if bv.get("buffer", 0) != 0:
        raise ValueError("only the GLB's own binary buffer is supported")
    fmt, size = COMP[acc["componentType"]]
    nc = NCOMP[acc["type"]]
    stride = bv.get("byteStride") or size * nc
    base = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    f = "<%d%s" % (nc, fmt)
    return [struct.unpack_from(f, binc, base + i * stride) for i in range(acc["count"])]


def glb_items(path, cad, z0):
    js, binc = read_glb(path)
    items = {}
    cache = {}
    scene = js.get("scenes", [{}])[js.get("scene", 0)] if js.get("scenes") else {"nodes": list(range(len(js["nodes"])))}

    def key_for(chain, mesh_name):
        for name in chain:
            if name and not name.startswith("=>"):
                return name
        return mesh_name or "(unnamed)"

    def walk(i, parent_m, chain):
        nd = js["nodes"][i]
        m = mat_mul(parent_m, node_matrix(nd))
        wrapper = parent_m is ident and "mesh" not in nd and nd.get("children")
        chain = chain if wrapper else chain + [nd.get("name")]   # a scene-root wrapper names nothing
        if "mesh" in nd:
            mesh = js["meshes"][nd["mesh"]]
            box = items.setdefault(key_for(chain, mesh.get("name")), Box())
            for prim in mesh["primitives"]:
                pi = prim["attributes"]["POSITION"]
                if pi not in cache:
                    cache[pi] = accessor_points(js, binc, pi)
                for p in cache[pi]:
                    g = apply(m, p)
                    box.add([1000 * g[0], -1000 * g[2], 1000 * g[1] + z0] if cad else g)
                if prim.get("mode", 4) == 4:
                    n = js["accessors"][prim["indices"]]["count"] if "indices" in prim else len(cache[pi])
                    box.tris += n // 3
        for c in nd.get("children", []):
            walk(c, m, chain)
    ident = [1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0]
    for root in scene["nodes"]:
        walk(root, ident, [])
    return items


# ------------------------------------------------------------------ CLI
def fmt_line(name, b):
    return "%-28s x %10.4f .. %10.4f  y %10.4f .. %10.4f  z %10.4f .. %10.4f  size %9.4f x %9.4f x %9.4f  tris %d" % (
        name, b.lo[0], b.hi[0], b.lo[1], b.hi[1], b.lo[2], b.hi[2],
        b.hi[0] - b.lo[0], b.hi[1] - b.lo[1], b.hi[2] - b.lo[2], b.tris)


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--cad", action="store_true")
    ap.add_argument("--z0", type=float, default=0.0)
    ap.add_argument("--items", action="store_true")
    ap.add_argument("--match", action="append", default=[])
    ap.add_argument("--compare", action="store_true")
    ap.add_argument("--tol", type=float, default=0.01)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    out = {}
    for f in a.files:
        if f.lower().endswith((".glb", ".gltf")):
            if f.lower().endswith(".gltf"):
                ap.error("only binary .glb is read; export GLB")
            items = glb_items(f, a.cad, a.z0)
        else:
            items = {"(file)": stl_box(f)}
        if a.match:
            items = {k: v for k, v in items.items() if any(fnmatch.fnmatchcase(k, m) for m in a.match)}
        whole = Box()
        for b in items.values():
            if not b.empty():
                whole.merge(b)
        out[f] = (whole, items)
    code = 0
    if a.json:
        print(json.dumps({f: {"whole": w.as_dict(), "items": {k: b.as_dict() for k, b in it.items()} if a.items else None}
                          for f, (w, it) in out.items()}, indent=1))
    else:
        for f, (w, it) in out.items():
            print("== %s%s" % (f, " (CAD frame, z0 %.4f)" % a.z0 if a.cad else ""))
            if a.items:
                for k in sorted(it):
                    print("  " + fmt_line(k, it[k]))
            print("  " + fmt_line("WHOLE", w))
    if a.compare and len(out) > 1:
        ref_name = a.files[0]
        ref = out[ref_name][0]
        for f in a.files[1:]:
            w = out[f][0]
            d = max(max(abs(w.lo[k] - ref.lo[k]), abs(w.hi[k] - ref.hi[k])) for k in range(3))
            ok = d <= a.tol
            code = code or (0 if ok else 1)
            print("%s %s vs %s: largest bound difference %.4f (tol %.4f)" % ("SAME" if ok else "DIFF", f, ref_name, d, a.tol))
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
