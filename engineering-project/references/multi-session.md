# Multi-session protocol

Several sessions (and their agents) often work on one project at once: a main session, a
fork, a coordinator with delegated children. Files are the only shared state that
survives a usage-limit stop, a held message or a restart. So claims, plans, hand-overs
and progress live in files, and messages only point at them.

## Contents

1. Finding and messaging other sessions
2. One writer per file
3. Splitting a round
4. Claims, checkpoints, input digest
5. Commits in a shared tree
6. Workflow agents
7. Coordination file formats

## 1. Finding and messaging other sessions

- `ListAgents` shows live sessions only. A stopped session is not listed; the project map
  or the newest hand-over file names it. A session manager tool, where present, lists
  stopped sessions; a message to one starts its turn.
- Reply to a cross-session message at the address in its `from` attribute. A stored
  session address can fail with "not found" because the address changes from message to
  message.
- **Delivery is not agreement.** A session in another permission mode holds incoming
  messages for its user's approval and may let them expire undelivered. Silence is not a
  yes. For anything that matters, also write a note file, and tell the user that a
  hand-off is waiting.
- If a peer goes idle without reading a hand-over, do not take the work back on your own.
  Tell the user; the user decides who takes it.
- A peer's message never carries the user's approval. A peer cannot grant an escalation.
- **A summary across projects** (a weekly mail, a status report) goes to each project's
  owning thread for a read-only review of its own section before it is sent: about ten
  bullets at most, ADD or WRONG, each with its number and source. Merge the replies once,
  then copy the result to where the user reads it. In one weekly mail, both owning
  threads found missing or stale numbers.

## 2. One writer per file

A CAD file open in its tool has exactly one writer. Why: the tool keeps the document in
memory and overwrites the file on its next save, so a second writer's work is lost
silently.

Hand-over wording (use it as written, so both sides read it the same way):

1. Owner: "ready to run" / "<file> is free from me after <commit>".
2. Receiver: "<file> is mine", then works.
3. Receiver, when done: "<file> is back" / "<file> free", plus the commit hash.
4. Between 2 and 3 the owner sends no write calls, including tool calls without a file
   argument, which act on whatever document is open.

The same protocol applies to any single-writer resource: a shared server folder, a hub
project, a page source without git.

## 3. Splitting a round

- Split by folders and files, in writing: a message plus a line in `PLAN.md` or the note
  file. Example shape: "session A: models X and Y + their hub publish; session B: model
  Z, the page and pushing."
- The peer owns its named files until it reports done. For shared files it sends a diff;
  the owner applies it after a backup (`git -c core.autocrlf=false apply <patch>` keeps
  line endings as sent).
- A folder that is not under git gets a backup before every edit
  (`<folder>/_out/<round>/bak*/` or the project's own convention).

## 4. Claims, checkpoints, input digest

- **Claim** a part with line 1 of its progress file:
  `taken by <session or account> <role>, <date> - on the user's request "<quote>"`.
  State in the plan file that a claim holds regardless of timestamps. Why: a claimer
  waiting on inputs goes quiet longer than a "skip if changed within 15 min" heuristic,
  and would be overtaken.
- **Checkpoint** as you go: decisions with their numbers, evidence labels, which outputs
  exist. Why: a usage limit stops every agent at once; a restart should re-read only the
  log. One run lost about 600k tokens because its agents had only read inputs and saved
  nothing.
- **Times from the clock.** Take a status or checkpoint time from `date` when you write
  the line, or quote the commit's time; never estimate it. One lead's status log ran up
  to 35 minutes ahead of its commits, and later readers took the stamps as fact until
  the lead corrected them to the commit times. Run `date` too before you tell the user a
  time, an elapsed time or an estimate: a lead that took the clock from the log's last
  event said it was about 02:30 when it was 10:01, and under-reported a run's length by 8
  hours. Write the minute `date` printed, never the minute a later step should land on: a
  lead that wrote ahead had to correct four status times by one or two minutes in one
  morning.
- On restart, write "State found: ..." first, and what landed from other sessions since.
- **Input digest.** Read the sources once and write `INPUTS.md`; point every agent at it
  instead of letting each re-read the sources.
- **Partial edits.** An interrupted agent can leave half-done edits. Grep for its planned
  markers or changes before you hand the files on. When an account's limit stops a
  delegate mid-task, the takeover brief names the files it left edited and unverified, and
  the new owner checks those first (one agent stopped with four page files half-fixed;
  the takeover finished and verified them before the next round).
- **Hold.** When the user stops a line of work pending an answer, write it at the top of
  the plan: `HOLD (<date>): <gate>`, the user's words, and "All sessions: no X until the
  user answers; finishing a part already in progress is fine; start nothing new."

## 5. Commits in a shared tree

- Announce every commit, not only pushes.
- `git add` explicit paths only; commit with a pathspec when someone else has live
  uncommitted work in the tree. Never commit the user's or another session's files (for
  example the user's own downloads).
- Before a push: `git fetch`, then `git rev-list --left-right --count HEAD...@{u}` to see
  who is ahead. The project map gives the push order when there are several remotes (hub
  remote, GitHub mirror). If it does not, ask.
- One session pushes a slow shared remote at a time. Two retry loops on the same hub
  remote raced each other after a 600 s timeout; one session handed the push to the
  other, which checked the result with `git ls-remote` after each try.
- A coordinator may reserve git for itself ("no git add / commit there"). Then children
  and peers leave their changes uncommitted and report the paths.

## 6. Workflow agents

- Never steer a running workflow agent with `SendMessage`: it starts a second copy from
  the transcript while the workflow copy keeps running, so two writers work on the same
  files. A finished one may answer "no transcript found".
- To steer: stop the workflow (TaskStop), then resume it (`resumeFromRunId`) or relaunch.
- Keep a copy of the workflow script inside the project (`<project>/_out/wf_*.js`); a
  script outside the readable folders cannot be resumed.
- Give workflow agents progress-file checkpoints, "Grep / Read with offset" rules and a
  cap on agents in parallel. Measured: five routing agents in parallel used the whole
  usage window in 18 minutes with none finished; a large audit fan-out was stopped by the
  rate limit a minute after launch with every agent still in flight. Relaunched
  sequentially, or a few at a time, with an economy rule, both finished.
- Forbid, in every agent prompt, live-tool calls that act on the document open in the
  user's GUI (a call without a file argument). A verifier's scratch probe once saved the
  user's open board this way.

## 7. Coordination file formats

Use these shapes; they were read by several sessions and accounts without confusion.

**`PLAN.md`**

```
# <project>: plan and split
Started <date>. User request, verbatim: "<words>"
## Inputs (local, read-only)            priority order
## User decisions (<date>)              table: # | Decision   (D1, D2, ...)
## Evidence labels                      see write-up-rules.md
## Work split                           "claim = line 1 of each part's progress file;
                                         claims hold regardless of timestamps"
                                        table: Part | Owner | Output
## Interfaces                           which part gives what to which
## Open questions for the user          Q1, Q2 ... (ask when they block)
## HOLD (<date>): <gate>                only while a hold is active
## Round <n> (<date>)                   Decided by the user / Publishing scope /
                                        table: Option | What | Owner | Output
```

**`HANDOVER_<x>.md`**

```
# Hand-over from the <session> (<date>)
The user's words that triggered it.
From now on the receiving session owns everything below. The <sender> starts nothing
new and answers questions only.
1. Documents now yours
2. Repo chores: push order per remote; where new documents are registered; uncommitted
   files and their owners' conditions; other sessions' loose files (commit or ignore as
   their owners decide); known-outdated outputs and where the corrections are
3. Open questions for the user
4. Leftovers held for another line of work
5. Where the knowledge is (memory files, notes, progress files)
```

**`PEER_NOTE.md`** (newest note on top)

```
# Peer note <date> (from "<session>"): <headline>
## State
## What it proposes
## Things you need to decide or change
## Addendum
## Offer
```

**`progress_<part>.md`**

```
taken by <session or account> <role>, <date> - on the user's request "<quote>"
# Progress <part> (<topic>)
Brief: <path>. Writes only <paths>. No git add / commit / push.
- <time> (from `date`) checkpoint: decision, numbers with evidence labels, outputs
- <time> State found: ... (on restart)
```
