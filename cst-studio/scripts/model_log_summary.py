#!/usr/bin/env python3
"""model_log_summary.py - summarise the LAST solver run in a CST Model.log (read-only, stdlib only).

CST appends to Model.log after a killed or repeated solve, so only the part after the last
"According to the selected features the <" banner counts.

usage:  python3 model_log_summary.py <project>/Result/Model.log [--json]      (Windows: py -3 ...)
exit:   0 = last run finished ("Solver finished at:" seen and no fail word)
        2 = not finished, aborted, or a fail word found
        1 = file missing / unreadable

Reported keys (each only if present): finished, hardware type, Number of mesh cells,
Simulated number of time steps, Steady state accuracy limit, Matrix calculation time,
Solver loop time, Total solver time, Total solver time (all cycles), Pause time,
peak memory per phase (GB), solver cycles, fail lines.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

BANNER = "According to the selected features the <"
KEYS = [
    "hardware type",
    "Number of mesh cells",
    "Simulated number of time steps",
    "Steady state accuracy limit",
    "Matrix calculation time",
    "Solver loop time",
    "Total solver time",
    "Total solver time (all cycles)",
    "Pause time",
]
FAIL_RE = re.compile(r"\b(error|aborted|not supported|out of memory)\b", re.I)
TEMPLATE_RE = re.compile(r"Template based post-processing", re.I)
PEAK_ROWS = ("CAD preparation", "Matrices calc.", "Solver run total")


def summarise(text: str) -> dict:
    lines = text.splitlines()
    start = 0
    for i, ln in enumerate(lines):
        if BANNER in ln:
            start = i
    run = lines[start:]
    out: dict = {"banner_line": start + 1 if start else None, "finished": False}
    cycles = 0
    fails: list[str] = []
    template_errors = 0
    for ln in run:
        s = ln.strip()
        if "Solver finished at:" in s:
            out["finished"] = True
            out["finished_line"] = s
        if s.startswith("Solver cycle:"):
            cycles += 1
        for k in KEYS:
            # lines look like "Total solver time:<tab>162 <tab>s  ( = 0 h, 2 m, 42 s )"
            if s.startswith(k + ":") and k not in out:
                out[k] = re.sub(r"\s+", " ", s[len(k) + 1:]).strip()
        for row in PEAK_ROWS:
            if s.startswith(row):
                nums = s[len(row):].split()
                # the peak-memory table row starts with a number; "CAD preparation time:" lines do not
                if nums and re.fullmatch(r"\d+(\.\d+)?", nums[0]):
                    out.setdefault("peak_memory_GB", {})[row] = nums[0]
        if FAIL_RE.search(s) and "energy balance" not in s.lower():
            if TEMPLATE_RE.search(s):
                template_errors += 1
            else:
                fails.append(s[:200])
    out["solver_cycles"] = cycles
    out["fail_lines"] = fails[:20]
    out["template_postproc_errors"] = template_errors
    steps = out.get("Simulated number of time steps", "")
    m = re.match(r"(\d+)", steps)
    out["ok"] = bool(out["finished"] and not fails and (m is None or int(m.group(1)) > 2))
    return out


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 1 if not argv else 0
    p = Path(argv[0])
    try:
        text = p.read_text(encoding="latin-1")
    except OSError as e:
        print(f"cannot read {p}: {e}", file=sys.stderr)
        return 1
    res = summarise(text)
    if "--json" in argv[1:]:
        print(json.dumps(res, indent=1))
    else:
        for k, v in res.items():
            print(f"{k}: {v}")
    return 0 if res["ok"] else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
