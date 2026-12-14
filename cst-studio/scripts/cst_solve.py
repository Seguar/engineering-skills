"""cst_solve.py - solve ONE CST project in its own quiet CST process and write a report whose last line is the verdict.

Run with CST's own Python (it has cst.interface):
    "C:\\Program Files\\CST Studio Suite 2026\\Python\\python.exe" -I cst_solve.py <project.cst> [--force] [--dry-run]

What it does, in order (pattern of a stage tool that ran for weeks; this generic version was only syntax-checked):
  1. refuses (exit 1) if a time-domain solver process already runs on this machine, or if the query fails;
  2. refuses (exit 1) if <stem>_solve_report.txt already says RESULT: SOLVE OK, unless --force
     (the old report is kept as <stem>_solve_report_prev.txt);
  3. sets CST_HWACC_ALLOW_UNVERIFIED_HARDWARE=1 for the CST process it starts (lets CST use a GPU not on its verified list);
  4. DesignEnvironment.new() + quiet mode, writes the CST pid to <stem>_cst_pid_solve.txt (the only pid you may kill);
  5. opens the project, asserts the filename, run_solver(), get_solver_run_info(), save, close;
  6. writes <stem>_solve_report.txt; the LAST line is "RESULT: SOLVE OK", "RESULT: SOLVE WARN POSTPROC" or
     "RESULT: SOLVE FAILED <reason>". A queue must trust only that line.
Exit codes: 0 OK (or WARN POSTPROC), 1 refused, 2 incomplete, 3 CST error, 4 licence.
It never deletes or kills anything. It does NOT copy the project: pass a copy you own (rule: work on copies).
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import time
from pathlib import Path

CREATE_NO_WINDOW = 0x08000000
SOLVER_IMAGE = "Solver_HF_TD_AMD64.exe"
BANNER = "According to the selected features the <"


def say(fh, msg: str) -> None:
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(line, flush=True)
    fh.write(line + "\n")
    fh.flush()


def foreign_solver_running() -> bool:
    """True if a TD solver runs, or if the query fails (treat as busy)."""
    try:
        out = subprocess.run(
            ["tasklist", "/FI", f"IMAGENAME eq {SOLVER_IMAGE}", "/NH", "/FO", "CSV"],
            capture_output=True, text=True, timeout=60, creationflags=CREATE_NO_WINDOW,
        ).stdout
    except Exception:
        return True
    return SOLVER_IMAGE.lower() in out.lower()


def last_run(model_log: Path) -> str:
    try:
        text = model_log.read_text(encoding="latin-1")
    except OSError:
        return ""
    i = text.rfind(BANNER)
    return text[i:] if i >= 0 else text


def main(argv: list[str]) -> int:
    args = [a for a in argv if not a.startswith("--")]
    unknown = [a for a in argv if a.startswith("--") and a not in ("--force", "--dry-run")]
    force = "--force" in argv
    dry = "--dry-run" in argv
    if unknown or len(args) != 1:
        if unknown:
            print(f"unknown option(s): {' '.join(unknown)}")
        print(__doc__)
        return 1
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # -I ignores PYTHONIOENCODING
    except Exception:
        pass
    prj_path = Path(args[0]).resolve()
    stem = prj_path.with_suffix("")
    report = Path(f"{stem}_solve_report.txt")
    if not prj_path.is_file():
        print(f"RESULT: SOLVE FAILED no such project {prj_path}")
        return 1
    if report.is_file():
        lines = report.read_text(encoding="utf-8", errors="replace").strip().splitlines()
        if lines and lines[-1].startswith("RESULT: SOLVE OK") and not force:
            print(f"refused: {report.name} already says SOLVE OK (use --force to re-solve)")
            return 1
    if foreign_solver_running():
        print("refused: a time-domain solver already runs here (or the process query failed); nothing was killed")
        return 1
    if dry:
        print(f"dry run: would solve {prj_path} and write {report.name}; no CST started")
        return 0
    if report.is_file() and force:
        os.replace(report, f"{stem}_solve_report_prev.txt")

    with open(report, "w", encoding="utf-8", newline="\n") as fh:
        verdict, code = "RESULT: SOLVE FAILED unknown", 3
        de = prj = None
        try:
            os.environ["CST_HWACC_ALLOW_UNVERIFIED_HARDWARE"] = "1"  # must be set before CST starts
            import cst.interface as ci

            say(fh, f"project {prj_path}")
            de = ci.DesignEnvironment.new()
            de.set_quiet_mode(True)
            Path(f"{stem}_cst_pid_solve.txt").write_text(str(de.pid()), encoding="utf-8")
            say(fh, f"own CST pid {de.pid()}")
            prj = de.open_project(str(prj_path))
            if os.path.normcase(os.path.abspath(prj.filename())) != os.path.normcase(str(prj_path)):
                raise RuntimeError(f"opened {prj.filename()} instead of {prj_path}")
            m = prj.model3d
            say(fh, "solve start")
            try:
                m.run_solver()
            except Exception as e:  # template post-processing errors after a finished solve are tolerated
                msg = str(e)
                errs = [ln for ln in msg.splitlines() if "ERROR" in ln.upper()]
                finished = "Solver finished at:" in last_run(prj_path.parent / prj_path.stem / "Result" / "Model.log")
                if finished and errs and all("Template based post-processing" in ln for ln in errs):
                    say(fh, "WARN post-processing error after a finished solve: " + " | ".join(errs)[:500])
                    verdict, code = "RESULT: SOLVE WARN POSTPROC", 0
                else:
                    raise
            try:
                say(fh, f"run info {m.get_solver_run_info(timeout=60)}")
            except Exception as e:
                say(fh, f"run info unavailable: {e}")
            prj.save()
            log = last_run(prj_path.parent / prj_path.stem / "Result" / "Model.log")
            if "Solver finished at:" not in log:
                verdict, code = "RESULT: SOLVE FAILED incomplete (no 'Solver finished at:' in Model.log)", 2
            elif not verdict.startswith("RESULT: SOLVE WARN"):
                verdict, code = "RESULT: SOLVE OK", 0
            for key in ("hardware type", "Number of mesh cells", "Simulated number of time steps", "Total solver time"):
                mm = re.search(re.escape(key) + r":\s*(.+)", log)
                if mm:
                    say(fh, f"{key}: {mm.group(1).strip()}")
        except Exception as e:
            msg = str(e)
            if re.search(r"licen[cs]e|Could not connect to a DE", msg, re.I):
                verdict, code = f"RESULT: SOLVE FAILED licence ({msg[:200]})", 4
            else:
                verdict, code = f"RESULT: SOLVE FAILED CST error ({msg[:200]})", 3
            say(fh, f"exception: {msg[:1000]}")
        finally:
            try:
                if prj is not None:
                    prj.close()
            except Exception as e:
                say(fh, f"close project: {e}")
            try:
                if de is not None:
                    de.close()
            except Exception as e:
                say(fh, f"close CST: {e}")
            fh.write(verdict + "\n")  # always the last line
        print(verdict)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
