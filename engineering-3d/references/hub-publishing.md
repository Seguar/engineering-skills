# Publishing 3D models to the hub

Read this when a design's 3D has to end on the CAD hub: exporting meshes from a web scene, a
mesh-catalogue `model.py`, the hub's limits, publishing from a shared repo, and the
publication mirror of a KiCad project.

The hub is hammerola: a self-hosted CAD hub at `<hub-url>`. A project is a git repository on
the hub; pushing a commit builds its `model.py` (CadQuery and trimesh on the hub side) and
publishes an immutable revision with a viewer, previews and documents. The `hammerola` skill
holds the contract (record kinds, `checklib`, views, documents, the push and build cycle,
variants). Load it and follow it; this file adds what earlier projects learned on top of it
and does not repeat it.

## Routes to the hub

| Geometry lives in | Route | Why |
|---|---|---|
| CadQuery code (enclosure, bracket, printed part) | native `model.py` with `parts()`, `views()`, `checks()` | the hub checks CAD bodies itself |
| a web page's three.js scene | export meshes from the page, load them as mesh records | the hub then shows exactly what the page draws |
| a KiCad board | board documents in `project.json`, plus a 3D model from a GLB export (`references/board-3d.md`) | the board file stays the source |

Do not rebuild a web scene in CadQuery to get it onto the hub. In the sources a CadQuery rebuild
drifted from the page, a spline sweep hung the STL export past the hub's build time
limit, and joint spheres pushed the build output past 512 MB. Exporting the page's own meshes
fixed all three, and the hub model then looks like the page model.

## Exporting meshes from a three.js page

Run the exporter inside the page, so it uses the page's real scene builder, real three.js and
real canvases (printed text and silkscreen come out as geometry). Mechanics that worked:

- Traverse `root.traverseVisible`. For each triangle apply the object's `matrixWorld` (column
  major), then turn y-up into z-up: `(X, Y, Z) -> (X, -Z, Y)`.
- If `det(matrixWorld) < 0` (a mirrored object) swap two vertices so the normal stays outward;
  skip objects with `|det| < 1e-9` (collapsed or hidden instances).
- `InstancedMesh`: world matrix times `instanceMatrix(i)` per instance; an instance colour
  multiplies the material colour.
- Colours: three.js material colours are linear. Convert with
  `color.clone().convertLinearToSRGB().getHexString()`, then snap to the page palette when the
  sRGB distance is small (the sources used 26 on a 0..255 scale), else keep the raw colour.
- Skip overlay materials (mark them with `userData.role = 'overlay'`), transparent materials
  with opacity below about 0.6, and helper objects. Split multi-material meshes by
  `geometry.groups`.
- Decals (canvas textures) have no place in the hub record contract (no textures): turn their
  ink pixels into flat rectangles per dominant colour.
- Bucket triangles by (role, colour); one binary STL per bucket: 80-byte header, uint32 count,
  per triangle float32 normal and three vertices (little endian) plus a uint16 zero.
- Record budget: merge the smallest-area bucket into the nearest-colour bucket (same role
  first) until the count fits; every role keeps at least one record. Use the same merge plan
  for every pose, so the closed and exploded records correspond one to one.
- Poses: export the closed pose and the exploded pose (moving groups at their offset, cables
  rebuilt), because a mesh record cannot be moved by a view.
- Write a `manifest.json`: option, project, scene, time, and per record its key
  (`<prefix>-<role>-<colour>`), role, colour, triangle count, area and a few member names.

Getting the files out of the page: a tiny receiver on localhost that the page POSTs to.

```python
# serve.py pattern: run with  python3 -I serve.py   (the -I keeps the folder's files off sys.path)
# serves its own folder (exporter script, pinned three.js copy) and saves
# POST /save/<project>/<file>  ->  out/<project>/<file>
# file names checked against ^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$ ; CORS headers for the page's origin;
# Cache-Control: no-store ; OPTIONS answered 204 ; ThreadingHTTPServer bound to 127.0.0.1 only
```

- Load the exporter into the page from the receiver, run it per variant, and let it POST each
  file with a few retries and back-off; a dry-run flag skips posting.
- Run it in a headless browser or the agent's built-in browser, never in a window that takes
  the screen.
- Keep `out/` and the downloaded three.js copy out of git (`.gitignore`).

## A mesh-catalogue `model.py`

```python
# shape of the pattern (see `hammerola` for the record contract itself)
try:
    import checklib
except ImportError:                      # local runs; the hub provides the real one
    class checklib:
        measured = derived = estimated = staticmethod(lambda v, why: v)

ROLE = {"walls": "Side walls", ...}      # role -> human text shown beside each part
STATE = {"base": "stays", "mod": "closed", "exp": "exploded", "sys": "system view"}
_CAT = []                                # cached: parts() and views() share one load

def _catalogue():
    # read ref/manifest.json; per record: {"mesh": trimesh.load(stl, force="mesh"), "kind": "mock",
    #   "color": "#rrggbb", "note": re.sub(r"[<>\x00-\x1f]", " ", text)[:200]}
    # turn ONE record (the floor) into a CadQuery box from its mesh bounds:
    #   cq.Workplane("XY").box(*(hi - lo)).translate(tuple((lo + hi) / 2))
    ...
```

- One record must be a CAD body. A catalogue of mesh records only fails with
  "assembled.stl was not written", because the assembled STL is glued from bodies. A box from
  the floor mesh's bounds (or the board laminate) is enough; the preview footer then lists only
  that body, which is expected.
- Mesh records are `kind: "mock"`, take no `at`, and carry `"color": "#rrggbb"`.
- Notes: at most 200 characters, no `<`, `>` or control characters.
- Views select by key prefix: `assembled` = `base-` + `mod-`; `inside` = `base-` + the inner
  roles of `mod-`; `exploded` = `base-` + `exp-`; system views only when their records exist.
- Take group membership (which parts move, which belong to a removable window) from the page's
  own grouping, never from a hard-coded list in `model.py`.
- Keep the `ROLE` texts and the docstring in step when a group moves; the hub shows them.
- No `checklib.py` at the model root (it shadows the hub's own), nothing to install, no network,
  environment or subprocess in `model.py`: details in `hammerola`.

## Limits that have bitten

| Limit | Value (from the sources, not re-checked) | What to do |
|---|---|---|
| records per project | 200 | merge buckets by colour; keep system views lean |
| commit message | 200 characters; a longer one stopped a publish | a short subject naming the source commit; details in the README |
| build output | 512 MB, all views' tessellation plus documents | trim hidden faces, measure a heavy view before adding it |
| build time | about 5 min | no spline sweeps or many booleans; export meshes instead |
| provenance gate (client 0.7.0 on) | module-level UPPER_SNAKE floats need `checklib.derived/measured/estimated` | wrap each with its reason |

## Publishing (the order that worked)

A push sends the branch's whole history, so everything the repo ever held reaches the hub.
Never push a repo that holds or held private machine data (LAN addresses, serial numbers,
access codes, tokens): give each part designed there its own small repo, ignored by the
private one (for example printed parts designed beside a printer-control repo).

1. Commit the source change first (page, generator, board). The hub commit message names that
   source commit: "Re-export from the design page (<sha>, <what changed>)".
2. Re-export, replace the project's `ref/` folder whole (never patch single files), update
   `model.py` texts.
3. `git log -3` in the hub repo: other sessions may have re-exported in the meantime. Build on
   top of their commit.
4. `hammerola build` (in the project folder) for a dev draft you look at yourself. Never run it
   in a working tree that holds another session's uncommitted work: it publishes the working
   copy. Read the build log from the top, then `hammerola artifacts dev` and
   `hammerola snapshot dev --view <v> --angle iso` (or `--angle right|back|top`, or
   `--angle=ELEV,AZIM`) and look at the PNGs.
5. Commit only the project folders with a pathspec. In a repo with one folder per hub project,
   a commit that touches one folder builds only that project.
6. `git push hammerola-<project-id> main`. The push waits for the build and fails unless published:
   run it in the background or with a 600 s timeout.
7. `hammerola artifacts latest`, look at the preview and at a snapshot from the side that shows
   the change, then report the `published:` URL with its revision and the source commit.

Failures:

| Symptom | Meaning | Fix |
|---|---|---|
| `rejected (fetch first)` | someone published in between | `git pull --no-rebase hammerola-<project-id> main`, then push (a rebase would drop the published build's commit) |
| `remote unpack failed` or `early EOF` | the hub dropped the push; nothing was published | retry later; do not rewrite history; `git ls-remote hammerola-<project-id> main` shows what the hub has |
| `HTTP 502`, `early EOF` or `remote unpack failed` on the **first** push of a new project | the first push carries the source repo's whole history: from a 3.5 GB `.git` it failed every time, while pushes to existing projects, which carry only the new commits, went through with several hundred MB | publish a new project from a compact checkout: a new repo that fetches only the source repo's root commit (`git fetch <repo> $(git rev-list --max-parents=0 HEAD)`), with the project folder and the publish script copied in. Publish every later revision of that project from the same checkout, so the hub history continues; one checkout per hub project. Copy the hub's `project.json` back and commit the same files in the source repo |
| a push to an **existing** project uploads hundreds of MB or more, or fails like a first push | the push carries the source repo's unrelated history since that project's last publish: 0.15 to 2 GB per project after one busy day (measure with `git rev-list --objects --disk-usage <last published sha>..HEAD`) | publish every project from its own compact checkout. For a project already published from the source repo, seed one at its last published commit: `git clone --shared --no-checkout <repo> <dir>`, `git -C <dir> sparse-checkout set --cone <project folder> <publish tools>`, `git -C <dir> checkout -B main <sha>`. Each publish copies the project folder in and pushes a fast-forward of only the new files (13 s for one project). If the sha is not in the source repo, the project already has a checkout elsewhere: find it with `git -C <dir> cat-file -e <sha>` |
| the push timed out on your side | the build may still have finished | `hammerola log` / `status`, then `git ls-remote` |
| client older than the hub | the hub moved on | `hammerola update`; `hammerola skill` shows whether the companion skill is current |

## A publication mirror inside a project

For a KiCad project published to the hub at each milestone, one project kept a mirror folder
`<project>/hub/<name>/` with its own `.git` and the hub remote, and a publish script per
milestone. Pattern:

1. Gates first, in the script, as asserts: the hub project id is the expected one; the
   validation JSONs show the expected state (DRC without net conflicts, missing footprints or
   courtyard overlaps; schematic-to-board parity; the known ERC count).
2. Copy the saved, verified source into the mirror (`hardware/`: board, schematic, project,
   library tables, project libraries with their 3D models). Never edit CAD in the mirror.
3. Regenerate the documents with kicad-cli: `sch export pdf`, and
   `pcb export glb --force --subst-models --no-dnp --include-silkscreen --include-soldermask`;
   assert exit code 0 and a plausible file size.
   House rule: link schematic, board and 3D as one design. Give the GLB the board's stem
   (`hw/<board>.glb` beside `<board>.kicad_sch` and `<board>.kicad_pcb`) and list it in
   `project.json`; the hub then selects a part or net picked in one view in the other two.
   A hub without its KiCad service cannot make that GLB, and refuses a listed GLB that is
   not committed: export it in the mirror worktree, where `${KIPRJMOD}/../lib/3d` resolves,
   with `--include-pads` added to the flags above, commit it, and re-export it at every
   publish. A fitted assembly GLB that a `model.py` uses stays a separate file.
4. Write the document titles with the honest status ("placed, not routed, N DRC errors").
   Titles are published text: a rename or a wording rule reaches them too (a stager stopped
   on ten document titles that still carried renamed brands).
5. House rule: datasheets go with the board. Copy only the PDFs that the schematic's
   Datasheet fields name, to the path the fields point to (`${KIPRJMOD}/../ds/` in one
   mirror, so `hw/` and `ds/` are siblings), check each against the datasheet manifest's
   sha256, and list each in `project.json` as `{"file": "ds/<file>.pdf", "title":
   "Datasheet · <MPN>", "hidden": true}`, which keeps them out of the hub's menu (75 PDFs
   on one board).
6. Write a SHA-256 manifest of the copied source files.
7. Commit, `git pull --no-rebase`, push, and append the revision URL to a publication log.

Mirror hygiene: `.gitignore` with `*.kicad_prl`, `*.lck`, `~*`, `.hammerola/`, `__pycache__/`;
`.gitattributes` with `hardware/** -text` so KiCad files stay byte-exact. In a repo that keeps
STEP and shell scripts, `*.step text eol=lf` and `*.sh text eol=lf` keep a Windows checkout from
rewriting them, and `*.stl binary`.

Mirror checks:

- Require a clean source tree at the intended pushed commit before copying. When the
  project requires byte identity with its verified checkout, copy that checkout:
  `git archive` contains committed bytes, which may differ from CRLF checkout bytes.
  Record which representation was checked; do not mix the two in hash comparisons.
- Preserve nested sheet directories and project libraries. After a layout change,
  confirm the hub's accepted build still reports the expected schematic sheet count
  before relying on the mirror for further work.
- Honour the project's document allow-list. An rsync `.gitignore` filter is useful but
  does not implement all git-ignore escaping: an escaped autosave name may need an
  explicit exclude. Dry-run the exact filters and inspect staged paths; `-m` prunes
  directories left empty by file exclusions. Use deletion only within an authorised
  mirror sync, with source and destination checked.
- Compare mirror source paths with `git ls-files` from the source repo. Every extra
  path must be an intentional generated deliverable. Keep local reports, backups and
  validation outputs out; stage `project.json` whenever catalogue entries change.
- A script that edits `project.json` writes it back with the file's own indentation: one
  that used `json.dumps(..., indent=2)` on a one-space file rewrote all 800 lines, which
  buries the real change, and a second commit had to put the indentation back.

## Folders and board versions

- The hub makes a folder from a `/` in a project's title, so a title reads
  `<folder>/<name> (<slug>)`. Everything before the last `/` is the folder path, so
  `<project>/<revision>/<group>/<name> (<slug>)` nests. Any other `/` in the title splits it
  too: write "IQ", not "I/Q".
- A rename changes the title only; the id and every link stay. Rename with
  `hammerola -C <dir> rename` and commit `project.json` in every checkout that publishes
  the project: the next push takes the title from `project.json` and reverts an
  uncommitted rename.
- The hub's grid (front page and `index.json`) lists only what is published to `main`. Two
  projects whose repos work on `master` had built there several times but never showed,
  because `main` had no ref. Publish with `git push hammerola-<project-id> master:main`,
  and after the first publish of a new project check that the grid index lists it.
- House rule: versions of one board (for example a one-chip and a two-chip version) each get
  their own hub project under one folder.
- A version kept on its own git branch publishes with
  `git push hammerola-<project-id> <branch>:main`. The branch's `project.json` carries that
  project's id, so a branch made from it earlier has to take that commit before it
  publishes.
- A version that was first published as a variant inside another project stays there
  as a stale duplicate. Only the user removes it (next section).
- A documents-only results project that reaches its own size budget (one kept 300 MB,
  under the build-output limit) continues in a part-2 project (`<slug>-2`): pointer lines
  link the two, the overview links both, and a nearly full project takes large runs as
  renders only.

## Old projects and deletion

Never run `hammerola rm` and never delete a variant branch on your own: deletion cannot be
undone and breaks permanent links. When a model moves to another project (for example the board
3D merged into the board's own KiCad hub project, which became the main one), leave the old
project as it is and tell the user it exists.
