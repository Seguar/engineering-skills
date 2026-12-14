#!/usr/bin/env python3
"""Resolve OrcaSlicer vendor presets into full JSON files the Orca CLI accepts.

The OrcaSlicer 2.5 CLI cannot follow `inherits` inside the packed .opc bundles, so a
preset passed by name fails with "can not resolve preset" or "Preset was not found in
the loaded bundle". This script resolves the chain from the plain-JSON profiles of the
same Orca release: parents first, then each `include` template, then the preset itself.

Usage:
  orca_presets.py [--root DIR] list <machine|process|filament> [REGEX]
  orca_presets.py [--root DIR] flatten <type> "<preset name>" OUT.json
  orca_presets.py [--root DIR] match "<tray name>" "<machine preset>" [--type PLA]

--root   the vendor folder of the plain profiles, e.g.
         <orca-src>/resources/profiles/BBL (default: $ORCA_PROFILES)
list     names of instantiable presets whose name matches REGEX (case-insensitive)
flatten  write one resolved preset (name, from=system, type set; inherits dropped)
match    the filament preset for a tray name on a machine: "<name> @..." compatible
         with the machine, else "Generic <type> @..."; shortest name wins
"""
import argparse
import json
import os
import re
import sys
from functools import lru_cache
from pathlib import Path

DROP = {"inherits", "include", "instantiation"}
ROOT = Path(".")


@lru_cache(None)
def index(kind):
    out = {}
    for f in (ROOT / kind).glob("*.json"):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if isinstance(d, dict) and "name" in d:
            out[d["name"]] = d
    return out


@lru_cache(None)
def resolve(kind, name):
    idx = index(kind)
    if name not in idx:
        raise KeyError(f"{kind} preset not found: {name!r}")
    d = idx[name]
    merged = {}
    if d.get("inherits"):
        merged.update(resolve(kind, d["inherits"]))
    for inc in d.get("include", []) or []:
        merged.update({k: v for k, v in resolve(kind, inc).items() if k not in ("name", "type")})
    merged.update({k: v for k, v in d.items() if k not in DROP})
    return merged


def flatten(kind, name):
    d = json.loads(json.dumps(resolve(kind, name)))
    d.update(name=name, type=kind)
    d["from"] = "system"
    return d


def listing(kind, pattern=""):
    rx = re.compile(pattern, re.I)
    return sorted(n for n, d in index(kind).items()
                  if str(d.get("instantiation", "true")).lower() == "true" and rx.search(n))


def compatible(kind, name, machine):
    return machine in (resolve(kind, name).get("compatible_printers") or [])


def match(tray_name, machine, ftype=None):
    def by_base(base):
        return [n for n in listing("filament", "^" + re.escape(base + " @"))
                if compatible("filament", n, machine)]
    cands = by_base(tray_name) or (by_base(f"Generic {ftype}") if ftype else [])
    return sorted(cands, key=len)[0] if cands else None


def main(argv):
    global ROOT
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=os.environ.get("ORCA_PROFILES"))
    ap.add_argument("cmd", choices=["list", "flatten", "match"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--type", dest="ftype")
    a = ap.parse_args(argv)
    if not a.root:
        sys.exit("give --root or set ORCA_PROFILES to <orca-src>/resources/profiles/<vendor>")
    ROOT = Path(a.root).expanduser()
    if a.cmd == "list" and a.args:
        print("\n".join(listing(a.args[0], a.args[1] if len(a.args) > 1 else "")))
    elif a.cmd == "flatten" and len(a.args) == 3:
        Path(a.args[2]).write_text(json.dumps(flatten(a.args[0], a.args[1]), indent=1),
                                   encoding="utf-8")
    elif a.cmd == "match" and len(a.args) == 2:
        hit = match(a.args[0], a.args[1], a.ftype)
        if not hit:
            sys.exit(f"no filament preset for {a.args[0]!r} on {a.args[1]!r}")
        print(hit)
    else:
        ap.error("wrong arguments; see --help")


if __name__ == "__main__":
    main(sys.argv[1:])
