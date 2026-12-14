# What your setup needs

The team skills name machines by role, not by host name. Record your own values once:
per project in the project map (`project-map-template.md`), per machine in your personal
`CLAUDE.md`. For a secret, name the SSH alias, the environment variable or the config
file that holds it, never the value. Run each check on the machine the fact is about: a
fact from one machine does not hold on another (`uname -s` prints `Linux` on a Linux host;
`$env:OS` is empty there and set on Windows).

## Contents

1. The checklist
2. Windows workstation
3. Shared servers
4. GPU jobs and local models on a shared host
5. Documents and vendor sources
6. Session memory
7. If GUI automation is requested

## 1. The checklist

| Role | Record | Check or skill |
|---|---|---|
| The workstation | OS and shells; the working Python (row below); which GUI tools run here | `$PSVersionTable.PSVersion`, `bash --version` |
| Tool install folders | per machine that runs them: KiCad 10 (`kicad-cli`, its `python`, `pcbnew`), CST, MATLAB, Keysight tools, KiCost, the hub client, Blender | `kicad-cli version`; `where matlab` (Windows) or `which matlab`; list the folders |
| The simulation server | SSH alias `sim-server`, its key file and user; the remote shell; your own work folder there; which tools it runs; whether project files may be copied there (a project fact) | `ssh -o BatchMode=yes sim-server` logs in without a prompt; section 3 |
| The build machine | SSH alias `build-host`; the Vivado / Vitis version; Docker; your build folder | `vivado-pynq` |
| The licence server | `<port>@<licence-server>` in each licensed tool's licence variable; whether it needs the site network or a VPN | the licence check of the stage skill (`cst-studio`, `keysight-ads`, `matlab-engineering`, `vivado-pynq`) |
| The board | SSH alias `board`; the Jupyter address if used; the lock file when several people or agents share it | `rfsoc-bringup`, `pynq-image` |
| The CAD hub | `<hub-url>`; the `<project-id>` of each project (project map); the hub client and its config file | `hammerola` |
| The work root | `<work>`, the folder that holds the project repos; when the same projects live on two machines, a path map between them | `ls <work>` |
| Which Python | per machine: the interpreter that has the packages your scripts need (numpy at least), and KiCad's bundled Python for `pcbnew` | `py -0p` (Windows); `<python> -c "import numpy"` |
| Agent tools (optional) | the T3 Code instances you may delegate to | `delegation.md` |

The hub client keeps its password in a config file under `.config` in your home folder.
Never open, print or type it: the user logs in. Stage skills give the tool details
(`pcb-kicad`, `cst-studio`, `matlab-engineering`, `keysight-ads`, `engineering-3d`).

## 2. Windows workstation

| Fact | Check |
|---|---|
| `python` and `python3` can be Microsoft Store stubs that only print an install hint; `py -3` or the tool's bundled Python is the working one | `where python` shows `...\Microsoft\WindowsApps\python.exe`; `py -0p` lists the real ones |
| `gh`, `jq` and a system `node` may be missing | `where gh jq node` |
| Node scripts run through VS Code's Electron: set `ELECTRON_RUN_AS_NODE=1` and call `%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe <script.js>` | the exe exists; usage reported, not re-checked |
| House rule: no installs without the user (no `pip install`, `npm install`, `winget`). Why: an install changes a machine the user and other sessions rely on | |

Consequences:

- Tell every child agent which Python to use. "There is no system `python`; use KiCad's
  `python.exe` or the tool's own Python" was the line that worked in briefs.
- Without `gh`, GitHub actions that need the API (creating a repo, a PR) go to the user.
- Without `jq`, parse JSON with `py -3 -c "import json,sys; ..."`.
- Git Bash and Python disagree about `/tmp`: convert paths with `cygpath -w`, or use
  Windows paths. Write Python files with the editor tool, not a shell heredoc (heredoc
  escaping turned `\n` into a newline and lost `\1`).

## 3. Shared servers

Do not connect unless your task needs it. The project map or your `CLAUDE.md` names the
alias. A new project has none yet: search the memory folders (section 6) for the host, or
ask the user, and record the answer in the new project's memory.

Every server:

- Reach it over SSH with its dedicated key (`ssh -i <key> -o IdentitiesOnly=yes
  -o BatchMode=yes <user>@<host>`, or an alias such as `sim-server` that sets these).
  `BatchMode` makes a wrong key fail at once instead of waiting at a password prompt.
- Before loading it, check that no one else's run is using it. Never stop a run you did
  not start without its owner's OK. Work in your own folder there.
- Never `pkill -f <pattern>` over SSH with a pattern that also matches the SSH command
  line: it kills your own connection. Locally the same holds for `pgrep -f` / `pkill -f`
  in a script: the pattern matches the calling shell. A Python loop over
  `/proc/*/cmdline` run from a heredoc did the same: the heredoc text matched, and the
  loop killed its own bash. Wait on a PID, or kill PIDs you recorded at launch.
- In a `while read ...; do ssh <host> ...; done < list` loop, use `ssh -n` (or
  `< /dev/null`): plain `ssh` reads the rest of the list from stdin, and the loop stops
  after the first line.

A Windows server (the simulation server):

- The remote shell is `cmd`. Run PowerShell there as `powershell -EncodedCommand <base64
  of UTF-16LE script>`; that avoids every quoting layer.
- Start a detached job with `Invoke-CimMethod -ClassName Win32_Process -MethodName Create`,
  **one per SSH call**: a second Create in the same call returned 8 (failure).
- A scheduled task created without `/IT` did not start.
- A server without a system Java: a project that needs one brings its own JRE in its
  folder.
- It can double as the Windows test machine when hosted CI is not available (GitHub
  Actions on a private repo stops when the account's billing fails): send the ref as a
  git bundle, use a per-user Python and a fresh venv in your own folder, and say in the PR
  which platforms stayed unchecked (macOS, for example).

A Linux host:

- MATLAB, Keysight ADS and CST have no Linux arm64 builds: on an arm64 host those runs
  stay on a Windows machine (the workstation or the simulation server). Windows binaries
  and Windows JREs are useless there. Blender published no Linux arm64 build either
  (checked with 5.3); a source build works, run headless only (`-b --factory-startup
  --python-exit-code 1`).
- Repos checked out on Windows and copied there: `core.autocrlf=input` keeps them from
  looking modified.
- A long local job (a solve queue with its copy-back, a route chain) runs in its own
  systemd user unit: `systemd-run --user --unit <name> --working-directory <dir> /bin/bash
  <run.sh>`, with lingering enabled for your account. A job left in the agent's own
  process tree stopped when that agent's run failed on a network outage; a unit kept
  running across agent turns. `setsid nohup` is not enough: an agent-runtime restart tears
  down the session's whole cgroup and killed 18 detached simulator jobs 24 minutes in.
  Pass `--setenv=PATH=$PATH --setenv=HOME=$HOME` when the job needs your tools, and check
  it with `systemctl --user status <name>`.
- Size parallel simulator workers by memory, not by cores. 18 ngspice workers at 6-9 GB
  each, beside two other agents' runs, ran one host out of memory, and the OOM killer took
  every agent run with it. Measure one job's peak RSS on a short run, pick the worker count
  from it, and launch each agent's jobs under
  `systemd-run --user -p MemoryMax=<budget> -p MemorySwapMax=0`, so an overrun kills only
  that agent's jobs. With several agents simulating at once, the coordinator splits the RAM
  and writes each budget into the briefs (one project: 50 GB for the lead, 25 GB per side
  task, about 20 GB left for the system and the agents).
- An unexpected reboot of a shared host (no shutdown sequence in the log, the journal
  closed uncleanly, the SSD's power-cycle and unsafe-shutdown counts each one higher: a
  power loss or reset) ends everything that ran there: agent turns (shown as cancelled at
  that minute), detached jobs, watchers and `/dev/shm` copies. Afterwards find the boot
  (`last -x reboot`, `journalctl --list-boots`, the end of `journalctl -b -1`), list the
  threads and delegates whose runs stopped at that minute, and resume each from its last
  checkpoint or commit.
- Python packages go in `~/.local` (`pip --user --break-system-packages`), with the
  user's OK; the apt matplotlib is built for numpy 1.x.
- A shared internet link: while a session pulls tens of GB (model weights, container
  images), pip and uv crawl. Fetch a missing wheel with parallel range requests, check it
  against the SHA256 that PyPI publishes, and install from the file.
- Files to a machine you cannot reach over SSH: stage them with a `SHA256SUMS` manifest,
  serve the folder with a temporary `timeout 3600 python3 -m http.server <port> --bind
  <an address only your own machines reach> --directory <stage>`, and delegate the
  download and checksum check to an agent on that machine. Then stop the server by its
  PID. When no agent answers there either, stage the files on a server both machines
  reach, check that they arrived, and give the user one `scp -r` line to run; say in the
  report what was left out.
- Vivado / Vitis builds run on the build machine (`build-host`): load `vivado-pynq`.

## 4. GPU jobs and local models on a shared host

Several GPU jobs at once beside other people's services: an out-of-memory kill can take
those services down with it, so:

- Memory gate: before a job over 5 GiB, wait until `MemAvailable` in `/proc/meminfo` is
  at least the job's peak plus 25 GiB. Poll every 30 s and log the wait. Measure the
  peaks you do not know and write them down.
- One heavy GPU process at a time outside a shared service: run it under
  `flock <project>/_work/<name>.lock <command>`, and hold the lock only while it runs.
  Every lane waits on the lock (blocking `flock`); none polls it with `flock -n` in a
  loop. A polling lane kept missing the lock between another lane's back-to-back builds
  and starved, in two stages of one run; moving its launches onto the blocking queue
  fixed both.
- Guard: when `MemAvailable` falls below 12 GiB while your own heavy process runs, stop
  it and report. Never stop anybody else's process.
- Someone else's service (a ComfyUI instance, for example): never restart or reconfigure
  it and add no custom nodes; model files go only under its `models/` folder. A model
  ComfyUI keeps loaded while idle can be freed with its `POST /free` endpoint when the
  queue is empty; the next prompt loads it again. Only one agent submits prompts to it.
- A memory-heavy service you were allowed to stop (a model-serving container):
  `docker stop <container>` before your job, `docker start <container>` afterwards,
  unless the project memory records a newer instruction. Read it before you stop or
  restart the service.

Local LLMs (vLLM, Ollama):

- A runtime can refuse a model released that week (Ollama answered HTTP 412, newer
  runtime required); the vendor's day-zero vLLM container for the platform served it.
- Where CPU and GPU share one memory pool, cap vLLM: `--gpu-memory-utilization 0.45
  --kv-cache-dtype fp8 --max-num-seqs 1` worked beside other jobs; on another day 0.45
  failed to get a CUDA context with 39 GiB reported free, and 0.36 worked.
- Check free memory before each load (the model's footprint plus 20 GiB), and stop the
  server when free memory drops below 12 GiB.
- Between rounds, keep the model loaded while free memory covers the next GPU job, and
  unload it when it does not: a start took 70 to 152 s (the first request from cold 131
  s), while a short Blender build took 25 s either way. On an allocation failure, retry
  once with the model unloaded.
- A start also aborts when another job frees or takes memory during vLLM's memory
  profiling; start again under the lock with the same cap.
- Fetching and hashing 47 GB of weights took about 94 minutes: reuse the cache.

## 5. Documents and vendor sources

On a Linux host:

- HTML to PDF: snap Firefox headless through the geckodriver inside the snap
  (`/snap/firefox/current/usr/lib/firefox/geckodriver`; the `/snap/bin` wrapper hangs) with
  `TMPDIR=~/snap/firefox/common/tmp` (the snap cannot read `/tmp`). Only the font differs
  from the Edge output on Windows.
- Markdown to PDF: parse with `markdown-it-py` (CommonMark plus GFM tables;
  Python-Markdown flattens nested lists with 2- or 3-space indents) and print with
  Playwright's `chrome-headless-shell` under `~/.cache/ms-playwright/`: `--headless
  --no-sandbox --disable-gpu --user-data-dir=<tmp> --no-pdf-header-footer
  --generate-pdf-document-outline --print-to-pdf=<out>` (headings become bookmarks; @page
  footer boxes need Chrome 131 or later). Keep short tables on one page
  (`break-inside: avoid`, about 12 rows or fewer) and `tr { break-inside: avoid; }` for
  longer ones, then look at the page images.
- PowerPoint decks: pptxgenjs 4.0.1 writes an `<a:pPr>` before every run of a multi-run
  paragraph, which breaks the schema: LibreOffice then drops the bullet of a paragraph
  whose first run is bold, and PowerPoint offers a repair. Remove the extra ones in a
  post-pass and check the slides with lxml against `pml.xsd` (the pptx skill's validator
  missed it). A post-pass that rebuilds the zip copies file entries only: JSZip
  `remove()` on a folder entry deletes its contents. LibreOffice QA renders need Carlito
  (Calibri's metrics); without it the fallback font is about 15 % wider and QA shows
  overflow that PowerPoint will not have. The T3 Code client ships it (under its
  `runtime/versions/<v>/client/assets/Carlito-*.ttf`): copy it to a scratch folder and
  point soffice at a fonts.conf there with `FONTCONFIG_FILE`, leaving the system fonts
  alone. A non-breaking space in a generator must be a real U+00A0 (`"\u00A0"`).

Vendor documents:

- docs.amd.com reader pages return 404 to automated fetches, but its API answers plain
  curl: `POST https://docs.amd.com/api/khub/clustered-search` with `{"query": ...,
  "contentLocale": "en-US", "paging": {"page": 1, "perPage": 5}}` gives a `mapId`;
  `GET /api/khub/maps/<mapId>/toc`, then `/topics/<contentId>/content` (contentId, not
  tocId).
- Old Xilinx PDFs: web.archive.org `/web/<timestamp>id_/<url>` (429 means wait).
- Data sheets behind a CDN bot wall (the download hangs on HTTP/2 or returns HTML):
  `curl --http1.1` with browser headers (the recipe is in `pcb-fab`, under fetching data
  sheets).

## 6. Session memory

- Claude Code keeps per-project memory in `~/.claude/projects/<encoded path>/memory/`
  (`%USERPROFILE%\.claude\projects\<encoded path>\memory\` on Windows). An agent instance
  with its own config folder (an extra account in T3 Code, for example) keeps its memory
  under that folder: `<config folder>/projects/<encoded path>/memory/`.
- `<encoded path>` is the project's working folder with every character that is not a
  letter, digit or `-` replaced by `-`: `C:\src\my_proj` becomes `C--src-my-proj`, and
  `/data/src/my_proj` becomes `-data-src-my-proj`.
- So one project can have several memory folders (one per instance and per working
  folder). Read `MEMORY.md` in each that exists; write to the one the project map names.
- Transcripts (`*.jsonl`) sit next to the memory folder. A single line can be megabytes:
  never `cat`, `head` or plain `grep` them; use a script that prints only the fields and
  lines you need.

## 7. If GUI automation is requested

Only when the user explicitly asks for it (standing rule 1). Then:

- Prefer IPC or UI Automation that acts on a named window over coordinate clicks.
- Before every coordinate click, check that the foreground window **and** the window under
  the point both belong to the target process; refuse otherwise.
- Take a fresh screenshot right before each click whose target came from an older one.
  Screen captures need the same guard: capture the window, not a screen rectangle.
- Tell the user before a stretch that takes the mouse, or ask.
- Close a dialog without focus by posting `WM_CLOSE` to its handle (no keystrokes).
- Launch a GUI program minimised (PowerShell `Start-Process ... -WindowStyle Minimized`).
- If an action lands in another app, stop and report it. Never "fix" it there (no
  deleting messages on the user's behalf).
