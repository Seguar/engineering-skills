"""ads_log_check.py - verdict on an hpeesofsim log (the stdout captured as NAME.out).

hpeesofsim prints "***** Simulation finished at ..." even when the run failed during parsing
or flattening, and it only WARNS (then ignores) a parameter it does not know, such as a
misspelt source or analysis parameter. So "finished" is never a verdict. This script reads
the log and reports what matters. Standard library only.

Usage:   ads_log_check.py NAME.out [NAME2.out ...] [--strict]
Exit:    0 = no error, no ignored parameter, no missing output node, analysis reached 100 %
         1 = at least one of those failed (with --strict, any other warning also fails)
"""
from __future__ import annotations

import re
import sys

CHECKS = [
    # (label, regex, fatal)
    ("error", re.compile(r"^Error detected by hpeesofsim", re.M), True),
    ("ignored parameter", re.compile(r"is not a valid parameter for an instance of .*Ignoring it", re.M), True),
    ("missing output node", re.compile(r"could not be sent to output", re.M), True),
    ("step capped by short line", re.compile(r"Maximum timestep reduced", re.M), False),
    ("topology corrected (floating nodes)", re.compile(r"topology corrected", re.M), False),
    ("element value flagged unusual", re.compile(r"is unusually large", re.M), False),
    ("shorted resistor", re.compile(r"is shorted", re.M), False),
]
DETAIL = re.compile(r"^(Error|Warning) detected by hpeesofsim.*?(?=\n\s*\n)", re.M | re.S)


def check(path: str, strict: bool) -> bool:
    txt = open(path, encoding="utf-8", errors="replace").read().replace("\r", "")
    ok = True
    print(f"== {path}")
    finished = "Simulation finished" in txt
    reached = re.search(r"^t=\S+\s+100%", txt, re.M) is not None
    sw = re.search(r"Simulation stopwatch time\s*=\s*([\d.]+)", txt)
    print(f"   finished line: {finished}   analysis 100 %: {reached}   stopwatch: {sw.group(1) + ' s' if sw else '?'}")
    if not reached:
        ok = False
        print("   FAIL  no '100%' progress line: the analysis did not run to its stop time")
    for label, rx, fatal in CHECKS:
        n = len(rx.findall(txt))
        if n:
            bad = fatal or strict
            ok = ok and not bad
            print(f"   {'FAIL' if bad else 'note'}  {label}: {n}")
    for m in DETAIL.finditer(txt):
        block = m.group(0)
        if block.startswith("Error") or "not a valid parameter" in block or "could not be sent" in block:
            print("   | " + "\n   | ".join(block.splitlines()[:4]))
    print(f"   verdict: {'OK' if ok else 'NOT OK'}")
    return ok


def main(argv: list[str]) -> int:
    strict = "--strict" in argv
    files = [a for a in argv if a != "--strict"]
    if not files:
        print(__doc__)
        return 2
    results = [check(f, strict) for f in files]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
