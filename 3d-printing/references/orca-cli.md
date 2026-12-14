# OrcaSlicer CLI: headless slicing for Bambu printers

Read this when you install the slicer, build the slice command, pick presets, or a slice
fails. Checked with OrcaSlicer 2.5.3 (official arm64 AppImage) and the BBL vendor profiles of
the same tag.

## Install (Linux, x86_64 or arm64)

| Step | Command or note |
|---|---|
| Download the AppImage of your arch from the OrcaSlicer releases | The arm64 build is named `..._aarch64_V<ver>.AppImage` |
| Extract it, do not mount it | `./OrcaSlicer_*.AppImage --appimage-extract` gives `squashfs-root/`; run `squashfs-root/AppRun`. Needs no FUSE, works in a headless session |
| Plain-JSON profiles of the **same tag** | Sparse clone of the OrcaSlicer source repo at that tag, only `resources/profiles` (`git clone --depth 1 --filter=blob:none --sparse --branch v<ver> <repo>` then `git sparse-checkout set resources/profiles`). The vendor folder is `resources/profiles/BBL` |
| A private data dir | `--datadir <dir>`, with a copy of the vendor profiles under `<dir>/system/` (`BBL.json` and `BBL/`). Keeps the CLI off the GUI's own settings |
| Virtual display | `xvfb-run` (package `xvfb`); without it there are no thumbnails |
| Check | `squashfs-root/AppRun --help \| head -1` prints the version |

On Windows the installed `orca-slicer.exe` takes the same options; there is no xvfb
step. The rest of this file is the same.

## Why presets must be resolved first

Bambu presets inherit: a filament preset names a parent (`inherits`), which names its own
parent, and process presets pull in `include` templates. The 2.5 CLI cannot follow that
chain inside the packed `.opc` bundles. A preset given by name fails with
`can not resolve preset ... directory_iterator` or `Preset was not found in the loaded bundle`.

Cure: resolve each preset yourself from the plain JSON and hand the CLI three complete
files (machine, process, filament). Order of the merge:

1. the parent chain, oldest first (`inherits`, recursively);
2. each `include` template, without its `name` and `type`;
3. the preset's own keys;
4. drop `inherits`, `include`, `instantiation`; set `name`, `type`, `from: "system"`.

`scripts/orca_presets.py` does exactly this (`list`, `flatten`, `match`). Only presets
with `instantiation: "true"` are real choices; the rest are templates.

## Preset names (BBL vendor)

| Kind | Pattern | Example |
|---|---|---|
| Machine | `Bambu Lab <model> <nozzle> nozzle` | `Bambu Lab X1 Carbon 0.4 nozzle`, `Bambu Lab H2C 0.4 nozzle` |
| Process | `<layer>mm <name> @BBL <short model>[ <nozzle> nozzle]` | `0.20mm Standard @BBL X1C`, `0.16mm High Quality @BBL X1C` |
| Filament | `<brand> <material> @BBL <short model>[ <nozzle> nozzle]` | `eSUN PLA+ @BBL X1C`, `Generic PETG @BBL H2C 0.4 nozzle` |

A process or filament preset fits a machine only when the machine's exact name is in its
`compatible_printers`. Filter on that, then take the shortest matching name (the plain
variant, not the special-nozzle one). List what exists with
`orca_presets.py --root <BBL> list process "@BBL X1C"`.

## Filament preset from the loaded tray

The printer reports each tray's filament name (`eSUN PLA+`), type (`PLA`), colour
(`#RRGGBBAA`) and a Bambu filament id (`GFL03` ...).

| Rule | Why |
|---|---|
| Match by **name**: `<tray name> @...` compatible with the machine | Orca re-numbers `filament_id`, so Bambu's tray ids do not match Orca's |
| Fallback `Generic <type> @...` | Third-party spools with no own preset |
| An explicit preset name from the user wins | They may know the spool better than the RFID tag |
| Put the tray colour in `filament_colour: ["#RRGGBB"]` (drop the alpha) | The printer screen and the preview show the real colour |

```bash
python3 scripts/orca_presets.py --root <BBL> match "eSUN PLA+" "Bambu Lab X1 Carbon 0.4 nozzle" --type PLA
```

## The command

```bash
OUT=<out>/<name>.<printer>; mkdir -p "$OUT/cfg"
# write machine.json, process.json, filament.json into $OUT/cfg (flattened, then edited)
cd "$OUT"                                   # Orca drops a 00000.log into the cwd
LIBGL_ALWAYS_SOFTWARE=1 xvfb-run -a -s "-screen 0 1280x1024x24" \
  <orca>/squashfs-root/AppRun --datadir <datadir> \
  --load-settings "$OUT/cfg/machine.json;$OUT/cfg/process.json" \
  --load-filaments "$OUT/cfg/filament.json" \
  --slice 0 --arrange 1 --orient 0 \
  --export-3mf <name>.<printer>.gcode.3mf --outputdir "$OUT" \
  --enable-timelapse \
  /abs/path/part.stl
```

| Option | Meaning |
|---|---|
| `--load-settings "m.json;p.json"` | machine then process, `;`-separated, one quoted argument |
| `--load-filaments "f1.json;f2.json"` | one file per filament slot |
| `--slice 0` | slice all plates (`i` = plate i) |
| `--arrange 1` / `0` | auto-place on the plate / keep the model's position |
| `--orient 0` / `1` | keep the designed orientation (default for designed parts) / let Orca rotate |
| `--export-3mf <file>` + `--outputdir <dir>` | the printable `.gcode.3mf` (G-code, thumbnails, slice info) |
| `--enable-timelapse` | slice with the timelapse wipe; leave it out for no timelapse |
| `--filament-map-mode Manual --filament-map 1` | multi-hotend: which hotend each filament uses (next section). Not listed in `--help`, but honoured |
| `--allow-newer-file` | slice a 3MF saved by a newer Orca or Bambu Studio |

Inputs: STL, 3MF or STEP, given as absolute paths (the cwd is the output folder).

## Settings for the usual choices

Edit the flattened process (or filament) JSON before the run. Values are strings; keys
that hold a list need a list of the same length.

| Choice | Key and value |
|---|---|
| Plate type | process `curr_bed_type`: `Textured PEI Plate`, `Cool Plate`, `Engineering Plate`, `High Temp Plate`, `Supertack Plate` |
| Supports | process `enable_support: "1"`, `support_type: "tree(auto)"` |
| Brim | process `brim_type: "outer_only"`, `brim_width: "5"` |
| Infill | process `sparse_infill_density: "25%"` |
| Walls | process `wall_loops: "3"` |
| Quality | choose another process preset (`0.16mm High Quality`, `0.24mm Draft` ...), do not edit layer height by hand |
| Chamber (enclosed printers with a chamber heater) | filament `chamber_temperatures` (plural, a list); see below |
| Anything else | find the key in the flattened JSON; set it where it already exists, else in the process |

Printer-side plate names map to these: `textured_plate`, `cool_plate`, `eng_plate`,
`hot_plate`, `supertack_plate` (what Home Assistant reports as `print_bed_type`).

### Chamber heating and the exhaust (H2C, and any printer with a chamber heater)

A filament preset with `chamber_temperatures` of 40 or more (in the 2.5.3 H2C presets:
Bambu ABS 65, Generic ABS and Generic ASA 60; PLA and PETG 0) makes the start G-code heat the chamber: the air duct goes to heating mode and
the exhaust fan stops. Even 50 counts as heating. If an exhaust must run (a fume
extractor or purifier on the vent), set `chamber_temperatures` to `0` in the filament
JSON: the printer then runs in cooling mode with the exhaust on, and its own control
still holds about 50 C. The singular `chamber_temperature` lands in the process and
does nothing on the H2C. Whether the exhaust must run is a fact of the printer's room:
the printers' project map says it.

## Multi-hotend printers (H2C, H2D)

The machine preset has two entries in `nozzle_diameter`. Each filament is mapped to a
hotend by `filament_map`: `1` = left hotend (T1), `2` = right hotend (T0).

- `filament_map` inside the preset JSON is **ignored**. Pass it on the command line:
  `--filament-map-mode Manual --filament-map 1` (one value per filament, comma-separated).
- The underscored spellings (`--filament_map`) fail with `setup params error`.
- Which AMS feeds which hotend is fixed by the installation. Read it from the printer
  (Home Assistant: `sensor.<prefix>_ams_<n>_connected_nozzle`), then map the filament to
  that side. A filament on the wrong hotend means the AMS cannot reach it.

## Outputs and how to read them

| File | Holds |
|---|---|
| `<outputdir>/result.json` | `return_code` (0 = good), `error_string`, `warnings` |
| `<name>.gcode.3mf` | a zip: `Metadata/plate_1.gcode`, `Metadata/plate_1.png` (thumbnail), `Metadata/slice_info.config` |
| `slice_info.config` | `key="prediction"` (seconds), `key="weight"` (grams), `key="printer_model_id"` |
| head of `plate_1.gcode` | `total layer number: N` |

Judge a slice by both the exit code and `result.json`; keep the Orca stdout and stderr in
a log beside the outputs. Report time, grams, layers and the preset line
(machine | process | filament | plate | tray). Show `plate_1.png` when orientation or
supports matter.

## Traps

| Symptom | Cause | Cure |
|---|---|---|
| `can not resolve preset ... directory_iterator`, `Preset was not found in the loaded bundle` | 2.5 CLI cannot follow `inherits` in `.opc` bundles | Pass flattened JSON (`orca_presets.py flatten`) |
| No filament preset for a tray | Tray id and Orca `filament_id` differ | Match by name, fall back to `Generic <type>` |
| Filament on the wrong hotend | `filament_map` in JSON ignored | CLI `--filament-map-mode Manual --filament-map N` |
| `setup params error` | Underscored option name | Use the hyphenated names |
| `glfwInit ... OpenGL context unavailable; skip thumbnail` | No display | `xvfb-run` and `LIBGL_ALWAYS_SOFTWARE=1` |
| A `00000.log` appears in some random folder | Orca writes its log into the cwd | Run with the cwd in the output folder |
| Exhaust off, chamber heating during ABS | Filament `chamber_temperatures` >= 40 | Set it to 0 when the exhaust must run |
| Slice made for the wrong plate | Plate type left at the preset default | Set `curr_bed_type` from the printer's reported plate or the user's word |

Not verified with this flow: multi-colour jobs (several filaments on one plate),
multi-plate projects, painted supports or support blockers (these need a 3MF prepared in
the GUI).
