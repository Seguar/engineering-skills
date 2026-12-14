# Scene generators

Read this when you write or change a scene generator, its schema, the one-file viewer build,
or the headless pictures of a web viewer.

A scene generator is a script that builds one design variant's 3D scene from its inputs and
writes two files: the scene (parts, keep-outs, routes, drawings) and the numbers (every
dimension, clearance and count the page, the report and comparison tables quote). Everything
downstream (web page, viewer, hub export, report) reads those files. Nothing downstream types
a number.

## Layout that worked

```text
<work>/gen/<VARIANT>/gen_<variant>.py      the generator (one per variant)
<work>/gen/<VARIANT>/bak_<topic>_<yyyymmdd>/  backup before a change when not under git
<work>/gen/<VARIANT>/panel_*.html|png      2D drawings the generator writes, for review
<work>/gen/_example/gen_example.py          a small clean generator that shows the schema
<work>/variants/<VARIANT>.json              scene output (generated)
<work>/variants/_example.json               schema example; files starting with '_' are skipped
<work>/study/<variant>/numbers.json         numbers output (generated)
<work>/study/<variant>/progress_<variant>.md  decision log and checkpoint notes
<work>/INPUTS.md                            cited inputs: every number with its source id
<work>/build.py                             one-file viewer build from all scenes
```

## Generator structure

Keep this order in the file; a reader then finds any value in one place.

1. Docstring: what the variant is, the frames block (or a link to it), how to run it, the
   output paths.
2. Inputs: numbers taken from `INPUTS.md` with their source id (datasheet, drawing,
   measurement). Typing a datasheet number twice is how two files start to disagree.
3. Layout choices: every value not in the inputs is a choice, named in UPPER_SNAKE and logged
   in the progress file with its reason.
4. Builders: `add()` asserts a unique id; `box(id, cat, lo, hi)` takes corners and stores
   centre and size rounded to 0.001 mm; small helpers for cylinders, tubes and rings.
5. Sub-assemblies, enclosure, cables and routes, keep-outs, access records.
6. Measurements: clearances and lengths measured on the built parts (not recomputed from the
   parameters), so a mistake in a builder shows up as a failed assert.
7. Asserts: design rules from the parameters (minimum web around a cut-out, maximum screw
   spacing, minimum gap) and the same rules measured again on the built geometry; alignment
   asserts (pin 1 of a card on pin 1 of its connector within 1e-6 mm).
8. 2D drawings from the same numbers.
9. Metrics and facts computed from the routes and parts.
10. Output transform (for example one reflection, see `references/frames.md`), then write the
    scene and the numbers.

Output conventions that saved time:

- Output paths at the top as constants, overridable by an environment variable
  (`<VARIANT>_OUT_DIR`) so a dry run writes to a scratch folder and touches no shared file.
- Write JSON with `ensure_ascii=False`, `indent=1`, newline `\n`, UTF-8; print counts and the
  key metrics at the end, so a run log shows what changed.
- Round coordinates to 0.001 mm; drop repeated points from polylines.

## Scene schema (what the checker and consumers rely on)

```json
{
 "id": "V1", "title": "...", "units": "mm",
 "frame": "x right seen from the front, y up, z to the front; origin bottom centre of the box",
 "box": {"W": 0, "H": 0, "D": 0},
 "parts": [
  {"id": "panel_front", "cat": "panel", "kind": "box", "c": [0, 0, 0], "s": [0, 0, 0], "rot": [0, 0, 0],
   "contact": ["wall_left", "wall_right"], "label": "Front panel", "note": "..."},
  {"id": "standoff_1", "cat": "standoff", "kind": "cyl", "a": [0, 0, 0], "b": [0, 0, 0], "r": 2.5},
  {"id": "nut_j1", "cat": "nut", "kind": "ring", "c": [0, 0, 0], "axis": [0, 0, 1], "r": 4, "t": 2, "ri": 3},
  {"id": "coax_1", "cat": "cable", "kind": "tube", "pts": [[0, 0, 0], [0, 0, 0]], "r": 1.5, "opt": "A"}
 ],
 "keepouts": [{"id": "ko_access", "c": [0, 0, 0], "s": [0, 0, 0], "allow": ["plug_*"], "label": "...", "why": "..."}],
 "routes": [{"id": "r1", "group": "rf", "pts": [[0, 0, 0]], "r": 1.5, "len": 0, "part": "coax_1", "bendR": 10}],
 "access": {"parts": ["win_plate*"], "open": {"translate": [0, 0, 30]}, "reveal": ["jack_*"], "note": "..."},
 "panels2d": [{"id": "front", "svg": "<svg viewBox=...>", "caption": "..."}],
 "metrics": {}, "facts": [{"k": "Shortest RF cable", "v": "123 mm", "src": "routes rf, computed"}]
}
```

- **Ids are an API.** The page, the viewer toggles, the exploded view and the hub export find
  parts by id or id prefix. Renaming a part breaks them silently. Write the id conventions in
  the generator's docstring and change them only together with every consumer.
- **`contact`** lists the parts a piece really touches (a panel on its walls, a nut on its
  panel). The checker skips those pairs, so use exact ids or tight globs; see
  `references/collision-checks.md`.
- **Keep-outs** are boxes for volumes that must stay free (finger or tool access, a connector
  mating volume, airflow). `allow` names the parts that may be inside.
- **Routes** (cables, air paths) carry a polyline and a `len` that is computed from the
  polyline, never typed. A cable part's length is the route length plus slack, rounded up to a
  purchasable step (the sources used 5 mm steps). A differential pair's legs are offsets of the
  centreline (mitred), and their lengths are compared.
- **Access record**: the parts that move to open something (a window plate and its screws), the
  translation outward from their panel, and what the opening reveals. The page's toggle drives
  it, so the same record serves page, check and hub export.
- **2D drawings** (`panels2d`) are generated SVG from the same numbers, with a `viewBox`, CSS
  classes instead of inline style, `role="img"` and an `aria-label`. A viewer usually strips
  scripts, event handlers and inline styles from them.
- **Facts** are `{k, v, src}` with `v` formatted from the metrics. A fact without `src` is a
  warning.

## Numbers file

- Every number the page, the report or a comparison quotes, in one JSON per variant.
- Key compatibility: every key of the previous round's numbers file must exist in the new one.
  When a feature no longer exists, write `null` and explain it in a `compat_*` note. Consumers
  (page tables, comparisons across variants) then keep working.
- The scene and the numbers come from one run; check that they agree before you hand over.

## Workflow rules

- Back up before editing when the folder is not under git, to `bak_<topic>_<yyyymmdd>/`. An
  existing backup or a half-written progress file means an earlier agent was cut off: read the
  log, then continue.
- Edit only the generator, never its outputs.
- Keep fixed parts where they are (bought boards, connectors, cards, positions measured on the
  real hardware) unless the user moves them. A silent move invalidates every quoted number.
- Log every choice in the progress file with its reason and the date.
- Parallel agents on different generators are fine. Shared outputs (the viewer build, the page
  data) are built once, by one owner, after all scenes are final.
- A reviewer pass on structural changes finds real defects (in the sources: a frame that could
  not be fastened, a keep-out starting above the jacks it guards, a text claiming finger access
  to jacks deep inside the box). Keep one for anything that changes how the thing is built.
- The 3D exists to find real-world problems (collisions, connector access, how a board really
  connects, cable routing), not only to look good. When asked to review a design, look for
  those and say which variants are unrealistic.

## One-file viewer build

A small `build.py` turns all scenes into one self-contained HTML viewer:

- The page template carries `<script id="scenes">...</script>`; the build replaces its body with
  `window.SCENES = {...}`.
- Every `variants/*.json` is picked up automatically; files starting with `_` (examples,
  scratch) are skipped unless named (`--with NAME`).
- Each scene is parsed (a broken JSON stops the build), written compactly, and `</` is escaped
  as `<\/` so a string can never close the script element.
- Warn when a file's `id` differs from its file name; print parts, facts, routes and kB per
  scene; list expected scenes that are missing; `--out` for test builds.
- Libraries (three.js and its controls) come from a CDN; pin the version.

## Headless pictures and checks of a web viewer

Never take the screen. Render with a headless Chrome or Edge (its path is in your setup
checklist, `references/environment.md`):

```bash
BROWSER="<path to chrome or msedge>"   # Git Bash: "/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
timeout 90 "$BROWSER" --headless=new \
  --use-angle=swiftshader --enable-unsafe-swiftshader --hide-scrollbars --window-size=1400,900 \
  --virtual-time-budget=15000 --user-data-dir="$(mktemp -d)" --screenshot="$PWD/shot.png" \
  "file://$PWD/dist/index.html#v=<id>&view=<view>"   # Git Bash: "file:///$(pwd -W)/dist/index.html#..."
```

- Use SwiftShader and do not pass `--disable-gpu`: with it the WebGL canvas comes out black.
- Give it its own `--user-data-dir`, so it never touches the everyday browser profile.
- Pass the view state in the URL hash or query (`#v=<id>&view=exploded`), so one command renders
  one state. `pwd -W` gives the Windows path that a `file:///` URL needs in Git Bash.
- Give the viewer test hooks: a query that loads it straight into a state (`?view=iso`,
  `exploded`, `bench`), and a check hook that runs the collision count and writes it into a data
  attribute (`?check=1`), so a headless run can read the result from the DOM.
- What the sources checked before calling a page 3D block done: no JavaScript errors; each
  state rendered and looked at (iso, front, rear, top, side, exploded, inside, bench and rack for
  several module counts); a 400 px phone width; JavaScript off, CDN blocked and WebGL off all
  showing a real fallback picture; the exploded toggle animates and keeps cables attached;
  `role="img"` with an `aria-label` that follows the state.
