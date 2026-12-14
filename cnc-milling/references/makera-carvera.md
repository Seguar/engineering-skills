# Makera machines (Z1, Carvera): software, firmware and post traps

Read this when the machine is a Makera. The firmware facts were read from Makera's open
firmware source and, where marked, seen on a Z1 Pro. The Carvera machines use the same
post and a related open-source controller; check each point on a Carvera before relying
on it. The machine's own project skill or map says which model, options and tools are
present.

## 1. Z1 Pro in numbers (Makera spec)

| Item | Value |
|---|---|
| Spindle | 150 W, 0-13000 RPM, closed-loop speed |
| Travel | 200 x 200 x 100 mm |
| Cutting feed | Makera Studio caps its G-code at 1200 mm/min; rapids about 2000 |
| Collets | 3.175 mm standard; 3, 4 and 6 mm optional |
| Tool change | manual quick change: the machine asks for `Tn` and measures the length on its tool sensor |
| Probe | wired Z probe, pressure sensing, so it works on bare laminate (Z height only, not a 3D probe) |
| PCB limit (Makera's guide) | 0.2 mm line and space, vias 0.4 mm or larger; finer is possible with a 0.1 mm V-bit and good levelling |

## 2. Firmware behaviour

| Item | Behaviour |
|---|---|
| `Tn M6` | prompts "change the tool to Tn" and measures the new length. If `Tn` is already the active tool, it does nothing: no prompt, no measurement; the job runs with whatever is in the spindle and the old length (seen: a probe driven into a board) |
| `M495` | Studio's Auto Z Probe + Auto-Level: fits the probe (T0), sets Z0 on the copper at the path origin, then maps heights with `G32 R1` over the cut rectangle. It leaves T0 active, so the file's first `Tn` prompts and measures |
| Map reference | the map's zero is its first point (`z_reference` in `CartGridStrategy.cpp`); probe Z0 there |
| Dust collector output | `M851 S100` on, `M852` off; auto mode `M331` makes it follow the spindle, `M332` turns auto mode off |
| Vacuum bed on the collector | in auto mode suction drops while probing and at every tool change (read from source, not yet seen): collector on by hand or `M851 S100`, auto mode off |
| Soft limit | machine Z of -1 mm is the upper soft limit; an active levelling correction can push a retract past it and raise an alarm (seen) |
| Homing | keeps the active levelling correction (seen); check the map state before travel |
| Alarms seen | halt 1 on a crash into the tool sensor; halt 12 "probe invalid" while measuring T0; halt 24 "motor error Z" |
| Status broadcast | the machine sends its state (Run, Tool, Idle, Pause, Alarm) on the LAN every few seconds. A 4 s Idle between steps and a short Run after the end (the move home) are normal; call a job done after about 2 min Idle |
| Control connection | Makera Studio holds it; a second client may lock it out (not tested). Watch the broadcast instead |

## 3. Makera Studio

- **Imports:** "Import PCB (KiCad Gerber & Drill)". A Gerber import splits into two
  layers, `--basic` and `--pad`; an Excellon import becomes one layer per diameter.
- **Closed graphics only:** "There is a non-closed graphic in the selected graphic"
  means a stroke or a loose segment. Import closed regions and pocket them
  (`pcb-milling.md`). Studio welds abutting strips back into rings and finds the holes
  geometrically (seen: 25 strips became 30 meshes, two polylines per ring).
- **Routing floor:** Studio routes no path in a gap below its own limit for a tool, and
  may refuse a gap equal to the tool width. A coupon read on screen finds the limit.
- **Depth** is set in 0.01 mm steps.
- **Tool entries:** check angle and tip of each V-bit entry; a 10 deg bit was once
  exported as `angle=60 halfAngle=5`.
- **Defaults cost time:** ramp height, 15 mm retract and plunge 100 made one bench job
  4.7 hours, a quarter of it cutting. Set ramp height 0, retract 1-2 mm when nothing
  stands above the board, plunge 300; or fix an exported `.nc` with an air-time remover.
- **Running an outside file** (`.cnc` from a converter or a coupon generator) from the
  **Device** tab: *Processing progress*, **Open**, **Set Origin** on the lower-left
  corner, tick **Auto Z Probe** and **Auto-Level**, then **Start**. Z-probe X/Y offset
  0, 0 relative to **Path Origin**, not *Recommended* (which probes mid-part). Points per
  axis are 3 / 5 / 9 / 15: pick about 10 mm spacing. Clearance 2 mm. **Scan Margin** only
  traces the rectangle.
- **Assist options for FR4 / Rogers:** Auto Blow off, Auto Bed Clean off (glass dust).
  Auto Vacuum off when the blank is on the vacuum bed (it is presumably collector auto
  mode); switch the collector on by hand before Start. On tape it can stay on.
- **Outside `.cnc` format** that runs: CRLF line ends, `T<n>M6` with automatic length
  measurement, `M851 S100` / `M852` for the collector (matches a community Z1 PCB CAM
  profile that was checked on a machine).
- **Abort loses the resume point:** suspend / resume keeps a position, but abort discards
  it and homing makes Play start from line 1. Restart from a safe point with a resume
  script (`SKILL.md`, helper tools).
- **No Linux build:** run Studio on a Windows workstation.

## 4. The `.mks` project file (undocumented)

- A zip with `makera` (empty marker), `makera.prj` (JSON, the whole project),
  `makera.bin` (binary scene graph: imported geometry and toolpath meshes), `prjImg.png`.
- `makera.prj`: `machine` (model, max RPM, max feed, travel), `stStockInfo` (stock size,
  material), `lstCoordinate` (per coordinate system: `images[]` imported layers,
  `path[]` operations). Operations carry `pathName` with a `[Tn]` prefix, `type`
  (0 = 2D pocket, 1 = 2D contour), `depth`, `safe` (`safeZ` 15 by default), the selected
  child meshes and an inline tool entry.
- The meaning of `contourPosition`, `workDirection`, `direction`, `pocket_strategy` and
  `emPathState` is **not known**. A generator must copy them from operations Studio
  itself wrote; guessing inside against outside on a contour mills the traces off.
- Whether Studio trusts inline tool numbers or re-reads its library is not tested.

## 5. Fusion with the Carvera post

1. Machine: Manufacture > Manage > Machine Library > import Makera's machine file
   (`Makera Z1 3 axis.f3d`; a 4-axis file exists too).
2. Post: `Carvera.cps` in Fusion's Posts folder. **"Manual Tool Change Behavior" =
   "Stock Air/Z1"** on the Z1's stock firmware; the other choices target the Carvera C1 or
   community firmware.
3. **"Spindle-based External Control"** on makes the collector follow the spindle
   (`M851 S100` / `M852`); turn it off for a job on the vacuum bed and run the collector
   by hand.
4. Tools: Tool Library > right-click Local > Import libraries; one preset per material.
   Tool numbers must be unique: the machine prompts by number.
5. In each operation pick the tool, then the preset named after the material (an
   adaptive preset for adaptive clearing).

## 6. Sources

- Z1 firmware (tool change, `M495`, `M851`, auto mode): https://github.com/MakeraInc/MakeraZ1Firmware
- Makera speeds and feeds, PCB column: https://wiki.makera.com/en/speeds-and-feeds
- Makera vacuum bed guide: https://wiki.makera.com/en/Z1/Accessories/VacuumBed
- Makera PCB guide: https://wiki.makera.com/en/software/MakeraCAM_userguide#working-with-pcbs
- A double-sided board verified on a Z1, 5 x 5 levelling: https://github.com/Tropikej/pcbcam
- Z1 PCB CAM with a real Makera Studio export: https://github.com/JoeApo108/z1pcb
- Small-spindle numbers: Bantam Tools speeds and feeds; Carvera community "CNC A to Z"
- Rogers fabrication guidelines (RO4000, RO3000, RT/duroid, PTFE safety): rogerscorp.com
- LPKF tooling guide for RF boards
- Over-milling and filter frequency shift on RO4003C: https://www.mdpi.com/2079-9292/13/15/3100
