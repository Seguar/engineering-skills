---
name: 3d-printing
description: >-
  Method for printing a finished part on Bambu Lab printers (X1C, H2C, H2D, P1S, A1)
  from a script over the LAN, no GUI, no cloud.
  Covers headless slicing with the OrcaSlicer CLI (arm64 AppImage, xvfb thumbnails,
  Bambu presets resolved to plain JSON), the filament preset from the loaded AMS tray,
  quality presets, plate type, supports, brim, multi-hotend mapping, the FTPS upload,
  the start through Home Assistant's Bambu Lab integration or the touchscreen, verifying
  it, print status, and traps with cures (426 on upload, presets not found, filament_map
  ignored, chamber heating that stops the exhaust, plate type unknown, AMS feed faults,
  stale HMS). Load it after engineering-3d when a part is to be printed. Use it whenever
  a task says print this, 3D print, slice, slicer, OrcaSlicer, Bambu, X1C, H2C, P1S, A1,
  AMS tray, filament preset, 3MF, gcode.3mf, supports, brim, plate type, LAN mode, "is
  the printer free", "start the print", "what filament is loaded", print status, or a
  Home Assistant printer.
---

# 3d-printing: slice, upload, start and watch a print on Bambu printers

This skill takes a finished model (STL, 3MF or STEP) to a running print: headless
slicing with OrcaSlicer, the right filament preset for the loaded tray, the upload over
the LAN, the start, and the checks around it. It is not about designing the part
(`engineering-3d`, and `hammerola` for the CAD hub), nor about the printer's own
automations in Home Assistant.

Project facts go into **the printers' own project skill or map**: printer models and names, LAN addresses, Home Assistant entity
prefixes and entry ids, where the HA token and the access codes are kept, which AMS
feeds which hotend, which printer may be started remotely, room rules such as an exhaust
that must run, and the log of past prints. Load it next to this skill; its facts win.

| Need | Load |
|---|---|
| Design or change the part, fit and collision checks, STL / STEP export | `engineering-3d` |
| Publish the part on the CAD hub, its `model.py` and printed-part records | `hammerola` (third party) |
| House rules, project map, other sessions, reporting | `engineering-project` |
| The printers in use: names, addresses, entity prefixes, past prints | the printers' own project skill or map |

## House rules

1. **Start a print only on an explicit ask for that print.** "Print it" for one part is
   not a standing permission for the next one. Upload alone is harmless and needs no ask.
   - **Why:** a print on a plate with an old part on it, or with the wrong filament, can
     wreck the nozzle, the plate or the part. Only someone at the printer can see that.
2. **Someone at the printer confirms the plate is clear** (and the plate type and
   filament) before a remote start. A camera image helps; it does not replace them.
3. **A printer that needs a touchscreen start stays that way.** Without Developer LAN
   mode the firmware refuses LAN start commands; turning the mode on cuts Bambu Handy and
   the cloud. That is the printer owner's decision, not a session's. Upload, then tell
   the user the file name to pick under Files on the screen.
4. **No cloud needed.** Slicing, upload, start and status all work over the LAN. Do not
   ask for a Bambu account sign-in, and do not try one.
5. **Designed parts live in their own repos; the printer repo is never pushed.** The
   folder that holds printer addresses, serials, entity ids or access codes has no
   remote. A part that goes to a hub or a public place gets its own repo (with a
   hammerola CAD hub: `hammerola create` in a subfolder, `git init -b main` there, the
   subfolder listed in the printer repo's `.gitignore`). Slice the hub's published STLs.
   - **Why:** a push sends the whole history, so one commit with an address or code
     leaks it for good.
6. **Never print or log an access code or token.** Name where it lives; read it at run
   time.
7. **Stop or change trays during a fault only on the user's word.** Report what the
   printer shows and what to check at the printer.

## The flow

```text
model (STL/3MF/STEP)
  -> status: printer free? plate type? trays loaded?          (Home Assistant)
  -> presets: machine (model + nozzle), process (quality), filament (from the tray)
  -> flatten presets to JSON, apply choices (plate, supports, brim, chamber)
  -> slice: Orca CLI under xvfb -> <name>.<printer>.gcode.3mf + summary
  -> report time, grams, layers, preset line; thumbnail if orientation matters
  -> upload: FTPS 990, verify size                            (harmless)
  -> start: HA bambu_lab.print_project_file, or the touchscreen   (explicit ask only)
  -> verify: status leaves idle, task name matches; then watch
```

## Steps

### 1. Look first

Read the printer's state, plate and trays (`references/bambu-lan.md`, status entities).
Answer "is the printer free" from `print_status`, not from the HMS sensor. Note the
nozzle size, the plate type and which trays hold what (name, type, colour, % left, and
the hotend each AMS feeds on a multi-hotend printer).

### 2. Choose presets

| Preset | Choose by |
|---|---|
| Machine | model and nozzle size from the printer: `Bambu Lab X1 Carbon 0.4 nozzle` |
| Process | the quality the job needs; default `0.20mm Standard @BBL <model>`; finer `0.16mm High Quality`, faster `0.24mm Draft` |
| Filament | the tray to print from: `<tray name> @BBL <model>`, else `Generic <type> @BBL <model>`; a preset the user names wins |

Only presets whose `compatible_printers` holds the exact machine name fit. The Orca 2.5
CLI cannot load Bambu presets by name: resolve them to full JSON first
(`scripts/orca_presets.py`, method in `references/orca-cli.md`).

Default tray when the user names none: the first loaded PLA tray in an AMS. Say which
tray you chose.

### 3. Set the job's choices

| Choice | Default | When to change |
|---|---|---|
| Plate type | what the printer reports | the user says another plate is in; `unknown` after a restart (traps) |
| Supports | off | overhangs or bridges the part cannot print on its own; tree (auto) |
| Brim | off | small footprint or corners that may lift; outer brim 5 mm |
| Infill, walls | preset | the user asks for a stronger or lighter part |
| Orientation | as designed (`--orient 0`) | only when the user asks Orca to orient |
| Arrange | on | off when the model's position on the plate matters |
| Timelapse | on | off when the user does not want one |
| Chamber heat | preset | set `chamber_temperatures` to 0 when the room's exhaust must run (traps) |
| Hotend (multi-hotend) | the side the tray's AMS feeds | the user names a side; mapping via CLI options only |

Keys and values: `references/orca-cli.md`, "Settings for the usual choices".

### 4. Slice

Run the Orca CLI under `xvfb-run`, cwd in the output folder, with the three flattened
JSON files (command in `references/orca-cli.md`). Keep per job: the resolved JSON, the
Orca log, the `.gcode.3mf`, and a small summary (time, grams, layers, machine, process,
filament, plate, tray, hotend).

Gate: exit code 0 **and** `result.json` `return_code` 0. Print Orca's warnings. Report
the summary line; show `Metadata/plate_1.png` when the orientation or supports matter.

### 5. Upload

FTPS on port 990, user `bblp`, the LAN access code, remote name `<name>.gcode.3mf` at
the root, then compare sizes (`references/bambu-lan.md`). An upload is harmless; it does
not start anything.

### 6. Start (explicit ask only)

| Printer can start remotely | Do |
|---|---|
| yes (Developer LAN mode on) | check it is free, ask for the plate check if nobody gave it, call `bambu_lab.print_project_file` with the tray's MQTT index as `ams_mapping` |
| no | tell the user the file name to pick on the touchscreen (Files) |

Bed levelling and flow calibration on by default; plate 1.

### 7. Verify and watch

Within about 90 s `print_status` must reach `prepare` or `running` and the stage must move
past `idle`; `task_name` must match the file. Then report: started, file, tray, plate,
estimate. For a long job, check the first layer stage after a few minutes; a pause there
is usually a feed fault (traps).

## A wrapper tool

Write the flow once as a small wrapper that slices, uploads and starts, with these
subcommands, so a session never rebuilds the command line by hand:

| Subcommand | Does |
|---|---|
| `status [-p printer]` | state, stage, progress, plate, nozzle, Developer LAN mode, loaded trays |
| `slice MODEL -p printer [--tray T] [choices]` | presets from the tray, flatten, slice, summary |
| `send FILE.gcode.3mf -p printer` | FTPS upload with size check |
| `print MODEL -p printer [--start [--yes]]` | slice if needed, upload; start only with `--start`, which asks y/N unless `--yes` |
| `files -p printer` | list `.3mf` jobs on the printer |

Choices: `--quality`, `--plate`, `--supports`, `--brim`, `--infill`, `--walls`,
`--filament`, `--side left|right`, `--orient`, `--no-arrange`, `--no-timelapse`,
`--set key=value` (any Orca key).

Keep a small printer map beside it (never in a pushed repo): per printer a label, the
machine-preset template (`Bambu Lab X1 Carbon {nozzle} nozzle`), the process suffix
(`@BBL X1C`), the HA entity prefix and config-entry id, whether remote start works and
what to say when it does not, and room flags such as "exhaust must run".

The `start` path refuses when the printer is busy or offline, and after sending waits up
to 90 s for `prepare` / `running`.

## Traps

| Symptom | Cause | Cure |
|---|---|---|
| `can not resolve preset ... directory_iterator` or `Preset was not found in the loaded bundle` | Orca 2.5 CLI cannot follow `inherits` in the packed `.opc` bundles | Pass fully resolved JSON (`scripts/orca_presets.py flatten`) |
| No filament preset for a tray | Orca re-numbers `filament_id`; Bambu tray ids (`GFL03` ...) do not match | Match by tray name, fall back to `Generic <type>`; let the user name a preset |
| Filament lands on the wrong hotend (H2C, H2D) | `filament_map` in the preset JSON is ignored | CLI `--filament-map-mode Manual --filament-map 1` (left) / `2` (right); underscored names fail with `setup params error` |
| `426 Failure reading network stream` after an upload | Data channel closed without a TLS close_notify | `conn.unwrap()` before `close()` (`references/bambu-lan.md`) |
| `glfwInit ... OpenGL context unavailable; skip thumbnail`, a `00000.log` in the cwd | No display; Orca logs into the cwd | `xvfb-run` with `LIBGL_ALWAYS_SOFTWARE=1`, cwd in the output folder |
| LAN start ignored | Developer LAN mode off: firmware rejects unsigned print commands | Touchscreen start (house rule 3) |
| Exhaust off during an ABS / ASA print (`airduct_mode` heating, chamber fan 0 %) | Filament `chamber_temperatures` >= 40 makes the start G-code close the exhaust and heat the chamber; 50 still counts | Set `chamber_temperatures` (plural, filament) to 0 when the exhaust must run: cooling mode, exhaust on, the printer still holds about 50 C. The singular key lands in the process and does nothing |
| HMS "Chamber heating failed" (`0300_9000_0001_0002`), no pause (seen on an H2C) | The filament preset asked for a chamber temperature the printer did not reach | The print went on; slice with the exhaust setting above when venting was wanted |
| Plate type `unknown` in HA | Reported after a printer restart until the next print starts | Slice for the textured plate with a warning, or ask; pass the plate when another is in |
| Stage `idle` right after `running` | First seconds of a start | Check again after 30 s |
| Pause 1-3 min in, `ams_<n>_status` `pushing_new_filament`, HMS `0700_7000_0002_0002` / `_0005` | The AMS cannot feed the tray: tangled or stuck spool, ragged tip, PTFE path. Not a slicing or mapping fault | Leave it paused; tell the user what to check. Stop and switch trays only on their word; after two trays fail, suspect the shared feed path and stop retrying |
| HMS sensor still `on` during a new print or after it ends | The sensor keeps the last code after a stop | Judge by `print_status`, `current_stage`, `current_layer` |
| About 9 min at layer 0 after a start (X1C) | Bed levelling and flow calibration | Normal; the slice estimate leaves it out |
| Timelapse files carry an older date than the print | Printer clock or its file listing (cause not checked) | Pick a timelapse by its thumbnail or first frames, not by date |

## Not covered or not verified

- Multi-colour jobs (several trays on one plate) and multi-plate projects: the flow
  handles one filament on plate 1.
- Painted supports, support blockers, modifiers: prepare those in the GUI and slice the
  saved 3MF.
- Printers outside the Bambu Lab line: the Orca CLI part holds, the upload and start
  parts do not.
- Bambu Studio's own CLI: not tried.

## What your setup needs

Record your own values in the printers' project map or your personal `CLAUDE.md`.

| Item | Placeholder | Check |
|---|---|---|
| OrcaSlicer CLI (on Linux the extracted AppImage) | `<orca>/squashfs-root/AppRun` | `<orca>/squashfs-root/AppRun --help \| head -1` |
| Plain-JSON vendor profiles of the same Orca tag | `<orca-src>/resources/profiles/BBL` | `python3 scripts/orca_presets.py --root <that folder> list machine X1` |
| Orca data dir with the vendor profiles under `system/` | `<datadir>` | `ls <datadir>/system` |
| `xvfb-run` (Linux only) | - | `which xvfb-run` |
| Home Assistant with the Bambu Lab integration, and a long-lived token kept outside any repo | `<ha-url>`, token in an environment variable | `GET <ha-url>/api/` answers |
| Per printer: HA entity prefix, config-entry id, remote start yes / no, room flags | the printer map | `status` of the wrapper |

## Scripts and references

| File | Read or run it when |
|---|---|
| `references/orca-cli.md` | installing Orca, resolving presets, building the slice command, setting plate, supports, brim, chamber, hotend, reading the outputs |
| `references/bambu-lan.md` | uploading over FTPS, getting the access code, starting through HA, the tray index, verifying a start, the status entities |
| `scripts/orca_presets.py` | listing presets, flattening one to JSON, matching a tray name to a filament preset (`--help`; standard library; tested against the 2.5.3 BBL profiles) |

## Next skill

- Designing or changing the part: `engineering-3d`, and `hammerola` for the CAD hub.
- House rules, project maps, reports: `engineering-project`.
- The printers themselves: their own project skill or map.
