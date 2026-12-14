---
name: find-or-make-skill
description: >-
  How to find a skill that already exists and how to make or change one in the team's
  engineering-skills repo. Covers how skills reach a session, where they live (Claude
  Code and Codex skill folders, project .claude/skills, claude.ai skills synced into
  Claude Code, plugin and third-party skills, the team clone), installing and updating
  team skills, a finder script that ranks installed skills against a few words, the
  generic and project layers, when to extend a skill instead of adding one and when a
  memory file is enough, the validator's layout and frontmatter rules, a description
  that triggers, the house style, the leak scan with a local deny-list, the pull request
  for a change, and testing that a new skill triggers. Use it whenever a task says skill
  or SKILL.md, before writing any skill, and on phrasings such as "is there a skill
  for", "which skill covers", "make a skill", "turn this into a skill", "update the
  skill", "the skill did not trigger", "skills repo", "install the team skills", "sync
  the skills".
---

# Find or make a skill

This skill says how to look for a skill before writing one, and how to write, check,
share and test one so that every engineer's agents get it. The method of a technical
area belongs in that area's skill, not here.

## How a skill reaches a session

- At the start, each session gets the **name and description** of every installed skill,
  nothing more. The model picks a skill from that list, so **the description is the
  trigger**. A good body behind a vague description is never loaded.
- The body of `SKILL.md` loads when the skill is invoked. Files in `references/` load only
  when the body sends the reader there, so the body must say which file to read when.
- Scripts in `scripts/` run without being read into the context. Put deterministic, long
  or fiddly steps there.
- A skill folder is picked up from each agent's personal skill folder (Claude Code
  `~/.claude/skills/`, Codex `~/.codex/skills/`), from `.claude/skills` inside a project,
  from plugins, and from claude.ai (synced into `~/.claude/skills/synced/`).

## The team repo

| Item | What it is |
|---|---|
| Repo | `engineering-skills`, a private GitHub repo of the team. Clone it anywhere, for example `<work>/engineering-skills`. |
| Skills | `<skill>/SKILL.md`, with optional `references/`, `scripts/`, `assets/` |
| `README.md` | one row per skill |
| `tools/validate_skill.py` | layout and frontmatter checks: `python3 tools/validate_skill.py --all`, or a `<skill_dir>` |
| `tools/leak_scan.py` | `python3 tools/leak_scan.py --all`. Built-in rules for secrets, e-mail addresses, IP and host names, user profile paths, plus your local deny-list. Exits 3 when no local deny-list loaded, unless `--no-local`. |
| `tools/denylist.example.json` | the pattern for your own `tools/denylist.local.json` (git-ignored): your project, customer, board, machine, people and embargo terms |
| `tools/leak_config.json` | allow entries, each with a reason |

**Install** a skill by copying or symlinking its folder into `~/.claude/skills/<name>/`
(personal, every project) or `<project>/.claude/skills/<name>/` (one project). Codex reads
`~/.codex/skills/`. **Update** with `git pull` in the clone: a symlinked install follows
it, a copied install needs a fresh copy.

On Windows use `py -3` where this skill says `python3`.

## Find (cheapest first)

Stop at the first step that answers the question.

1. **The session's skill list.** Read the names and descriptions you were given. Most
   questions end here.
2. **The finder script.** It reads every installed copy on this machine and ranks them:
   ```bash
   python3 scripts/find_skill.py gerber stackup      # rank by a few words
   python3 scripts/find_skill.py --list              # everything, one line each
   python3 scripts/find_skill.py --where pcb-kicad   # every copy, and whether they differ
   ```
   It also finds skills the session list does not show: Codex's folder, a project's
   `.claude/skills`, and the team clone when you name it (`--repo <clone>`, or the
   `SKILLS_REPO` environment variable).
3. **The team repo README.** One row per skill; `git pull` in the clone first.
4. **Skills still in review.** Open pull requests on the team repo (`gh pr list` in the
   clone), and a project's own `.claude/skills`. When another session is still writing a
   skill, leave its files alone and talk to it.
5. **claude.ai and plugin skills.** `synced/` holds the claude.ai skills (read-only,
   managed by Claude Code). Plugin skills show with a prefix (`anthropic-skills:...`).
6. **Third-party skills** (a marketplace, the `skills` CLI, a vendor's repo). Ask the
   user before installing one: it runs in every session and can bring its own rules.
   The same holds for an MCP server. A pack the user approved for one project goes
   unedited into that project's `.claude/skills` (an MCP server into its `.mcp.json`),
   with a note of the source commit and licence. It never goes into the team repo.
   Local fixes go into the project's own docs or skill.

`--where` matters before an edit: several copies with different hashes mean an installed
copy was edited in place, or a copied install is older than the clone. Edit the clone,
and merge the other change first.

## Decide

| Found | Do |
|---|---|
| A skill that covers the task | Use it. Tell the user its name when they asked. |
| A skill that covers the area but misses this part | Extend it (section or `references/` file). Fewer, fuller skills trigger more reliably than many thin ones. |
| One fact or one rule | A memory file, not a skill. A skill is a procedure, a map or a set of traps used across sessions. |
| Facts of one project used by several sessions | A **project skill**: folders, remotes, hubs, decisions, permissions. Template: the project-map template of `engineering-project`. |
| Method that holds in any project | A **generic skill** in the team repo: method, tool behaviour, traps, what a setup needs; no project names. Propose it to the user first unless they asked for it. |
| The area belongs to a third-party skill | Do not edit it (its source overwrites it). Write the house rules into the matching generic skill and name the third-party one as a companion. |

## The two layers, and where to write

A generic skill says how the work is done; a project skill says where things are in that
project. Load both when both exist; the project facts win.

| What | Write it in | Then |
|---|---|---|
| Generic method | a branch of your team clone, `<clone>/<name>/`. It names no project, board, customer, machine or person. | checks, README row, pull request (below) |
| Facts of one project | the project's own skill inside its repo, `<project>/.claude/skills/<project>/`, made from the project-map template of `engineering-project` | commit it with the project; it travels with that repo |
| Your own machine values (paths, host aliases, licence server) | the project map or your personal `CLAUDE.md` | never into a team skill |

Never edit an installed copy. A symlinked install is the clone itself, so the edit lands
on whatever branch the clone has checked out; a copied install loses the edit at the next
copy.

## Layout and rules the validator enforces

```
<name>/
  SKILL.md            frontmatter + body, the only required file
  references/*.md     depth, one level down, each named in SKILL.md with when to read it
  scripts/*.py|.sh    standard-library Python or bash; named in SKILL.md with usage
  assets/             templates and files the output uses
```

- `name` equals the folder name: kebab-case, at most 64 characters.
- `description`: 150 to 1024 characters, no angle brackets. Write it as a folded block
  (`description: >-`) so colons and quotes cannot break the YAML.
- Body: warning above 400 lines, error above 500. Move depth into `references/`.
- Every `references/`, `scripts/`, `assets/` path named in the skill must exist, and every
  bundled file must be named somewhere (orphans warn).
- UTF-8 without BOM, no `__pycache__`, `.pyc`, `.bak`, `.tmp`.
- Frontmatter keys beyond `name`, `description`, `license`, `allowed-tools`, `metadata`,
  `compatibility` work in Claude Code but are rejected on a claude.ai upload.

Start from `references/skill-template.md`.

## Write the description

- First sentence: what the skill is for. Then "Covers ..." with the concrete things a
  task would name: tools, files, commands, error messages.
- Then "Use it whenever ..." with loose phrasings in quotes, the way people actually ask
  ("is the board ready for fab", "is the board clean"). People rarely name the skill or
  the tool.
- Name neighbours that split the area: "load it next to `pcb-fab`", "for JLCPCB load
  `pcb-fab-jlcpcb` too".
- Lean towards triggering: a skill read once too often costs little, a missed one costs
  the lesson it holds.
- Check overlap: run `find_skill.py` with the new skill's trigger words. It should rank
  first for its own phrases and not outrank a neighbour on theirs.

## Write the body (house style)

- Open with two or three lines: what the skill is for, what it is not for, which skill
  to load next to it.
- Short sentences, tables over prose, commands in code blocks that run as written.
- **Rules carry a "Why"** (the failure or reason behind them), so an edge case can be
  judged. In a team skill a rule is a plain house rule ("House rule: ..."), with no
  quotes, names or dates of who decided it. A project skill may record a decision with
  who made it and when.
- **Traps with their cures**, each from a real failure: symptom, cause, fix.
- **Facts carry a check**: the command that proves them and the tool version they were
  checked on ("kicad-cli 10.0.6, flags checked with `--help`"), because setups drift.
- Say what is not known or not verified. Do not fill gaps from memory.
- A generic skill names no project, board, customer, machine or person, and no host name,
  IP address or user profile path. Use placeholders (`<work>`, `<project>`, `<repo>`) and
  role names (the workstation, the build machine), and write "the project skill names
  it". A lesson from one board stays, phrased without the board ("on one board, ...").
- Where a tool needs values that differ per engineer, write a short "What your setup
  needs" checklist with placeholders; each engineer records the values in the project
  map or their personal `CLAUDE.md`.
- No secrets in any skill, ever. Name where a secret lives, not its value.
- The report rule of `engineering-project` (test, how, results, conclusions, ways to
  resolve) applies to what the skill tells a session to report, not to the skill itself.

## Check and open a pull request

Run in your team clone, on a branch (`git switch -c <branch>`):

```bash
python3 tools/validate_skill.py <name>       # or --all
python3 tools/leak_scan.py --all
```

1. Both must end with 0 errors. Read each warning; fix it or keep it with a reason. A
   leak-scan hit that is fine (a generic term, a tool version) gets an allow entry with
   its reason in `tools/leak_config.json`.
2. The leak scan needs your local deny-list, `tools/denylist.local.json` (git-ignored),
   made from `tools/denylist.example.json` with your project, customer, board, machine,
   people and embargo terms. Without it the scan exits 3; `--no-local` runs the built-in
   rules only, which is not enough for a pull request. Never commit, print or share your
   deny-list.
3. Add or update the skill's row in `README.md`.
4. Commit only the paths you changed, push the branch, open a pull request. The commit
   message says what changed and why. Never force-push `main`.
5. After the merge, `git pull` in your clone; copied installs need a fresh copy. There is
   no sync job: each engineer's installs update from their own clone.

## Test that it triggers

- Install the branch's folder (copy or symlink into `~/.claude/skills/<name>/`);
  `find_skill.py --where <name>` shows the copy everywhere it should be.
- Start a **new** session (a running one keeps the skill list it started with in most
  cases) and ask with a loose phrasing from the description, without the skill's name.
  It should load the skill on its own.
- If it does not, sharpen the description; do not lengthen the body.
- For a skill that matters a lot, the `skill-creator` skill runs trigger evals and
  description optimisation.

## Change an existing skill

1. `git pull` in the clone, then `find_skill.py --where <name>`: all copies identical? If
   not, find out which copy changed and why before you touch it.
2. Someone else is changing it (an open pull request on the same skill, or a live session
   that owns it): send them the change instead of editing alongside.
3. Edit the clone on a branch, keep the house style, and give a changed fact its check.
4. Same checks and pull request.
5. A lesson in a project skill that holds everywhere also goes into the matching generic
   skill, in generic words, through a pull request on the team repo. Your local deny-list
   catches a project term that travels with it.

## Traps

| Symptom | Cause | Cure |
|---|---|---|
| The skill exists but never loads | The description names the area, not the tasks and phrasings | Rewrite the description with concrete triggers and the phrasings people use |
| An edit vanished, or turned up as an unexpected diff in the clone | Edited an installed copy: a copied install is overwritten by the next copy, a symlinked one is the clone itself | Edit the clone on a branch; check with `--where` |
| `--where` shows several versions of one skill | An installed copy was edited in place, or a copied install is older than the clone | Merge the edit into the clone on a branch, then copy again or symlink |
| A skill is missing in a session | Installed after the session started, or into another agent's folder | Start a new session; install where that agent reads (`~/.claude/skills/`, `~/.codex/skills/`) |
| Upload to claude.ai is refused | Claude Code-only frontmatter keys | Keep to the portable keys for skills meant for claude.ai |
| The leak scan passes but a project name is in a generic skill | The scan ran with `--no-local`, or your deny-list lacks the term | Run with your local deny-list loaded; add the term to `tools/denylist.local.json` |

## Files

| File | Read when |
|---|---|
| `scripts/find_skill.py` | You look for a skill, list them, or check copies before an edit |
| `references/skill-template.md` | You start a new skill |
