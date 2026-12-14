"""kicad_scratch_drc.py - copy a KiCad project to a scratch folder and run DRC + ERC there.

    python3 kicad_scratch_drc.py <project dir> <scratch dir> [--board NAME.kicad_pcb]
                                 [--root NAME.kicad_sch] [--copy-only] [--no-erc] [--no-parity]

Copies the board, .kicad_pro, .kicad_dru, every .kicad_sch (keeping sub-folders), fp-lib-table,
sym-lib-table and every library the tables reach through ${KIPRJMOD}, then runs
    kicad-cli pcb drc --refill-zones --schematic-parity --severity-all --format json -o drc.json
    kicad-cli sch erc --severity-all --format json -o erc.json
inside the scratch folder and prints a short summary. Why a copy: kicad-cli writes a .kicad_prl
next to the board it checks, and a refill changes the stored fills.

kicad-cli: env KICAD_CLI, else the default Windows install C:\\Program Files\\KiCad\\10.0\\bin\\kicad-cli.exe,
else on PATH. Any Python 3.9+ (`py -3` on Windows); it does not import pcbnew.
Refuses a scratch folder inside the project folder or containing it; never writes outside the scratch folder
(a library reached through ${KIPRJMOD}/../ is reported, not copied). Exit 0 when the commands ran (findings are
data, compare them with drc_compare.py), 2 on a usage or tool error.
Status: run end to end on a copy of a KiCad demo project (KiCad 10.0.6, Windows).
"""
import argparse
import collections
import json
import os
import re
import shutil
import subprocess
import sys

DEFAULT_CLI = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"


def find_cli():
    for c in (os.environ.get("KICAD_CLI"), DEFAULT_CLI, shutil.which("kicad-cli")):
        if c and os.path.isfile(c):
            return c
    sys.exit("kicad-cli not found (set KICAD_CLI)")


def lib_paths(table):
    """Project-relative library paths a lib table reaches through ${KIPRJMOD}."""
    if not os.path.isfile(table):
        return []
    text = open(table, encoding="utf-8", errors="replace").read()
    return [m.group(1).lstrip("/\\") for m in re.finditer(r'\(uri\s+"\$\{KIPRJMOD\}([^"]*)"', text)]


def copy_item(src_root, rel, dst_root):
    src = os.path.join(src_root, rel)
    dst = os.path.normpath(os.path.join(dst_root, rel))
    if not os.path.normcase(dst).startswith(os.path.normcase(os.path.normpath(dst_root) + os.sep)):
        return False  # a ${KIPRJMOD}/../ library: never write outside the scratch folder
    if os.path.isdir(src):
        shutil.copytree(src, dst, dirs_exist_ok=True)
    elif os.path.isfile(src):
        os.makedirs(os.path.dirname(dst) or dst_root, exist_ok=True)
        shutil.copy2(src, dst)
    else:
        return False
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("scratch")
    ap.add_argument("--board")
    ap.add_argument("--root", help="root schematic (default: <board stem>.kicad_sch)")
    ap.add_argument("--copy-only", action="store_true")
    ap.add_argument("--no-erc", action="store_true")
    ap.add_argument("--no-parity", action="store_true")
    a = ap.parse_args()

    proj = os.path.abspath(a.project)
    scratch = os.path.abspath(a.scratch)
    if os.path.normcase(scratch + os.sep).startswith(os.path.normcase(proj + os.sep)) or \
            os.path.normcase(scratch) == os.path.normcase(proj):
        sys.exit("scratch folder must be outside the project folder")
    if os.path.normcase(proj + os.sep).startswith(os.path.normcase(scratch + os.sep)):
        sys.exit("scratch folder must not contain the project folder (files would land next to it)")
    boards = [f for f in os.listdir(proj) if f.endswith(".kicad_pcb")]
    board = a.board or (boards[0] if len(boards) == 1 else None)
    if not board or not os.path.isfile(os.path.join(proj, board)):
        sys.exit("give --board (found: %s)" % (", ".join(boards) or "none"))
    stem = os.path.splitext(board)[0]
    os.makedirs(scratch, exist_ok=True)

    copied, missing = [], []
    wanted = [board, stem + ".kicad_pro", stem + ".kicad_dru", "fp-lib-table", "sym-lib-table"]
    for dirpath, dirnames, filenames in os.walk(proj):
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and "backup" not in d.lower()]
        for f in filenames:
            if f.endswith(".kicad_sch"):
                wanted.append(os.path.relpath(os.path.join(dirpath, f), proj))
    for t in ("fp-lib-table", "sym-lib-table"):
        wanted += lib_paths(os.path.join(proj, t))
    for rel in dict.fromkeys(wanted):
        (copied if copy_item(proj, rel, scratch) else missing).append(rel)
    print("copied %d item(s) to %s" % (len(copied), scratch))
    for m in missing:
        if not m.endswith(".kicad_dru"):
            print("  not copied (missing, or outside the project folder): %s" % m)
    if a.copy_only:
        return 0

    cli = find_cli()
    sb = os.path.join(scratch, board)
    drc_json = os.path.join(scratch, "drc.json")
    cmd = [cli, "pcb", "drc", "--refill-zones", "--severity-all", "--format", "json", "-o", drc_json]
    if not a.no_parity:
        cmd.insert(4, "--schematic-parity")
    cmd.append(sb)
    print("> " + " ".join('"%s"' % c if " " in c else c for c in cmd))
    r = subprocess.run(cmd, cwd=scratch, capture_output=True, text=True)
    sys.stdout.write(r.stdout[-2000:])
    if r.returncode != 0 or not os.path.isfile(drc_json):
        sys.stderr.write(r.stderr[-2000:])
        print("DRC failed (exit %d)" % r.returncode)
        return 2
    d = json.load(open(drc_json, encoding="utf-8"))
    types = collections.Counter((v.get("type"), v.get("severity")) for v in d.get("violations", []))
    print("DRC: %d violation(s), %d unconnected, %d parity issue(s)" % (
        len(d.get("violations", [])), len(d.get("unconnected_items", [])), len(d.get("schematic_parity", []))))
    for (t, sev), n in sorted(types.items(), key=lambda x: (-x[1], str(x[0]))):
        print("  %-32s %-8s %5d%s" % (t, sev, n, "  (report cap?)" if n in (199, 499) else ""))

    if not a.no_erc:
        root = a.root or stem + ".kicad_sch"
        sroot = os.path.join(scratch, root)
        if not os.path.isfile(sroot):
            print("ERC skipped: no root schematic %s (give --root)" % root)
        else:
            erc_json = os.path.join(scratch, "erc.json")
            cmd = [cli, "sch", "erc", "--severity-all", "--format", "json", "-o", erc_json, sroot]
            r = subprocess.run(cmd, cwd=scratch, capture_output=True, text=True)
            if r.returncode != 0 or not os.path.isfile(erc_json):
                sys.stderr.write(r.stderr[-2000:])
                print("ERC failed (exit %d)" % r.returncode)
                return 2
            e = json.load(open(erc_json, encoding="utf-8"))
            ev = [v for s in e.get("sheets", []) for v in s.get("violations", [])]
            sev = collections.Counter(v.get("severity") for v in ev)
            print("ERC: %d item(s) %s" % (len(ev), dict(sev)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
