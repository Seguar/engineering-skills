#!/usr/bin/env python3
"""Read MATLAB jsonencode output in Python without shape surprises.

MATLAB writes a 1-element array as a bare scalar or object, a matrix as a list of rows
(or a flat list after some round trips), NaN / Inf as null, and uint64 values that a
double-based JSON reader may round above 2^53. These helpers undo that.

Import:   from matjson import arr, matrix, load_json, decimal_int
Command:  python3 matjson.py <file.json>   -> prints the top-level shape summary
Standard library only.
"""
import json
import math
import sys
from pathlib import Path


def load_json(path):
    """Load a JSON file; integers stay Python ints (exact), floats stay floats."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def arr(x):
    """Always return a list: None -> [], scalar or dict -> [x], list -> list."""
    if x is None:
        return []
    if isinstance(x, list):
        return x
    return [x]


def matrix(x, cols):
    """Return a list of rows with `cols` columns from a list of rows or a flat list."""
    x = arr(x)
    if not x:
        return []
    if isinstance(x[0], list):
        rows = x
    else:
        if len(x) % cols:
            raise ValueError(f"flat list of {len(x)} values is not a multiple of {cols} columns")
        rows = [x[i:i + cols] for i in range(0, len(x), cols)]
    for r in rows:
        if len(r) != cols:
            raise ValueError(f"row with {len(r)} values, expected {cols}")
    return rows


def num(x):
    """MATLAB NaN / Inf arrive as null; map None to NaN explicitly."""
    return math.nan if x is None else float(x)


def decimal_int(obj, key):
    """Prefer the exact decimal-string twin `<key>Decimal` written next to a uint64 field."""
    twin = obj.get(key + "Decimal")
    if twin is not None:
        return int(twin)
    return int(obj[key])


def describe(x, depth=0, max_depth=2):
    pad = "  " * depth
    if isinstance(x, dict):
        lines = [f"{pad}object with {len(x)} keys"]
        if depth < max_depth:
            for k, v in x.items():
                lines.append(f"{pad}  {k}:")
                lines.extend(describe(v, depth + 2, max_depth))
        return lines
    if isinstance(x, list):
        inner = type(x[0]).__name__ if x else "empty"
        return [f"{pad}list[{len(x)}] of {inner}"]
    return [f"{pad}{type(x).__name__}: {x!r}"[:120]]


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    print("\n".join(describe(load_json(sys.argv[1]))))
