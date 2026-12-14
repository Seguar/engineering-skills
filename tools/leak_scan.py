#!/usr/bin/env python3
"""leak_scan.py - find text that must not be in a skill (standard library only).

Usage:
    python3 tools/leak_scan.py [--profile generic|project] <skill_dir_or_file> [...]
    python3 tools/leak_scan.py --all [<repo_root>]

Options:
    --profile generic   strict: also flags machine addresses, user profile paths and the
                        project terms of the local deny-list. A project-independent
                        ("generic") skill has to pass this.
    --profile project   secrets, embargo and personal data only. For project skills, which
                        may name their project and its machines.
    --all               scan every skill in the repo (all generic: strict profile).
    --json              machine-readable output
    --show-allowed      also print hits that an allow entry accepts
    --no-local          accept a scan without the local deny-list (exit 0 instead of 3)

Two sets of rules:
    built in       secrets, credentials, e-mail addresses, IP addresses, host names,
                   user profile paths. Nothing in them names a person or a project.
    local          tools/denylist.local.json, which git ignores. Each contributor keeps
                   their own: the names of their projects, customers, boards, machines,
                   people and embargoed work. Those names must not reach the remote
                   themselves, so they never live in a committed file. Format:
                   tools/denylist.example.json. When the file is missing, the scan says so
                   loudly, because then only the built-in rules ran.

Severity:
    ERROR  never acceptable: secrets, embargoed work, personal data. Exit code 1.
    no local deny-list loaded (missing, unreadable, no valid rules): exit code 3, unless
           --no-local. Leak errors take precedence (exit 1); the status line then still
           says the deny-list did not load. In a git worktree the main checkout's file is read in place.
    WARN   needs a decision: reword it, or add an allow entry with a reason
           ("allow": [{"skill", "pattern", "reason"}] in tools/leak_config.json or in the
           local file).

The patterns are deliberately loose. A hit is a question, not a verdict: read the line.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

I = re.IGNORECASE
TEXT_SUFFIXES = {
    ".md", ".txt", ".py", ".sh", ".ps1", ".json", ".yaml", ".yml", ".js", ".mjs", ".csv",
    ".toml", ".cfg", ".ini", ".bas", ".m", ".ael", ".net", ".html", ".css", ".svg", ".tex",
    ".kicad_dru", ".tsv", ".xml",
}
SKIP_DIRS = {"__pycache__", "node_modules", ".git"}
LOCAL_FILE = "denylist.local.json"

# (category, severity in generic profile, severity in project profile, regex, what it means)
# severity: "error" | "warn" | None (not checked in that profile)
BUILTIN_RULES = [
    # --- secrets -----------------------------------------------------------------------
    ("SECRET", "error", "error", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "private key block"),
    ("SECRET", "error", "error", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b"), "GitHub token"),
    ("SECRET", "error", "error", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"), "GitHub fine-grained token"),
    ("SECRET", "error", "error", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"), "API key (sk-...)"),
    ("SECRET", "error", "error", re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "AWS access key id"),
    ("SECRET", "error", "error", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"), "Slack token"),
    ("SECRET", "error", "error", re.compile(r"\bBearer\s+[A-Za-z0-9._~+/-]{20,}", I), "bearer token"),
    ("SECRET", "warn", "warn",
     re.compile(r"\b(?:pass(?:word|wd)?|passphrase|secret|token|api[_-]?key|licen[cs]e[_ -]?key)\b\s*[:=]\s*[\"']?[A-Za-z0-9!@#%^&*_+./-]{6,}", I),
     "looks like a credential assignment - check it is not a real value"),
    # --- personal data -----------------------------------------------------------------
    ("PERSONAL", "warn", "warn",
     re.compile(r"\b[A-Za-z0-9._%+-]+@(?!anthropic\.com\b)(?!users\.noreply\.github\.com\b)"
                r"[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.(?!local\b|lan\b|internal\b)[A-Za-z]{2,}\b"),
     "e-mail address"),
    # --- machine addresses (generic skills name aliases, not addresses) -----------------
    ("INFRA", "warn", None,
     re.compile(r"(?<![\d.])(?!127\.0\.0\.1\b)(?!0\.0\.0\.0\b)(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?![\d.])"),
     "IP address - name the SSH alias or the config file instead"),
    ("INFRA", "warn", None, re.compile(r"\b[\w-]+\.ts\.net\b", I), "tailnet host name"),
    ("INFRA", "warn", None, re.compile(r"\b[a-z_][a-z0-9_-]*@[A-Za-z0-9-]+\.(?:local|lan|internal)\b"),
     "SSH login - name the alias from ~/.ssh/config instead"),
    ("INFRA", "warn", None, re.compile(r"\b(?=[0-9a-f]*[a-f])(?=[0-9a-f]*\d)[0-9a-f]{12}\b"), "12-hex id (hub project id?)"),
    ("USERPATH", "warn", None,
     re.compile(r"(?:[A-Za-z]:[\\/]+|/[a-z]/)Users[\\/]+(?!<)(?!%)[^\\/\s`'\"<>|]+|/home/(?!<)[^/\s`'\"<>|]+", I),
     "a user's profile path - write %USERPROFILE%, $HOME or ~"),
]


def _git(repo_root: Path, *args: str) -> str | None:
    """Run git in repo_root; stdout, or None when git is missing or fails."""
    env = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE")}
    try:
        out = subprocess.run(["git", "-C", str(repo_root), *args], capture_output=True,
                             text=True, encoding="utf-8", errors="replace", timeout=10, env=env)
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout if out.returncode == 0 else None


def main_checkout(repo_root: Path) -> tuple[Path | None, str]:
    """(main checkout, reason) when repo_root is a linked git worktree, else (None, reason).

    The deny-list is git-ignored, so a worktree never has its own copy; it reads the
    main checkout's file in place (never copies it)."""
    top = _git(repo_root, "rev-parse", "--show-toplevel")
    if top is None:
        return None, "git unavailable or not a git repo"
    if Path(top.strip()).resolve() != repo_root.resolve():
        return None, "repo root is not the top of its git checkout"
    listing = _git(repo_root, "worktree", "list", "--porcelain")
    if not listing:
        return None, "git worktree list failed"
    first = listing.split("\n\n", 1)[0].splitlines()
    if not first or not first[0].startswith("worktree ") or "bare" in first[1:]:
        return None, "main repository is bare"
    main = Path(first[0][len("worktree "):]).resolve()
    if main == repo_root.resolve():
        return None, "this is the main checkout"
    return main, f"main checkout {main}"


def compile_local(repo_root: Path) -> tuple[list[tuple], list[dict], str]:
    """Load the git-ignored deny-list. Returns (rules, allow entries, status line).

    Empty rules mean the local deny-list did not load; main() then fails the scan."""
    path = repo_root / "tools" / LOCAL_FILE
    tried = ""
    if not path.is_file():
        mc, why = main_checkout(repo_root)
        if mc is not None and (mc / "tools" / LOCAL_FILE).is_file():
            path = mc / "tools" / LOCAL_FILE
        else:
            tried = f" (fallback: {why}" + (", no deny-list there)" if mc is not None else ")")
    if not path.is_file():
        return [], [], (f"WARNING: {path} not found{tried} - project, person and embargo terms "
                        "were NOT checked. Only the built-in rules ran.")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [], [], f"WARNING: cannot read {path}: {exc} - only the built-in rules ran."
    if not isinstance(data, dict):
        return [], [], f"WARNING: cannot read {path}: not a JSON object - only the built-in rules ran."
    raw_rules, local_allow = data.get("rules"), data.get("allow", [])
    if not isinstance(raw_rules, list) or not isinstance(local_allow, list):
        return [], [], (f"WARNING: cannot read {path}: \"rules\" and \"allow\" must be lists - "
                        "only the built-in rules ran.")
    rules = []
    bad = 0
    for r in raw_rules:
        try:
            flags = I if "i" in r.get("flags", "i") else 0
            rx = re.compile(r["pattern"], flags)
        except (KeyError, TypeError, AttributeError, re.error):
            bad += 1
            continue
        rules.append((r.get("category", "LOCAL"), r.get("generic"), r.get("project"), rx,
                      r.get("note", "local deny-list term")))
    if not rules:
        return [], [], f"WARNING: {path} holds no valid rules - only the built-in rules ran."
    status = f"local deny-list: {len(rules)} rules loaded" + (f", {bad} invalid and skipped" if bad else "")
    return rules, [a for a in local_allow if isinstance(a, dict)], status


def load_config(repo_root: Path) -> dict:
    cfg = repo_root / "tools" / "leak_config.json"
    if cfg.is_file():
        try:
            return json.loads(cfg.read_text(encoding="utf-8"))
        except ValueError as exc:
            print(f"warning: cannot read {cfg}: {exc}", file=sys.stderr)
    return {}


def allowed(entries: list[dict], skill: str, line: str, start: int, end: int) -> str | None:
    """Return the reason when an allow entry covers the hit at line[start:end].

    An entry covers a hit when its pattern (a regex, case-insensitive) matches a stretch
    of the line that overlaps the hit, so the pattern can be wider than the hit.
    """
    for entry in entries:
        if entry.get("skill") not in (skill, "*"):
            continue
        pattern = entry.get("pattern", "")
        if not pattern:
            continue
        try:
            spans = [m.span() for m in re.finditer(pattern, line, I)]
        except re.error:
            low, pat = line.lower(), pattern.lower()
            spans, pos = [], low.find(pattern.lower())
            while pos != -1:
                spans.append((pos, pos + len(pat)))
                pos = low.find(pat, pos + 1)
        if any(s < end and start < e for s, e in spans):
            return entry.get("reason", "allowed")
    return None


def iter_files(target: Path):
    if target.is_file():
        yield target
        return
    for p in sorted(target.rglob("*")):
        if p.is_file() and not (set(p.parts) & SKIP_DIRS) and p.suffix.lower() in TEXT_SUFFIXES:
            yield p


def scan(target: Path, profile: str, rules: list[tuple], allow: list[dict], skill: str) -> list[dict]:
    hits = []
    col = 1 if profile == "generic" else 2
    base = target if target.is_dir() else target.parent
    for p in iter_files(target):
        try:
            content = p.read_text(encoding="utf-8-sig")
        except (UnicodeDecodeError, OSError) as exc:
            hits.append({"file": str(p), "line": 0, "category": "READ", "severity": "warn",
                         "match": "", "note": f"cannot read as UTF-8: {exc}", "text": ""})
            continue
        rel = p.relative_to(base).as_posix() if p != target else p.name
        for line_no, line in enumerate(content.splitlines(), 1):
            for rule in rules:
                severity = rule[col]
                if severity is None:
                    continue
                for m in rule[3].finditer(line):
                    hits.append({
                        "file": rel, "line": line_no, "category": rule[0], "severity": severity,
                        "match": m.group(0), "note": rule[4], "text": line.strip()[:160],
                        "allowed": allowed(allow, skill, line, m.start(), m.end()),
                    })
    return hits


def main(argv: list[str]) -> int:
    as_json = "--json" in argv
    show_allowed = "--show-allowed" in argv
    no_local = "--no-local" in argv
    args = [a for a in argv if a not in ("--json", "--show-allowed", "--no-local")]
    profile = None
    if "--profile" in args:
        k = args.index("--profile")
        profile = args[k + 1] if k + 1 < len(args) else ""
        del args[k:k + 2]
        if profile not in ("generic", "project"):
            print("--profile must be generic or project", file=sys.stderr)
            return 2
    repo_root = Path(__file__).resolve().parent.parent
    if args and args[0] == "--all":
        if len(args) > 1:
            repo_root = Path(args[1]).resolve()
        targets = sorted(p.parent for p in repo_root.glob("*/SKILL.md")
                         if not p.parent.name.startswith((".", "_")))
    else:
        targets = [Path(a) for a in args]
    if not targets:
        print(__doc__)
        return 2
    config = load_config(repo_root)
    local_rules, local_allow, local_status = compile_local(Path(__file__).resolve().parent.parent)
    rules = BUILTIN_RULES + local_rules
    allow = config.get("allow", []) + config.get("leak_allow", []) + local_allow
    report = []
    n_err = n_warn = 0
    for target in targets:
        skill = target.name if target.is_dir() else target.parent.name
        prof = profile or "generic"
        hits = scan(target, prof, rules, allow, skill)
        live = [h for h in hits if not h.get("allowed")]
        errs = [h for h in live if h["severity"] == "error"]
        warns = [h for h in live if h["severity"] == "warn"]
        n_err += len(errs)
        n_warn += len(warns)
        report.append({"skill": skill, "profile": prof, "errors": len(errs), "warnings": len(warns),
                       "allowed": len(hits) - len(live), "hits": hits if show_allowed else live})
    if as_json:
        print(json.dumps({"local": local_status, "errors": n_err, "warnings": n_warn, "skills": report},
                         indent=1, ensure_ascii=False))
    else:
        print(local_status)
        for r in report:
            status = "FAIL" if r["errors"] else ("WARN" if r["warnings"] else "OK  ")
            print(f"[{status}] {r['skill']} ({r['profile']} profile): {r['errors']} errors, "
                  f"{r['warnings']} warnings, {r['allowed']} allowed")
            for h in r["hits"]:
                tag = "allowed" if h.get("allowed") else h["severity"].upper()
                print(f"    {tag:7} {h['category']:8} {h['file']}:{h['line']}: {h['match']!r} - {h['note']}")
                print(f"            | {h['text']}")
        print(f"-- {len(report)} target(s), {n_err} error(s), {n_warn} warning(s)")
    if not local_rules and not no_local:
        print(local_status, file=sys.stderr)
    if n_err:
        return 1
    if not local_rules and not no_local:
        print("FAILED: the local deny-list did not load. Copy tools/denylist.example.json to "
              "tools/denylist.local.json and fill in your own terms, or pass --no-local to "
              "accept a scan without it.", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    sys.exit(main(sys.argv[1:]))
