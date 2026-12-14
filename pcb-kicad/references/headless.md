# Headless pcbnew scripting (KiCad 10)

Use this channel only for what Konnect cannot do, and only where the project has the
permission (SKILL.md rule 4). It changes the board through KiCad's own API, so the file
stays valid; text edits of `.kicad_*` files stay off-limits.

## Contents

1. Preconditions
2. How to run
3. Script template rules
4. KiCad 10 API notes (used in practice)
5. Worked patterns
6. Proof and apply

## 1. Preconditions

- **KiCad is closed** (project manager, pcbnew, eeschema):
  `tasklist | findstr /I "kicad pcbnew eeschema"` (PowerShell / cmd),
  `tasklist | grep -iE "kicad|pcbnew|eeschema"` (Git Bash) or
  `ps -eo pid,comm | grep -iE "kicad|pcbnew|eeschema"` (Linux) prints nothing. Reason: an
  open pcbnew writes its in-memory board over yours on its next save.
- **Load the board from next to its `.kicad_pro`.** A board loaded elsewhere picks up
  default rules, and those get saved into it. For a dry run, copy the whole set (board,
  `.kicad_pro`, `.kicad_dru`, sheets, lib tables, project libs) into one scratch folder;
  `scripts/kicad_scratch_drc.py --copy-only` does that.
- **Back up** the real board (or rely on a clean git state) before the real apply.

## 2. How to run

```
<kicad-python> -I <script.py> <board.kicad_pcb> <inputs> --dry-run
```

- `<kicad-python>` is KiCad's own Python, which carries `pcbnew`: on Windows
  `"C:\Program Files\KiCad\10.0\bin\python.exe"` (default install); with the Linux
  packages, the system `python3`. A separately installed Python has no `pcbnew`.
- `-I` keeps a stray `json.py` or `pcbnew.py` in the working folder from being imported.
- On Windows pass `C:/...` or `C:\...` paths, never Git Bash `/c/...` paths.
- Lines like `Adding duplicate image handler for 'PNG file'` on stderr are wx start-up noise of
  KiCad's Python, not an error.
- In Python source, write Windows paths as raw strings or with forward slashes: in a normal
  string a backslash plus digits is an escape (`\155` became a character once, inside a
  numbered batch path).

## 3. Script template rules

- `board = pcbnew.LoadBoard(path)`.
- **Delete by UUID, guarded.** Record each item to delete with kind, net, layer and end
  points (or via position). Before changing anything, check every one against the loaded
  board within 0.002 mm; exit 2 on any mismatch. A stale UUID list must never remove the
  wrong copper.
- **Add with exact nets.** Look nets up by name (`board.FindNet(name)`); `None` or a net
  code <= 0 means unknown: exit 2.
- **Never write the input by default.** `--dry-run` writes nothing; `--out <path>` writes a
  copy; overwriting the input needs an explicit flag (`--in-place` in the bundled script),
  used only after the proof.
- **Save** with `pcbnew.SaveBoard(path, board, True)`. `aSkipSettings=True` leaves
  `.kicad_pro` untouched. `board.Save(path)` is `SaveBoard(path, board)` with the default
  `aSkipSettings=False` and rewrites the project settings.
  - Exception: board minimums such as hole clearance and copper-to-edge clearance live in
    the `.kicad_pro`. A script that changes them must save **without** skipping settings,
    and the diff of the `.kicad_pro` is then part of the proof.
- **Zones are not refilled** by a headless edit unless you ask for it
  (`pcbnew.ZONE_FILLER(board).Fill([z for z in board.Zones() if not z.GetIsRuleArea()])`).
  The saved fill is stale until a refill; check with `kicad-cli pcb drc --refill-zones`.
- Write a JSON or text report of what the script did (counts, UUIDs, lengths).

`scripts/pcb_apply_copper.py` implements these rules for track and via deletes and adds.

## 4. KiCad 10 API notes (used in practice)

Verified in KiCad 10's `pcbnew.py` (on Windows `bin\Lib\site-packages\pcbnew.py` in the
KiCad install):
`SaveBoard(aFileName, aBoard, aSkipSettings=False)`, `BOARD.Save(filename)`,
`LoadBoard(aFileName[, aFormat])`, `ExportSpecctraDSN(board, file)`,
`ImportSpecctraSES(board, file)`, `WriteDRCReport(board, file, units, reportAllTrackErrors)`,
`GetBuildVersion()`, `FootprintLoad(libname, name, preserveUUID=False)`.

Used in working scripts:

| Job | Calls |
|---|---|
| tracks and vias | `b.GetTracks()`; `t.Type() == pcbnew.PCB_VIA_T` / `PCB_TRACE_T`; `t.GetClass()`; `t.m_Uuid.AsString()`; `t.GetStart()`, `GetEnd()`, `GetPosition()` (`.x`, `.y` in nm); `t.GetLayerName()`, `t.GetLayer()`; `t.GetNetname()`; `t.GetLength()`; via width per layer `t.GetWidth(pcbnew.F_Cu)` (KiCad 10 padstacks) |
| units | `pcbnew.ToMM(v)`, `pcbnew.FromMM(mm)`, `pcbnew.VECTOR2I(x, y)` |
| add a track | `t = pcbnew.PCB_TRACK(b)`; `SetStart`, `SetEnd`, `SetWidth`, `SetLayer(b.GetLayerID(name))`, `SetNet(net)`; `b.Add(t)` |
| add a via | `v = pcbnew.PCB_VIA(b)`; `SetViaType(pcbnew.VIATYPE_THROUGH)`; `SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)`; `SetPosition`, `SetDrill`, `SetWidth`, `SetNet`; `b.Add(v)` |
| delete / move | `b.Remove(item)`; zones and rule areas `b.Delete(z)` (`traps.md` section 5); `item.Move(pcbnew.VECTOR2I(dx, dy))` |
| connectivity | `b.BuildConnectivity()` (then count pad clusters per net) |
| pads | `b.GetPads()`; `p.GetParentFootprint().GetReference()`; `p.GetNumber()`; `p.GetNetname()` |
| footprints | `f.GetReference()`, `f.GetOrientationDegrees()`, `f.GetLayerName()`, `f.IsFlipped()`, `f.Pads()`; `f.IsBoardOnly()` / `f.SetBoardOnly(True)`; fields `f.HasField(n)`, `f.GetFieldText(n)`, `f.SetField(n, v)`, `f.GetField(n)` (KiCad 10.0.8 has no `GetFieldByName` on a footprint) |
| zones | `b.Zones()`; `z.GetZoneName()`; `z.GetIsRuleArea()`; `z.GetAssignedPriority()` / `z.SetAssignedPriority(n)`; `z.Outline()` with `TotalVertices()` / `CVertex(i)`; `z.GetLayerSet().Seq()`; `z.IsOnLayer(layer)`; `b.GetAreaCount()` |
| drawings | `b.GetDrawings()`; `d.GetBoundingBox()` |
| layers | `b.GetCopperLayerCount()` / `b.SetCopperLayerCount(n)`; `b.GetEnabledLayers().CuStack()` |
| board minimums | `ds = b.GetDesignSettings()`; `ds.m_HoleClearance`, `ds.m_CopperEdgeClearance` (nm) |
| Specctra | `pcbnew.ExportSpecctraDSN(b, dsn)`; `pcbnew.ImportSpecctraSES(b, ses)` |

Not exposed to Python: the physical stackup descriptor (dielectric table). The user sets it
in Board Setup; record the fab's stackup id in the fab notes (`pcb-fab`).

## 5. Worked patterns

| Job | Pattern |
|---|---|
| rip-up and re-route | design JSON with `delete` (UUID + recorded kind / net / layer / geometry), `tracks`, `vias`; guarded apply; `scripts/pcb_apply_copper.py` |
| trim dangling stubs | cut each stub back to the last junction (copper overlap as KiCad's connectivity sees it); delete a via only when it connects at most one item; delete dead islands; never touch frozen nets. Guard: refill, rebuild connectivity; every touched net keeps its pad-cluster count and the board its unconnected count, else roll back that net; if still different, write nothing (exit 3) |
| footprint fields and `board_only` | export the netlist (`kicad-cli sch export netlist --format kicadxml`), read `comp/@ref`, `datasheet` and `field[@name]`; set fields on the footprint, new ones hidden on `F.Fab` / `B.Fab` by `f.IsFlipped()` like KiCad's own F8; `SetBoardOnly(True)` for board-only parts. Konnect / IPC carries neither |
| move a fan-out with its part | move tracks and vias that belong to the chip with `Move(VECTOR2I)`; assert counts before saving; afterwards saved placements == plan, no stub on a wrong-net pad, DRC counts per rule unchanged |
| reduce the copper layer count | assert no tracks or zones on the dropped layers, `SetCopperLayerCount(n)`, check counts and parity. Konnect `add_layer` can only add |
| zone priority | `SetAssignedPriority` on one of two touching same-net zones (cures `zones_intersect`) |
| board minimums | `GetDesignSettings()` fields, save without skip-settings (section 3) |
| Specctra round trip | `ExportSpecctraDSN` on a copy, route outside, `ImportSpecctraSES` on another copy; assert footprints and zones unchanged; never overwrite the input (`references/routing.md`) |

## 6. Proof and apply

1. Run on the scratch copy with `--dry-run`, then with `--out`.
2. Prove scope: `<kicad-python> -I scripts/pcb_board_diff.py <before> <after>` must show
   exactly the intended deletes and adds; footprints, zones and drawings unchanged unless
   they were the target. A pcbnew save round trip of an
   unchanged board is byte-identical, so `git diff --stat` on the real file should touch
   only the edited items.
3. DRC on the copy (SKILL.md "Verify"); compare per net with `scripts/drc_compare.py`.
4. Apply to the real board (KiCad still closed; `--in-place`), verify again, commit the script, its input
   JSON, its report and the board together, with a README line.
