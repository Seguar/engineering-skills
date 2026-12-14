# Skill template

Copy the block below into `<name>/SKILL.md`, replace every `<...>`, delete the sections
that do not apply. Keep the body under 400 lines; move depth into `references/`.

````markdown
---
name: <kebab-case-name, same as the folder>
description: >-
  <One sentence: what the skill is for, and for which projects (any project, or which
  one).> Covers <the concrete things a task would name: tools, files, commands, error
  messages, outputs>. <Load it next to `<neighbour>` when ...> Use it whenever <the
  situations>, and on phrasings such as "<a loose phrasing people use>", "<another>",
  "<an error message>".
---

# <Title>

<Two or three lines: what this skill is for, what it is not for, which skill to load
next to it.>

## Standing rules

1. **House rule: <rule in a few words>.**
   - **Why:** <the failure or reason behind it>.

## What your setup needs

Record your own values in the project map or your personal `CLAUDE.md`.

| Item | Default or placeholder | Check |
|---|---|---|
| <tool, version checked on> | <default path, or a placeholder such as `<work>`> | <command that proves it> |

## Procedure

1. <step, with the command in a code block>
2. <step>

## Verify

- <the gate: a command and the result that counts as done>

## Traps

| Symptom | Cause | Cure |
|---|---|---|
| <what you see> | <why> | <what fixes it> |

## Files

| File | Read when |
|---|---|
| `references/<file>.md` | <the situation> |
| `scripts/<file>.py` | <the situation; usage line> |
````

## Checklist before the pull request

- [ ] `find_skill.py` with the trigger words ranks the new skill first for its own phrases
- [ ] Description: what, covers, use-whenever, loose phrasings; 150 to 1024 characters
- [ ] Every rule has a Why; a generic skill has no quotes, names or dates of who decided it
- [ ] Every bundled file is named in the Files table
- [ ] Generic skill: no project, board, customer, machine or person; no host, IP or user path
- [ ] No secrets anywhere
- [ ] `tools/validate_skill.py` and `tools/leak_scan.py` (your local deny-list loaded) end with 0 errors
- [ ] README row added or updated
