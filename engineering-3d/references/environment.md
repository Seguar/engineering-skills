# What your setup needs

Read this before 3D work that needs more than the standard-library scripts. It lists what to
record and how to check it. Write your own values (paths, versions, the hub address) in the
project map or your personal `CLAUDE.md`, and run each check before you rely on a value.
Ask the user before installing anything.

## Checklist

| Need | Record | Check |
|---|---|---|
| Python 3 for `scripts/` (standard library only) | the command: `python3`, or the `py -3` launcher on Windows (`python` / `python3` there can be Microsoft Store stubs) | `python3 --version`; `py -0` lists the Windows installs |
| A shell with Unix tools | on Windows, Git Bash brings `mktemp`, `cygpath`, `timeout` and `tar`; hand Windows paths to Windows tools with `cygpath -w` | `bash --version` |
| numpy and trimesh (splitting a GLB), PyMuPDF (datasheet pages as images when `pdftoppm` is missing) | the Python environment that has them | `python3 -c "import numpy, trimesh, fitz"` |
| CadQuery (optional, below) | the virtual environment, if you make one | `<venv python> -c "import cadquery"` |
| KiCad 10 with `kicad-cli` | its path; a default Windows install keeps `kicad-cli.exe` and KiCad's own `python.exe` (with `pcbnew`) in `C:\Program Files\KiCad\10.0\bin\` | `kicad-cli --version` |
| KiCad's stock 3D models and demo boards | the models folder (`${KICAD10_3DMODEL_DIR}`; `share\kicad\3dmodels` in a Windows install) and the demos folder (`share\kicad\demos\`); copy a demo board before you test on it | `ls` both folders |
| A headless Chrome or Edge for pictures of a web viewer | its path (Edge on Windows: `C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`) | `ls` that path |
| Node (optional, for a viewer's own scripts) | `node`; without it, VS Code's Electron can run a Node script: `ELECTRON_RUN_AS_NODE=1 "<path to Code.exe>" script.js` (not tried) | `command -v node` |
| Blender 5.x for game-ready or render meshes | the command or wrapper that starts it, its version and the Cycles GPU backend (below) | `blender --version` |
| The CAD hub | `<hub-url>`, the hammerola client's path and version | `hammerola --help`; `git remote -v` in a hub project |
| The `hammerola` companion skill (the hub contract) | where your agent loads skills (Claude Code: `~/.claude/skills/hammerola/`) | `ls` that folder |

On Linux none of the Windows paths apply: check each tool with `command -v` first.

## Blender

- The method in `references/blender-assets.md` was written against Blender 5.3.0; the Blender
  MCP server needs 5.1 or later.
- Start it headless only: `blender -b --factory-startup --python-exit-code 1 --python <script>
  -- <args>`, with `DISPLAY` unset so no process touches the desktop session.
- Check the GPU backend (OptiX or CUDA) once with a short headless run that enables the devices
  (`references/blender-assets.md`, section 2).

## CadQuery

CadQuery is optional. To run it locally, make a virtual environment:

```bash
python3 -m venv <dir> && <dir>/bin/python -m pip install cadquery trimesh pymupdf   # Windows: <dir>/Scripts/python
```

That is an install: ask the user first. The hub builds `model.py` with its own CadQuery and
trimesh, so a dev build (`hammerola build`) is the way to see a CadQuery model without a local
install. A local `model.py` run needs the `checklib` shim (see `references/hub-publishing.md`).

## The hub client and the hub

- The client is a stdlib-only Python zipapp; on Windows run it through Python
  (`py -3 <path>/hammerola <verb>`). Verbs: login, create, connect, build, status, artifacts,
  diff, snapshot, measure, log, comments, resolve, files, proposal, rm, skill, update, rename.
  Record its version: from 0.7.0 on, the provenance gate applies (`references/hub-publishing.md`).
- The user logs in (`hammerola login`); the secret then lives in the client's config. Never
  open, copy or print it.
- Project remotes are named `hammerola-<project-id>` and point at
  `<hub-url>/git/<project-id>.git`. `git remote -v` in a hub project shows the address;
  `HUB_URL=<hub-url>` selects it for client commands that need it.
- Limits from earlier projects (not re-checked; check your hub's): 200 records per project,
  512 MB of build output, about 5 min of build time. The client also limits ids, path depth
  and archive members (see the client's `limits.py`).
- A hub instance may run without its KiCad service; then `kicadboard` cannot export a board
  there. Check with a dev build before relying on it. On such a hub the hub does not make
  the board GLB either, and a GLB listed in `project.json` must be committed: export and
  commit it yourself (`references/hub-publishing.md`, mirror step 3).
- Hub versions: newer hub builds need an admin account and give each user a personal token.
  On one instance that had not been upgraded, the nightly self-update failed its health
  check and rolled back, so the hub was down for a few minutes at the update hour. The
  upgrade is the hub owner's call; after it, every client and git remote logs in again
  with `hammerola login`. A publish that fails just after the update hour: retry a few
  minutes later.
- Builds take minutes (a quarter took more than 2 min): give a push a 600 s timeout or run it
  in the background.

## Outside this skill

Hub-native CAD projects (printed parts, a mount) live in their own folders with `AGENTS.md`,
`model.py`, `ref/design.md` (every number with its source) and `ref/measurements.md`; they
follow the `hammerola` skill.
