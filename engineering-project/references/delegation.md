# Delegation

## Contents

1. When and to whom
2. T3 Code (if you use it)
3. Two ways to start a T3 thread
4. The brief
5. Rules that came out of use

## 1. When and to whom

- Delegate self-contained parts with a written brief; keep small edits yourself. Each
  account has its own usage limit, so a delegate on another account saves the
  coordinating session's budget. It is not free: every child still reads its inputs.
- Which accounts and providers you may use, and which account sits behind which
  instance, belongs in the project memory or your personal `CLAUDE.md`, not in a skill.
- Provider limits: when a provider's quota runs out, do not use it until its reset date or
  until the user says so. Move its tasks to another instance.
- Current models: read them from `orchestrator_capabilities` (T3 Code) or the provider's
  own list; do not copy model names from old notes.
- Codex cannot load skills by name: give it the path of each `SKILL.md` it needs. Keep
  Claude for work that needs it, such as reading schematic images, or when the user asks
  for a Claude model.
- Work judged by its look (pages, reports, figures that must match an existing page) goes
  to Claude: in use, Codex drafts missed the look of the page they had to match. Spread
  such tasks over several accounts; retry a rate-limited one on another.
- Run independent jobs in parallel instead of waiting for one delegate, and never split
  one set of files between two agents mid-round.
- Keep long delegate roles off the coordinator's own account: when the lead and a long
  role share one account, its usage runs high while other accounts sit idle. Hand a role
  over at a round boundary, never mid-round.
- A delegated task that fails on "rate limit reached": cancel it and restart it at once,
  without asking. Order: the same account on another model, then another account. "Out
  of usage credits" means that account would pay from a paid balance: never spend paid
  credits without asking (SKILL.md, rule 3). Keep at most two heavy sessions per account
  and no wide max-effort fan-outs on one account; tell the new session which progress
  file and folders the old one left, and have it save section by section.
- Never park work for a reset that is hours away while another account has headroom. One
  lead left two benchmark tasks on an account at its weekly limit, with a resume scheduled
  39 hours later, while another account sat idle; restarted on the idle account, the two
  tasks took 18 minutes and lost six archived answers. When an account is locked for more
  than a few hours, restart its open tasks on an idle one at once: archive the partial
  work, restart from the first request, delete the scheduled resume, and say so in the
  report. Only a short five-hour stop with about 3 hours left may wait and resume the same
  thread.
- A workspace-wide credit stop ("Ask your workspace owner to refill", seen with Codex)
  takes every model of that provider out at once, so the "same account, another model"
  step does not apply: move the task to another provider. Children do not commit, so a
  failed one leaves its partial work only in its checkout: read `git status` and the diff
  there before the restart, keep what passes review (one board run left two sound
  part-value changes and routing trials that never reached the board), and name the kept
  changes in the continuation's brief. After a reset or a refill, send the account a
  one-word task first (a credit probe that waits for its answer) before a long one: a
  nightly job that found the workspace empty failed before it started, and a long harness
  should not share a nearly empty pool with the model under test.

## 2. T3 Code (if you use it)

T3 Code (Beta) is a desktop app: a local multi-agent hub. Its server listens on the
loopback interface, port 3773, while the app runs. It hosts provider instances: a default
Claude instance, further Claude accounts you add, Codex and other providers.

| Fact (Windows install) | Check |
|---|---|
| App `T3 Code (Beta).exe` in `%LOCALAPPDATA%\Programs\t3code`; server script `resources\server.asar\apps\server\dist\bin.mjs` | the files |
| Home `%USERPROFILE%\.t3`; provider instances in `userdata\settings.json`; projects in `userdata\statev2.sqlite` (table `projection_projects`) | the files |
| Server on the loopback interface, port 3773, only while the app runs | `Get-NetTCPConnection -LocalPort 3773 -State Listen` |
| CLI launcher `%USERPROFILE%\.t3\bin\t3.cmd` (on PATH): runs the app's bundled CLI | `Get-Command t3`; `t3 thread --help` |

- Read the instance list from `settings.json`, never from recall; it changes when an
  instance is added.
- Threads cannot move between T3 servers: a thread stays on the machine that started it.
- A Claude provider that T3 shows as "not authenticated", or runs that fail at once with
  "this login reached its time limit and cannot be renewed": each T3 Claude instance has
  its own sign-in with a fixed lifetime (about four weeks seen). The access token renews
  itself, but never past that end date; then only a new browser sign-in helps, and
  scheduled tasks on that instance fail silently. Read `loginExpiresAt` from
  `claude auth status` (with the instance's `CLAUDE_CONFIG_DIR`) for every instance and
  re-sign a day or two before. Afterwards rerun the missed scheduled jobs, refresh the
  provider in T3's settings and start new threads (open ones keep the old login).

## 3. Two ways to start a T3 thread

**From inside a T3 Code session** (the `t3-code` MCP tools are listed): use
`delegate_task` with `target.providerInstanceId` set to an instance you may use, or
`t3_thread_launch` / `t3_thread_send` / `t3_thread_wait` / `t3_thread_read`. Load their
schemas with ToolSearch first (full names start with `mcp__t3-code__`).
`orchestrator_capabilities` lists what a child can be given, the current models
included. `delegate_task` returns a `taskId` for `task_status` / `task_cancel`; its
`mode` is `async` by default.

**From any shell, headless** (the app must be running). The app writes a launcher,
`%USERPROFILE%\.t3\bin\t3.cmd`, that sets the environment below and runs the app's bundled
CLI; check it with `Get-Command t3`. Where it is missing, set the environment yourself:

```powershell
$env:T3CODE_HOME = "$env:USERPROFILE\.t3"
$env:ELECTRON_RUN_AS_NODE = "1"
$env:T3CODE_DESKTOP_CLI_LAUNCHER = "1"
$exe = "$env:LOCALAPPDATA\Programs\t3code\T3 Code (Beta).exe"
$js  = "$env:LOCALAPPDATA\Programs\t3code\resources\server.asar\apps\server\dist\bin.mjs"

& $exe $js thread list --project <project path>
Get-Content <project>\tools\t3_briefs\<name>.md -Raw |
  & $exe $js thread start --provider <instance> --model <model> --title "<title>" <project path> -
& $exe $js thread show --messages 1 <thread id>
& $exe $js thread send --wait <thread id> "message"
```

With the launcher the same lines read `t3 thread list --project <project path>` and so on.

- Flags go before the arguments, as the usage lines of `thread <subcommand> --help` show
  (`t3 thread send [flags] <thread> <message>`). `--help` on any subcommand is safe and
  lists the current flags.
- `thread start ... -` reads the brief from stdin and prints the thread id. Keep the id
  in the progress file. `--wait` (on `start` and `send`) blocks until the agent finishes
  and prints its reply; it exits 1 if the run failed and 2 if the agent waits for an
  answer. `--json` prints JSON.
- `--provider` must be passed with `--model`. `--model` takes a model id
  (`orchestrator_capabilities` lists the current ones); use the model the coordinating
  session runs unless the brief needs another.
- Call the exe and the script directly (or `t3`). A `.ps1` wrapper run with
  `powershell -File` breaks on `--flags` and on the lone `-`.
- `project` has only `add`, `remove` and `rename`; there is no list. Projects are in
  `%USERPROFILE%\.t3\userdata\statev2.sqlite`, table `projection_projects`; open it
  read-only (the running app owns it). `thread list --project` and `thread start` also
  accept a path inside the project instead of a project id.
- A wrapper script with these lines is worth keeping in the project
  (`<project>/tools/t3.ps1`); call it with `&`, not `-File`.
- Piping the brief through `t3.cmd` instead of the exe is not verified; if the brief does
  not arrive, fall back to the exe line above.

## 4. The brief

Save every brief in the project (`<project>/tools/t3_briefs/<name>.md`), so the
coordinator, the child and a later reviewer read the same text. Shape that worked:

```
<Purpose in one line>. You work for <coordinating session>. <May / may not start subagents>.
Repo: <path>. Read first: <files, most important first>.
(For audits:) You wrote none of <X>; check it cold.

## Why
## What the user needs
## Task
1. ... (numbered; say what to drop first if the budget runs out)
## Deliverable
<file>; findings first; an evidence label on every number; "verified" or "inferred"
per finding; a corrections table: place | old | new | source.
## Rules
- Write only <paths>. Do not edit existing outputs. Other sessions' folders are read-only.
- Progress file first: line 1 "taken by <instance> <role> session", then checkpoint lines.
  Write early.
- Python: <which interpreter> (name it; a child that guesses loses turns).
- At most <n> processes in parallel. Shared server: own folder only, only if needed.
- Keep the turn open while your runs execute; ending it with "waiting" kills them.
- No git add / commit / push.
- No windows, no clicks: the user needs the screen.
- No live-tool calls that act on a document open in the user's GUI.
- Confidential sources never go public or into web requests.
- Do the work yourself; start no subagents (unless allowed above).
- Plain English, short sentences, tables over prose.
## Reply with
<exact contents of the final message: paths, a five-part summary, open questions>
```

## 5. Rules that came out of use

- Name the files the child may edit. Say "do not commit". Ask for "write early"
  checkpoints. Forbid windows. These four lines prevented most of the clean-up work.
- Tell the child which Python to use. On Windows `python` can be a Store stub; a child
  that guesses loses its first turns.
- The owning session reviews the result, checks the child's numbers against the primary
  source (datasheet PDF, result file), and commits. A child's summary is a claim, not
  evidence. So is the brief: a lead's brief said 11 new cells from an earlier status line,
  the child counted 9 from the metrics file and was right. When the two disagree, count
  again from the data.
- Give the outcome the user needs as the goal, with the fallbacks in order, and list every
  place the change must reach among the allowed edits. A relettering child added its own
  criterion (the new name readable in small tiles) and left 31 of 63 results and every
  contact sheet as they were, most still with the old name; the second brief's goal, "no
  old name legible in any published copy", with fit, blank label and mask as ordered
  fallbacks, finished them. A hub stager stopped because its brief let it edit document
  titles only for added files, and ten titles still carried the old names.
- Several children at once: cap them (a few at a time) and give each its own progress
  file. All children on one account stop together at that account's limit. Children that
  simulate on one host also share its memory: give each brief a memory budget and the
  launch line (`environment.md`, Linux host).
- A child that waits for files from another process (an inbox and outbox, a harness's
  verdict) waits with one blocking shell loop per call, up to about 9 minutes, under the
  tool's timeout. Agents that polled every 10 to 20 s burned tokens on idle checks. Write
  the loop into the brief.
- A child that ends its turn with a "waiting" message loses its background runs: T3
  shows the task completed, and the shell jobs die with the turn (a generator run once
  vanished without its end marker). Every brief with long runs says "keep the turn open
  while runs execute" (blocking waits, `t3_background_wait`, or a foreground loop under
  the tool's timeout). A background job also stops at 2 hours, whatever timeout is
  passed: run longer jobs in a transient user unit (`systemd-run --user`,
  `environment.md`) and write a done marker to the log. When a child completes with a
  "waiting" summary, check `ps` and its logs before trusting it. `setsid nohup` is no
  guarantee: when children stopped at their usage limits, their `setsid nohup` ngspice
  runs survived one stop and died with the next, because a runtime restart tears down the
  session's whole cgroup. After any child stop, check `ps` and restart the unfinished runs
  in a continuation.
- A child's final message that says it is starting the next task ("Starting round 18
  now") means its turn has ended and nothing runs. After every final message, read the
  child's thread (`t3_thread_read`: `status` and `activeRunId`). If it is completed, send
  the next task at once as a new turn that says to finish the whole task in that turn and
  to end only with the report or a real blocker. Never tell the user work is in progress
  without an active run: a lead reported a round as being built on such a line, and
  nothing ran for three hours.
- Messages sent to a thread in a long turn wait in its queue; it reads them only when the
  turn ends. Before you announce a decision, a freeze or a tag, read the threads that
  instruct you (`t3_thread_read`) for newer messages. A lead that ended a long layout turn
  announced a build-time option as chosen and tagged a schematic freeze; the coordinator's
  correction (compare it with the option a standing rule asks for) had waited unread for
  about half an hour, and the tag was withdrawn.
- A child that fails on a network error ("Can't reach the API server ... (EAI_AGAIN)", a
  DNS drop on the host) takes its runs with it: that child's detached campaigns had died
  too. Check `ps`, then restart it at once as a "continuation, not a restart": the same
  brief, the last entries of its progress file (what finished, what was running), and the
  order to resume each unfinished run with the same commands, so finished stages are read
  back from their result files and caches instead of being run again.
