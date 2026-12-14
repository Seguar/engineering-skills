#!/usr/bin/env python3
"""Write or check a sha256 freeze file for a simulation plan and its code.

The freeze file is a flat JSON map {file name: sha256 hex}. Write it before the first
run of a frozen plan; check it against a result folder during the audit.

Usage:
  python3 freeze_hashes.py write <freeze.json> <file> [<file> ...]
  python3 freeze_hashes.py check <freeze.json> <result_dir> [--code-subdir source]

check looks for each frozen name first in <result_dir>/<code-subdir>/ (the copy of the
code the run saved) and then in <result_dir>/ (where the run copies the plan). Exit 0
when every file is found and matches, 1 otherwise. Standard library only.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def cmd_write(freeze: Path, files: list) -> int:
    table = {}
    for name in files:
        p = Path(name)
        if not p.is_file():
            print(f"missing: {p}", file=sys.stderr)
            return 1
        if p.name in table:
            print(f"duplicate file name: {p.name}", file=sys.stderr)
            return 1
        table[p.name] = sha256(p)
    if freeze.exists():
        print(f"refusing to overwrite existing freeze file: {freeze}", file=sys.stderr)
        return 1
    freeze.write_text(json.dumps(table, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {len(table)} hashes to {freeze}")
    return 0


def cmd_check(freeze: Path, out: Path, code_subdir: str) -> int:
    table = json.loads(freeze.read_text(encoding="utf-8"))
    report = {"freeze": str(freeze), "result_dir": str(out), "files": {}, "ok": True}
    for name, expected in sorted(table.items()):
        candidates = [out / code_subdir / name, out / name]
        found = next((c for c in candidates if c.is_file()), None)
        if found is None:
            status = "missing"
        else:
            status = "ok" if sha256(found) == expected else "changed"
        report["files"][name] = status
        if status != "ok":
            report["ok"] = False
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("write", help="hash files into a new freeze JSON")
    w.add_argument("freeze", type=Path)
    w.add_argument("files", nargs="+")
    c = sub.add_parser("check", help="verify a result folder against a freeze JSON")
    c.add_argument("freeze", type=Path)
    c.add_argument("result_dir", type=Path)
    c.add_argument("--code-subdir", default="source")
    a = ap.parse_args()
    if a.cmd == "write":
        return cmd_write(a.freeze, a.files)
    return cmd_check(a.freeze, a.result_dir, a.code_subdir)


if __name__ == "__main__":
    sys.exit(main())
