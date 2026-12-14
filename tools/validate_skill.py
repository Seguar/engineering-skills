#!/usr/bin/env python3
"""validate_skill.py - structural checks for skill folders (standard library only).

Usage:
    python3 tools/validate_skill.py <skill_dir> [<skill_dir> ...]
    python3 tools/validate_skill.py --all [<repo_root>]

Options:
    --json     print one JSON object instead of text
    --strict   exit 1 on warnings too

What it checks (errors fail the run, warnings are printed):
    - exactly one SKILL.md, at <skill>/SKILL.md
    - frontmatter: present, parseable, name + description, name == folder name,
      kebab-case name <= 64 chars, description <= 1024 chars without angle brackets
    - YAML hazards in plain (unquoted, one-line) values that strict parsers reject
    - SKILL.md body length (warn > 400 lines, error > 500)
    - every references/..., scripts/..., assets/... path named in the skill exists
    - every bundled file is mentioned somewhere in the skill (warn when orphaned)
    - text files decode as UTF-8 without BOM; no junk (__pycache__, *.pyc)
    - syntax of bundled .py files (compile) and .sh files (bash -n, when bash exists)

The frontmatter reader is a small YAML subset (plain, quoted and block scalars,
one nested mapping level). It exists so the check needs no PyYAML install.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ALLOWED_KEYS = {"name", "description", "license", "allowed-tools", "metadata", "compatibility"}
# Keys Claude Code accepts on top of the portable set. Fine locally, rejected on claude.ai upload.
CLAUDE_CODE_KEYS = {
    "argument-hint", "disable-model-invocation", "user-invocable", "model", "context",
    "agent", "hooks", "when_to_use", "version", "paths", "effort", "shell",
}
MAX_NAME = 64
MAX_DESC = 1024
MIN_DESC = 150
WARN_BODY_LINES = 400
MAX_BODY_LINES = 500
MAX_FILE_BYTES = 300_000
JUNK_DIRS = {"__pycache__", "node_modules", ".git"}
JUNK_SUFFIXES = {".pyc", ".pyo", ".bak", ".tmp", ".orig"}
TEXT_SUFFIXES = {
    ".md", ".txt", ".py", ".sh", ".ps1", ".json", ".yaml", ".yml", ".js", ".mjs", ".csv",
    ".toml", ".cfg", ".ini", ".bas", ".m", ".ael", ".net", ".html", ".css", ".svg", ".tex",
    ".kicad_dru", ".tsv", ".xml",
}
KEY_RE = re.compile(r"^([A-Za-z0-9_][A-Za-z0-9_-]*):(?:[ \t]+(.*))?$")
BLOCK_RE = re.compile(r"^[>|](?:[+-]?\d?|\d?[+-]?)$")
PATH_REF_RE = re.compile(r"(?<![A-Za-z0-9_./\\<>*-])((?:references|scripts|assets)/[A-Za-z0-9_.\-/]+)")
PLACEHOLDER_RE = re.compile(r"\b(TODO|TBD|FIXME|XXX)\b")


def split_frontmatter(text: str):
    """Return (frontmatter_lines, body_text, error)."""
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return None, text, "no YAML frontmatter (file must start with '---')"
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            return lines[1:i], "\n".join(lines[i + 1:]), None
    return None, text, "frontmatter is not closed with '---'"


def _fold(lines: list[str]) -> str:
    """YAML folded scalar: single newlines become spaces, blank lines stay as newlines."""
    paragraphs: list[str] = []
    current: list[str] = []
    for line in lines:
        if line.strip() == "":
            if current:
                paragraphs.append(" ".join(current))
                current = []
        else:
            current.append(line.strip())
    if current:
        paragraphs.append(" ".join(current))
    return "\n".join(paragraphs)


def _unquote(raw: str):
    """Parse a quoted scalar. Returns (value, error)."""
    q = raw[0]
    out = []
    i = 1
    while i < len(raw):
        ch = raw[i]
        if q == '"' and ch == "\\" and i + 1 < len(raw):
            nxt = raw[i + 1]
            out.append({"n": "\n", "t": "\t", '"': '"', "\\": "\\"}.get(nxt, "\\" + nxt))
            i += 2
            continue
        if ch == q:
            if q == "'" and i + 1 < len(raw) and raw[i + 1] == "'":
                out.append("'")
                i += 2
                continue
            rest = raw[i + 1:].strip()
            if rest and not rest.startswith("#"):
                return "".join(out), f"text after the closing quote: {rest[:40]!r}"
            return "".join(out), None
        out.append(ch)
        i += 1
    return "".join(out), "quoted value is not closed"


def parse_frontmatter(lines: list[str]):
    """Return ({key: (value, style)}, [problems]). style: plain | quoted | block | nested."""
    items: dict[str, tuple[str, str]] = {}
    problems: list[str] = []
    i, n = 0, len(lines)
    while i < n:
        line = lines[i].rstrip("\r")
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        m = KEY_RE.match(line)
        if not m:
            problems.append(f"frontmatter line {i + 2}: cannot parse {line[:60]!r}")
            i += 1
            continue
        key, rest = m.group(1), (m.group(2) or "").strip()
        j = i + 1
        cont: list[str] = []
        while j < n:
            nxt = lines[j].rstrip("\r")
            if nxt.strip() == "" or nxt[:1] in (" ", "\t"):
                cont.append(nxt)
                j += 1
            else:
                break
        while cont and not cont[-1].strip():
            cont.pop()
        if BLOCK_RE.match(rest):
            indents = [len(c) - len(c.lstrip(" ")) for c in cont if c.strip()]
            ind = min(indents) if indents else 0
            body = [c[ind:] if c.strip() else "" for c in cont]
            value = _fold(body) if rest[0] == ">" else "\n".join(body)
            style = "block"
        elif rest[:1] in ('"', "'"):
            joined = rest + ("" if not cont else " " + " ".join(c.strip() for c in cont if c.strip()))
            value, err = _unquote(joined)
            if err:
                problems.append(f"frontmatter key '{key}': {err}")
            style = "quoted"
        elif rest == "" and cont:
            value, style = "\n".join(cont), "nested"
        else:
            value = " ".join([rest] + [c.strip() for c in cont if c.strip()]).strip()
            style = "plain"
        if key in items:
            problems.append(f"frontmatter key '{key}' appears twice")
        items[key] = (value, style)
        i = j
    return items, problems


def plain_hazards(value: str) -> list[str]:
    hazards = []
    if re.search(r":(\s|$)", value):
        hazards.append("contains ': ' (colon + space); strict YAML parsers reject it - use 'description: >-' with indented lines")
    if re.search(r"\s#", value):
        hazards.append("contains ' #'; strict YAML reads the rest as a comment")
    if value[:1] in "[]{}>|*&!%@`#,":
        hazards.append(f"starts with {value[:1]!r}, which YAML treats as syntax")
    if value[:2] in ("- ", "? "):
        hazards.append(f"starts with {value[:2]!r}, which YAML treats as syntax")
    return hazards


def find_bash():
    for cand in (r"C:\Program Files\Git\bin\bash.exe", r"C:\Program Files\Git\usr\bin\bash.exe"):
        if Path(cand).exists():
            return cand
    found = shutil.which("bash")
    if found and "system32" in found.lower():
        return None  # the WSL launcher: not usable for a syntax check
    return found


def validate_skill(skill_dir: Path) -> dict:
    errors: list[str] = []
    warnings: list[str] = []
    info: dict = {"skill": skill_dir.name, "path": str(skill_dir)}
    skill_md = skill_dir / "SKILL.md"
    if not skill_dir.is_dir():
        return {**info, "errors": [f"not a directory: {skill_dir}"], "warnings": []}
    if not skill_md.is_file():
        return {**info, "errors": ["SKILL.md not found"], "warnings": []}

    files = [p for p in skill_dir.rglob("*") if p.is_file()]
    extra_skill_md = [p for p in files if p.name == "SKILL.md" and p != skill_md
                      and not (set(p.relative_to(skill_dir).parts[:-1]) & JUNK_DIRS)]
    if extra_skill_md:
        errors.append("more than one SKILL.md: " + ", ".join(str(p.relative_to(skill_dir)) for p in extra_skill_md))

    raw = skill_md.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        errors.append("SKILL.md starts with a UTF-8 BOM; the frontmatter must be the first bytes")
        raw = raw[3:]
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        return {**info, "errors": [f"SKILL.md is not UTF-8: {exc}"], "warnings": warnings}
    if "\r\n" in text:
        warnings.append("SKILL.md has CRLF line endings (the repo keeps .md as LF)")
        text = text.replace("\r\n", "\n")

    fm_lines, body, err = split_frontmatter(text)
    if err:
        errors.append(err)
        fm = {}
    else:
        fm, problems = parse_frontmatter(fm_lines)
        errors.extend(problems)

    for key in fm:
        if key in ALLOWED_KEYS:
            continue
        if key in CLAUDE_CODE_KEYS:
            warnings.append(f"frontmatter key '{key}' works in Claude Code only; claude.ai upload rejects it")
        else:
            errors.append(f"unexpected frontmatter key '{key}' (allowed: {', '.join(sorted(ALLOWED_KEYS))})")

    name, name_style = fm.get("name", ("", ""))
    desc, desc_style = fm.get("description", ("", ""))
    name, desc = name.strip(), desc.strip()
    info["name"] = name
    info["description_chars"] = len(desc)
    if "name" not in fm:
        errors.append("frontmatter has no 'name'")
    else:
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
            errors.append(f"name {name!r} must be kebab-case (lowercase letters, digits, single hyphens)")
        if len(name) > MAX_NAME:
            errors.append(f"name is {len(name)} chars (max {MAX_NAME})")
        if name != skill_dir.name:
            errors.append(f"name {name!r} differs from the folder name {skill_dir.name!r}")
    if "description" not in fm:
        errors.append("frontmatter has no 'description'")
    else:
        if not desc:
            errors.append("description is empty")
        if "<" in desc or ">" in desc:
            errors.append("description contains an angle bracket (< or >); claude.ai upload and "
                          "package_skill reject it (Claude Code itself tolerates it)")
        if len(desc) > MAX_DESC:
            errors.append(f"description is {len(desc)} chars (max {MAX_DESC})")
        elif 0 < len(desc) < MIN_DESC:
            warnings.append(f"description is only {len(desc)} chars; say what it covers and when to use it")
        if desc_style == "plain":
            for hazard in plain_hazards(desc):
                warnings.append(f"description (plain YAML value) {hazard}")
    if name_style == "plain":
        for hazard in plain_hazards(name):
            warnings.append(f"name (plain YAML value) {hazard}")

    body_lines = body.strip("\n").count("\n") + 1 if body.strip() else 0
    info["body_lines"] = body_lines
    if body_lines == 0:
        errors.append("SKILL.md has no body")
    elif body_lines > MAX_BODY_LINES:
        errors.append(f"SKILL.md body is {body_lines} lines (max {MAX_BODY_LINES}); move depth into references/")
    elif body_lines > WARN_BODY_LINES:
        warnings.append(f"SKILL.md body is {body_lines} lines; consider moving depth into references/")
    for m in PLACEHOLDER_RE.finditer(body):
        line_no = text[: text.find(body) + m.start()].count("\n") + 1
        warnings.append(f"SKILL.md line {line_no}: placeholder {m.group(1)!r} left in the text")

    # Bundled files: junk, encoding, size, syntax.
    texts: dict[str, str] = {"SKILL.md": text}
    bash = find_bash()
    for p in files:
        rel = p.relative_to(skill_dir).as_posix()
        if p == skill_md:
            continue
        parts = set(p.relative_to(skill_dir).parts[:-1])
        if parts & JUNK_DIRS or p.suffix.lower() in JUNK_SUFFIXES:
            errors.append(f"junk file in the skill: {rel}")
            continue
        size = p.stat().st_size
        if size > MAX_FILE_BYTES:
            warnings.append(f"{rel} is {size // 1024} KB; large files slow every load of the skill")
        if p.suffix.lower() in TEXT_SUFFIXES:
            data = p.read_bytes()
            if data.startswith(b"\xef\xbb\xbf") and p.suffix.lower() != ".ps1":
                warnings.append(f"{rel} starts with a UTF-8 BOM")
            try:
                content = data.decode("utf-8-sig")
            except UnicodeDecodeError as exc:
                errors.append(f"{rel} is not UTF-8: {exc}")
                continue
            texts[rel] = content
            if p.suffix.lower() in (".md", ".sh") and "\r\n" in content:
                warnings.append(f"{rel} has CRLF line endings (the repo keeps .md and .sh as LF)")
            if p.suffix.lower() == ".py":
                try:
                    compile(content, rel, "exec")
                except SyntaxError as exc:
                    errors.append(f"{rel}: Python syntax error line {exc.lineno}: {exc.msg}")
            elif p.suffix.lower() == ".sh" and bash:
                try:
                    res = subprocess.run([bash, "-n", str(p)], capture_output=True, text=True, timeout=30)
                    if res.returncode != 0:
                        errors.append(f"{rel}: bash -n failed: {res.stderr.strip()[:200]}")
                except (OSError, subprocess.SubprocessError) as exc:
                    warnings.append(f"{rel}: bash -n could not run ({exc})")
            elif p.suffix.lower() == ".json":
                try:
                    json.loads(content)
                except ValueError as exc:
                    errors.append(f"{rel}: invalid JSON: {exc}")

    # Path references: named files must exist; bundled files should be named somewhere.
    mentioned: set[str] = set()
    missing: dict[tuple[str, str], list[int]] = {}
    for rel, content in texts.items():
        if not rel.endswith(".md"):
            continue
        for m in PATH_REF_RE.finditer(content):
            ref = m.group(1).rstrip(".,;:)")
            if ref.endswith("/"):
                continue
            mentioned.add(ref)
            if not (skill_dir / ref).exists():
                line_no = content[: m.start()].count("\n") + 1
                lines_seen = missing.setdefault((rel, ref), [])
                if line_no not in lines_seen:
                    lines_seen.append(line_no)
    for (rel, ref), line_nos in missing.items():
        where = f"{rel} line {', '.join(str(n) for n in line_nos)}"
        top = ref.split("/", 1)[0]
        if (skill_dir / top).is_dir():
            errors.append(f"{where}: names {ref!r}, which is not in the skill (dangling link)")
        else:
            warnings.append(f"{where}: names {ref!r} but the skill has no {top}/ folder; "
                            f"if it is a path in a project, write which folder it belongs to")
    for p in files:
        rel = p.relative_to(skill_dir).as_posix()
        if p == skill_md or rel in mentioned:
            continue
        if set(p.relative_to(skill_dir).parts[:-1]) & JUNK_DIRS or p.suffix.lower() in JUNK_SUFFIXES:
            continue
        if not any(rel in content or p.name in content for key, content in texts.items() if key != rel):
            warnings.append(f"{rel} is never mentioned in the skill, so nothing tells the reader to open it")

    info["files"] = len(files)
    return {**info, "errors": errors, "warnings": warnings}


def find_skills(root: Path) -> list[Path]:
    return sorted(p.parent for p in root.glob("*/SKILL.md") if not p.parent.name.startswith((".", "_")))


def main(argv: list[str]) -> int:
    as_json = "--json" in argv
    strict = "--strict" in argv
    args = [a for a in argv if a not in ("--json", "--strict")]
    if args and args[0] == "--all":
        root = Path(args[1]) if len(args) > 1 else Path(__file__).resolve().parent.parent
        targets = find_skills(root)
    else:
        targets = [Path(a) for a in args]
    if not targets:
        print(__doc__)
        return 2
    results = [validate_skill(t) for t in targets]
    n_err = sum(len(r["errors"]) for r in results)
    n_warn = sum(len(r["warnings"]) for r in results)
    if as_json:
        print(json.dumps({"errors": n_err, "warnings": n_warn, "skills": results}, indent=1))
    else:
        for r in results:
            status = "FAIL" if r["errors"] else "OK  "
            extra = ""
            if "body_lines" in r:
                extra = f" body={r['body_lines']} lines, description={r.get('description_chars', 0)} chars, files={r.get('files', 0)}"
            print(f"[{status}] {r['skill']}: {len(r['errors'])} errors, {len(r['warnings'])} warnings;{extra}")
            for e in r["errors"]:
                print(f"    ERROR: {e}")
            for w in r["warnings"]:
                print(f"    WARN:  {w}")
        print(f"-- {len(results)} skill(s), {n_err} error(s), {n_warn} warning(s)")
    return 1 if n_err or (strict and n_warn) else 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    sys.exit(main(sys.argv[1:]))
