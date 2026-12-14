# Project-map template

Use this to write the small umbrella skill (or `PROJECT.md` map) of a **new** project. It
holds only project facts: where things live, what is permitted here, who works here,
which stage skill to load. Method, tool traps and house rules stay in the generic skills,
so the project skill stays short (aim for 60-130 lines) and does not go stale with them.

Rules for filling it in:

- Write facts you checked (`git remote -v`, `ls`, the memory folder), not plans.
- Every permission row carries the words and date of whoever granted it. No words, no
  permission.
- Name the confidential or embargoed folders here only if this map stays local. A map
  that goes to a skill repo says "the project memory file `<file>` names them".
- No passwords, tokens, IP addresses or private host names. Name the alias, the
  environment variable or the config file that holds them.
- Update it when a remote, a hub project, a permission or the session split changes.

---

```markdown
---
name: <project-slug>
description: >-
  Map and house rules for the <project> project (<one line: what is being built>). Read
  this FIRST whenever a task touches <its boards / models / pages / simulations / sessions>.
  It says which folder, repo, hub project and remote hold what, which permissions were
  given in this project, how the sessions split the work, and which generic skill to load
  next (engineering-project, pcb-kicad, pcb-fab, pcb-si, cst-studio, keysight-ads,
  matlab-engineering, vivado-pynq, rfsoc-bringup, engineering-3d).
---

# <Project>: project map

<Three to six lines: what is built, the fixed decisions with who made them and when
("<decision>" (<who>, <date>)), the variant being built and the alternatives kept.>

The house rules, the multi-session protocol and reporting are in `engineering-project`.
This file adds only what is particular to this project.

## Stage skills

| Stage | Skill | Project notes |
|---|---|---|
| Schematic / board | `pcb-kicad` | board file `<repo>/hw/<board>.kicad_pcb` |
| Fab order | `pcb-fab` | fab notes `<repo>/notes/pcb/order/` |
| SI | `pcb-si` | work folder `<sim root>/<project>_si_<date>/` |
| Simulation runs | `cst-studio` / `keysight-ads` / `matlab-engineering` | |
| FPGA build / board bring-up | `vivado-pynq` / `pynq-image` / `rfsoc-bringup` | build folder `<path>` on `build-host`; board alias `board` |
| 3D / hub | `engineering-3d` | |

## Where things live

| What | Path | Git? | Backup rule |
|---|---|---|---|
| Board project | `<path>` | yes | |
| Page or report source | `<path>` | no | `_out/<round>/bak*/` before each edit |
| Simulation work | `<path>` (same path on `sim-server`: yes / no) | | |
| Reference documents | `<path>` | | |
| Project memory | `~/.claude/projects/<encoded path>/memory/` | | |

## Remotes, hubs, pages

| Target | Address (alias, no secrets) | Push / publish order | Who may push |
|---|---|---|---|
| Hub remote | `git remote -v` name `<hub remote>` | 1 | |
| GitHub mirror | `<owner>/<repo>` (private / public) | 2 | |
| CAD hub project(s) | `<project-id>` on `<hub-url>`: <what it holds> | after each milestone? | |
| Web page | `<url>` (public / unlisted) | | |
| Artifact copy | `<artifact url>` | | |

Superseded hub projects or remotes: <id> (leave alone, never delete).

## Permissions given in this project

Nothing outward-facing is granted by default: list each grant here. Headless KiCad
Python keeps the conditions in `pcb-kicad` (Konnect first; a copy with KiCad closed,
proven by diff and DRC).

| Permission | Granted by, in their words | Date | Conditions |
|---|---|---|---|
| <push to <remote> without asking> | "<words>" | <date> | build, test, fetch first |
| <publish to the CAD hub each milestone> | "<words>" | <date> | |
| <headless KiCad Python> | "<words>" | <date> | KiCad closed, copy first, DRC |

Not granted here (ask first): <list>.

## Confidential material

<Which folders or sources must never leave the machine, or: "named in the project memory
file `<file>`". What may be carried over from them (tool mechanics only).>

## Open decisions (do not pick)

| Item | Options | Waiting for |
|---|---|---|

## Sessions

| Session (title) | Role | Owns |
|---|---|---|
| <main> | coordinator, pushes | <folders> |
| <fork> | <stage> | <folders> |

Single-writer files: <board file, page source, ...>. Hand-over wording: see
`engineering-project`, multi-session protocol.

## Memory

After a milestone, add a dated line to:
- `<memory file>` for <board work>;
- `<memory file>` for <page / 3D / system>.
```
