#!/usr/bin/env python3
"""find_skill.py - find the skills this machine already has (standard library only).

Usage:
    python3 scripts/find_skill.py <words ...>      rank skills by how well they match
    python3 scripts/find_skill.py --list           every skill, one line each
    python3 scripts/find_skill.py --where <name>   every copy of one skill, and whether
                                                   the copies differ
Options:
    --repo <dir>   the team repo clone (default: the SKILLS_REPO environment variable)
    --root <dir>   add another folder that holds skill folders (repeatable)
    --top <n>      how many matches to print (default 10)

On Windows run it with `py -3`. It reads the SKILL.md frontmatter (name, description)
of every skill folder it finds in:
    the personal skill folders (~/.claude/skills, ~/.codex/skills, ~/.agents/skills),
    the claude.ai skills synced into Claude Code (~/.claude/skills/synced/), plugin
    skills, the project skill folders (.claude/.agents/.codex skills) of the current
    folder and its parents, and the team repo clone when --repo or SKILLS_REPO names it.
It changes nothing.
"""
from __future__ import annotations

import glob
import hashlib
import os
import re
import sys
from pathlib import Path

HOME = Path.home()
ROOT_GLOBS = [
    "~/.claude/skills",
    "~/.claude/skills/synced/*",
    "~/.codex/skills",
    "~/.agents/skills",
]
PLUGIN_GLOB = "~/.claude/plugins/**/skills"
PROJECT_DIRS = [".claude/skills", ".agents/skills", ".codex/skills"]
REPO_ENV = "SKILLS_REPO"
SKIP = {".git", "node_modules", "__pycache__", ".system"}


def expand(pattern: str) -> list[Path]:
    pattern = pattern.replace("~", str(HOME), 1) if pattern.startswith("~") else pattern
    return [Path(p) for p in glob.glob(pattern, recursive=True) if os.path.isdir(p)]


def roots(extra: list[str], repo: str | None) -> list[Path]:
    found: list[Path] = []
    for g in ROOT_GLOBS:
        found += expand(g)
    found += expand(PLUGIN_GLOB)
    here = Path.cwd().resolve()
    for d in [here, *here.parents]:
        for sub in PROJECT_DIRS:
            if (d / sub).is_dir():
                found.append(d / sub)
    team = repo or os.environ.get(REPO_ENV)
    if team:
        clone = Path(team).expanduser()
        if clone.is_dir():
            found.append(clone)
        else:
            print(f"team clone not found: {clone} (from --repo or {REPO_ENV})", file=sys.stderr)
    found += [Path(e).expanduser() for e in extra]
    return found


def frontmatter(text: str) -> dict[str, str]:
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end < 0:
        return {}
    out: dict[str, str] = {}
    key = None
    block: list[str] = []
    for line in text[3:end].splitlines():
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if m:
            if key and block:
                out[key] = " ".join(block)
            key, val = m.group(1), m.group(2).strip()
            block = []
            if val and val[0] not in ">|":
                out[key] = val.strip("'\"")
                key = None
        elif key and line.strip():
            block.append(line.strip())
    if key and block:
        out[key] = " ".join(block)
    return out


def digest(folder: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(folder.rglob("*"), key=lambda q: q.relative_to(folder).as_posix()):
        if p.is_file() and not (SKIP & set(p.parts)) and p.suffix not in {".pyc"}:
            h.update(p.relative_to(folder).as_posix().encode())
            h.update(p.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()[:10]


def collect(extra: list[str], repo: str | None) -> dict[str, list[dict]]:
    skills: dict[str, list[dict]] = {}
    seen: set[str] = set()
    for root in roots(extra, repo):
        for md in sorted(root.glob("*/SKILL.md")):
            folder = md.parent
            if folder.name in SKIP:
                continue
            real = os.path.realpath(folder)
            if real in seen:
                continue
            seen.add(real)
            try:
                text = md.read_text(encoding="utf-8-sig", errors="replace")
            except OSError:
                continue
            fm = frontmatter(text)
            name = fm.get("name") or folder.name
            skills.setdefault(name, []).append({
                "path": str(folder),
                "link": folder.is_symlink(),
                "description": fm.get("description", ""),
                "body": text.lower(),
            })
    return skills


STOP = {"a", "an", "and", "any", "are", "can", "do", "does", "for", "how", "i", "in", "is",
        "it", "me", "my", "of", "on", "or", "the", "there", "this", "to",
        "what", "which", "with"}


def hits(word: str, text: str) -> int:
    return len(re.findall("(?<![a-z0-9_])" + re.escape(word), text))


def score(name: str, copy: dict, words: list[str]) -> float:
    s = 0.0
    desc = copy["description"].lower()
    for w in words:
        s += 5 * hits(w, name.lower()) + 2 * hits(w, desc) + min(hits(w, copy["body"]), 20) * 0.2
    return s


def main(argv: list[str]) -> int:
    extra: list[str] = []
    repo: str | None = None
    top = 10
    args: list[str] = []
    it = iter(argv)
    for a in it:
        if a == "--root":
            extra.append(next(it))
        elif a == "--repo":
            repo = next(it)
        elif a == "--top":
            top = int(next(it))
        else:
            args.append(a)
    if not args:
        print(__doc__)
        return 2
    skills = collect(extra, repo)

    if args[0] == "--list":
        for name in sorted(skills):
            c = skills[name][0]
            print(f"{name:28s} {len(skills[name])} cop{'y' if len(skills[name]) == 1 else 'ies'}  {c['description'][:90]}")
        print(f"-- {len(skills)} skills")
        return 0

    if args[0] == "--where":
        name = args[1] if len(args) > 1 else ""
        copies = skills.get(name, [])
        if not copies:
            print(f"no skill named {name!r}; try a word search instead")
            return 1
        hashes = set()
        for c in copies:
            h = digest(Path(c["path"]))
            hashes.add(h)
            print(f"{h}  {'link ' if c['link'] else '     '}{c['path']}")
        print("-- all copies identical" if len(hashes) == 1 else f"-- {len(hashes)} different versions")
        return 0

    words = [w.lower() for w in args if w.lower() not in STOP] or [w.lower() for w in args]
    ranked = sorted(
        ((score(n, c[0], words), n, c) for n, c in skills.items()), key=lambda t: -t[0]
    )
    shown = 0
    for s, name, copies in ranked:
        if s <= 0 or shown >= top:
            break
        shown += 1
        print(f"{s:6.1f}  {name}  ({copies[0]['path']}{', +' + str(len(copies) - 1) + ' more' if len(copies) > 1 else ''})")
        print(f"        {copies[0]['description'][:200]}")
    if not shown:
        print("no skill mentions those words; check the team repo README and open pull requests next")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
