# CST set-up for PCB SI blocks (by script)

Everything here is driven from CST's own Python, headless, in its own Design Environment
process. How to start that process on the simulation server (interactive scheduled task,
licence, queues, stopping, cleaning up) is `cst-studio`; follow it. CST version in the sources:
2026 (SP5, "2026.05"). Local documentation: `<CST>\Online Help\Python\source\cst.eda.html`,
`cst.interface.html`, `cst.results.html`, and the VBA pages under
`<CST>\Online Help\mergedProjects\VBA_3D\` (port object:
`special_vbaports\special_vbaports_port_object.htm`). Search them with `Select-String`.

Dimensions, cell sizes, bands and caps below are the values one study used. Treat them as
starting examples for your own stack and band, not as rules.

## 1. Session and macro runner

```python
import os, sys
CST = r"C:\Program Files\CST Studio Suite 2026"           # <CST>: your install folder
sys.path.insert(0, os.path.join(CST, "AMD64", "python_cst_libraries"))
os.environ["CST_HWACC_ALLOW_UNVERIFIED_HARDWARE"] = "1"     # before new()
import cst.interface
de = cst.interface.DesignEnvironment.new(); de.set_quiet_mode(True)
prj = de.new_mws(); m = prj.model3d
m.add_to_history("title", vba_text)       # every model change is a history step
prj.save(path); m.run_solver(); prj.close(); de.close()
```

- Run it as `"<CST>\Python\python.exe" -I <work>\scripts\run_stages.py <stages>` with
  `<CST>\AMD64` on `PATH` (the run `.cmd` sets both and appends stdout and stderr to its own
  console log).
- Queries that need a return value: write a `.bas` with `Sub Main` and a `LogLine` helper
  that writes to a file, run it with `m.RunScript(path)`, read the file (latin-1). Put the
  temp folder per process id (`de.pid()`), so two queues can run at once.
- A history edit on a solved project deletes its results. Never add history to a project
  you only want to read; make a new tag.

## 2. EDA import (IPC-2581 to 3D)

```python
from cst.eda.pcb_api import PCB, import_pcb
import cst.eda.pcb_api as pa
PCB.convert_from(xml, cad_type="ipc2581", ldb_file=ldb, log_file=log)   # once per export
pcb = PCB(ldb)
# probe: pcb.length_unit, pcb.stackup.layers (name, layer_type, elevation, thickness,
#        is_conductor, etch_factor, surface_rms_*), pcb.materials, pcb.nets
ss = pcb.simulation_settings
ss.select_all_nets(False); ss.select_nets(nets, True); ss.restrict_to_selected_nets = True
ss.select_rectangular_area(x1, x2, -y2, -y1); ss.restrict_to_selected_area = True   # KiCad y flipped
ss.extend_dielectric_selection_area = False
ss.enable_conformal_soldermasks = True
ss.conformal_soldermask_net_types = pa.ConformalSoldermaskNetTypes.ALL
ss.consider_soldermask_cutouts = True
ss.enable_etch_factors = False
ss.enable_surface_roughness = True
ss.drill_simulation_model = pa.DrillSimulationModel.SIMPLE   # plated holes as solid copper
ss.drill_unplated_holes = True
ss.enable_lumped_elements = False; ss.enable_3d_components = False
hook(pcb)                                   # optional layout what-if
import_pcb(pcb, prj, ldb_name="pcb.ldb")    # no dialog
print(ss.report_items)                      # importer messages: read them
```

- `cad_type` also accepts `odbpp` and others; do not use ODB++ from KiCad (unit trap).
- Materials on the import side: `pcb.create_dielectric_material(name)` with `.epsilon`,
  `.tan_delta`, `.tan_delta_frequency`; `pcb.stackup.layer(name).material = M`;
  `pcb.material('COPPER').sigma`.
- Drill model options: SIMPLE, EFFECTIVE, DETAILED (documented). SIMPLE was used.
- After the import every dielectric is er 4.3. Dump the solids with a macro
  (`Solid.GetNumberOfShapes`, `GetNameOfShapeFromIndex`, `GetLooseBoundingBoxOfShape`,
  `GetMaterialNameForShape`), map each body to a stack material by layer and z, and apply
  all of it with `Solid.ChangeMaterial name, material` in **one** history step. Save the
  list as `<tag>_solids.txt`.
- `update_pcb(...)` updates an existing import (documented; not used in the sources).

## 3. Materials (VBA)

- Dielectric: `Material` type Normal with `TanD`, `ConstTanD`,
  `SetConstTanDStrategyEps "DjordjevicSarkar"` and `DjordjevicSarkarUpperFreqEps`; give
  er and tan d at a stated frequency. Values from the fab's stackup, else [ASSUMED].
- Copper: "Lossy metal" with `Sigma` and `LossyMetalSIRoughness` (Rq). Roughness is
  [ASSUMED] unless the fab states it.

## 4. Ports

| Port | VBA | Notes |
|---|---|---|
| single line | `Port` waveguide, `.Coordinates "Free"`, `.Orientation`, `.Shield "PEC"` | frame at the via fence or inside the pour (about +-0.9 to 1.0 mm); a frame twice as wide gave a fake Z rise at the top of the band (quarter-wave pour-to-plane resonance in the port plane) |
| coupled pair | one multipin waveguide port, `.SingleEnded True`, 2 modes; `.AddPotentialNumerically 1, "Positive", u, v` for P, mode set 2 for N | frame = pair centre +-1.0 mm (0.75 where space is short); z from the reference plane to about 1.2 mm above the line (outer layer) |
| launch at pads | `DiscretePort`, S-parameter, 50 ohm, from the pad copper bottom to the plane top | one per pad |
| coax stub | waveguide port on the domain face (zmin / zmax) | that face electric |
| lumped part | `LumpedElement` RLCSerial / RLCParallel, `SetP1` / `SetP2` on pad points | not a port |
| part left as a port (cap or resistor S-parameters cascaded later) | discrete **face** port across the inner pad edges | not an edge port from pad centre to pad centre |

- **An edge port across a part's pads is a wire.** A discrete edge port drawn pad centre
  to pad centre (about 1 mm on an 0402) adds about 0.8 nH per leg, and the part's own ESL
  is then added on top in the cascade. On a lane with series AC caps this gave a false
  TDR peak of about +40 ohm and about 6 dB worse Sdd11 at 4 GHz: a FAIL that the board did
  not have. Use face ports across the inner pad edges, or fit and de-embed the wire L,
  and prove the cure on one block before you call the board bad.

- A connector centre pad with a via in it: the port cannot run straight down to the
  plane. Run it from the centre pad sideways to the connector's ground strip beside it.

- `AddPotentialNumerically(modeset, "Positive"|"Negative", u, v)`: u, v lie in the port
  plane; the help does not state their order. Found by test: x-normal port (y, z),
  z-normal (x, y), y-normal **(z, x)** (cyclic); (x, z) for a y-normal port fails.
- `SingleEnded`: one mode set per inner conductor; the outermost conductor stays ground.
  The help says all ports must then be single-ended in this way, and the solver
  renormalises to a fixed impedance.
- **Broadband port modes off** (`FullDeembedding False`, `WaveguidePortBroadband False`).
  On a pair they gave a collapsed Z at the lowest frequency and a non-reciprocal S-matrix
  (|S| > 1) in a mid band. Single-frequency QTEM modes are enough when the port Z is flat
  over the band (check it in the port info export).
- Single-ended multipin ports: CST solves **all** port modes even if you ask for one
  (`Model.log`: "single-ended ports require all excitations with the standard port mode
  solver"), so run time scales with the number of modes. Field monitors then show port
  eigenmodes (1(1) even, 1(2) odd); the differential field is the odd mode.

## 5. Boundaries

- Port faces **electric**, the other faces **open** with about 1.5 mm air (`Background`
  `XminSpace` ...). Reason: waveguide ports on open faces ran about 50x slower on the GPU
  (host synchronisation), and a CPU run with open port faces stalled. On a 10 mm reference
  line the change made no difference; on a cut-out the wall also shorts the inner planes,
  so prove it with a `_long` variant (rule 7 of the skill).
- Keep GPU acceleration for electric-port-face runs; the driver set `gpu = (port faces
  electric)` and ran open-face variants on the CPU.

## 6. Mesh

- Hexahedral PBA mesh. One density knob `d`: max cell near the model = base / d (base
  0.10 mm; 0.15 mm for large output blocks), far max step likewise, cells per wavelength
  = 25 d. Settings: `Mesh` / `MeshSettings` with `StepsPerWaveNear/Far`, `MaxStepNear/Far`
  + `UseMaxStepAbsolute`, `RatioLimitGeometry`, `AutomeshRefineAtPecLines`.
- The time-domain transient runs on the **base mesh**, not the adaptive port mesh. Port
  impedance is computed on the refined port mesh, so the two disagree on a coarse mesh.
  Imported coupled pairs need d >= 1.5 (rule 6 of the skill).
- Cell count before solving: macro `Mesh.Update` then `Mesh.GetNumberOfMeshCells`.

## 7. Solver

- Time domain (`Solver`, TD-S), DC to about 25 % above the reported band (for example
  simulate to 25 GHz, report to 20 GHz). Steady-state limit -50 dB with a pulse-count cap (20 was used).
  Resonant blocks hit the cap: state the achieved level and the ripple it causes.
- A cut-out with decoupling capacitors (lumped R + L) starts the band at 0.1 GHz, not
  DC: with a DC start the energy fell 3 dB per ns and stopped at -35 dB at the cap; from
  0.1 GHz every excitation reached -50 dB.
- The time step of a dense cut-out comes from the board geometry at the chosen mesh,
  not from the lumped parts or the mesh ratio (about 8e-6 ns, 700 k steps for 20 pulses,
  about 54 min per excitation on one GPU). Budget per excitation. Exciting one port
  gives one column: no Touchstone file and no passivity check, so keep the column in a
  native JSON and say so.
- `CalculateModesOnly True` for a modes-only run (cheap port-Z check of a pair).
- `HardwareAcceleration True` for the GPU.

## 8. Exports

- Touchstone, renormalised:
  `With TOUCHSTONE .Reset .FileName stem .Impedance 50 .FrequencyRange "Full" .Renormalize True .UseARResults False .SetNSamples n .Write End With`
  writes `stem.sNp`. The header comments `! Touchstone port n = CST MWS port k ... mode m`
  give the port order; parse them (bundled `scripts/si_post.py ports`).
- Any result tree item: walk `Resulttree.GetFirstChildName` / `GetNextItemName`, then
  `SelectTreeItem(item)` and `With ASCIIExport .Reset .FileName fn .Execute End With`
  (port line impedance and eps_eff per mode, field values at points).
- `Model.log` keys to keep in `<tag>_solve_info.json`: `Number of mesh cells`, `Simulated
  number of time steps`, `Total solver time`, `hardware type`, `Steady state accuracy
  limit`, `Achieved steady state`, `Smallest mesh step`, `Time step width`.
- Port impedance per mode: `Pass (\d+) successfully` counts adaptive port passes; rows
  `^\s*(\d+)\s+(\d+)\s+QTEM\s+(\S+)\s+\S+\s+(\S+)` give port, mode and the line Z; keep
  the last value per port and mode (bundled `scripts/si_post.py portz`).
- Screenshots by script: `m.SelectTreeItem('Components')`, `m.Plot.RestoreView(view)`,
  `m.Plot.ZoomToStructure()`, `m.Plot.Update()`, `m.Plot.ExportImage(png, w, h)`; wrap it
  in try, it may fail unattended. Clean model pictures: `cst-studio`.

## 9. The driver pattern

- One script, stage names in, everything else derived:
  `<block>[_d<density>][_modes][_long][_open][_el][_cpu][fix]` -> tag -> project
  `<work>/cst/<tag>.cst` + `results/<block>/<tag>*`.
  - `probe_ipc` (convert + dump; once per export), `imp_test` (a tiny import smoke test).
  - `_modes` = port modes only; `_long` = feeds 3 mm longer each side; `_el` / `_open` =
    port-face walls; `_cpu` = no GPU; `fix` = a layout what-if hook.
- `fresh(tag)` deletes the same-tag project before a rebuild: hence a new tag per run.
- Log `--- stage X` (start) and `--- stage X exit N (M.m min)` lines; exit 0 ok, 2 unknown
  stage, 3 exception (traceback in the log). Watchers key on these lines.
- Per run write: `<tag>.sNp`, `<tag>_solve_info.json`, `<tag>_portinfo/`,
  `<tag>_solids.txt`, `<tag>_persp.png` / `_view<i>.png`.
- A second queue in parallel needs its own task name, run `.cmd` and console log. Two
  runs sharing the GPU each run at roughly half speed or worse; small blocks do not fill
  the GPU.

## 10. Server-side helpers that worked (bash on the workstation)

- One driver script with subcommands: `push` (create the remote folder, copy scripts),
  `pushboard` (copy the export), `launch` (create + run an interactive scheduled task),
  `log` / `console` (tail), `ps` (CST, solver and python processes), `fetch` (tar on the
  server, copy, untar, delete the local tarball). Add `deltask` and delete the remote
  tarball too: the original left both behind.
- PowerShell over SSH: `printf '%s' "$S" | iconv -f UTF-8 -t UTF-16LE | base64 -w0`, then
  `powershell -NoProfile -EncodedCommand <b64>`; drop the CLIXML noise lines (`#< CLIXML`,
  `<Objs Version`, `<S S=`, `</Objs>`) from the output.
- SSH options that made failures fast: `-o IdentitiesOnly=yes -o BatchMode=yes
  -o ConnectTimeout=15 -o LogLevel=ERROR` with the dedicated key your setup notes name
  (the `sim-server` alias).
- A waiter: poll the run log every 2 minutes (cap the polls) for the stage's exit line
  after its last start line.

Run times seen on the GPU: 5 to 90 minutes per block; peak RAM 2 to 5 GB per block run
(from the sources, not re-checked).
