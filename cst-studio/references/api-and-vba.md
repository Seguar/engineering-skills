# Driving CST from scripts: Python API, VBA history, macros, exports, pictures

All for CST Studio Suite 2026 on Windows. Method names below were used in working scripts
or appear in the installed `cst.interface` help; still check a name you have not used
before (section 7).

## 1. Four ways CST is driven, and which to use

| Way | Use it? | Why |
|---|---|---|
| Python `cst.interface`, `DesignEnvironment.new()` in quiet mode | **Yes, always** | Own process, separate from any solve or user window; `run_solver()` pauses and resumes on licence loss |
| COM from PowerShell (`New-Object -ComObject CSTStudio.Application`) | No (legacy) | Attaches to whichever CST already runs (ambiguous, may be the solving one or someone's own window); abort through it timed out; GUI-mode variants open a window on the screen |
| Batch `"CST DESIGN ENVIRONMENT.exe" -m -r -defaultacc -withgpu=1 <copy>.cst` (`-num-threads=16` for CPU; `-defaultacc` overrides the project's acceleration without touching history) | Short jobs only | Pauses forever on licence loss |
| `cst.results.ProjectFile` | Yes, for reading | No CST process at all; works over plain SSH |

Learning Edition note: CST 2026 Learning Edition is limited to 100k hex cells, 500 faces,
no CAD import, and cannot open full-edition `.cst` files; COM automation works in it.

## 2. Own-process skeleton (CST Python, `-I`)

```python
import os, sys
os.environ['CST_HWACC_ALLOW_UNVERIFIED_HARDWARE'] = '1'   # before CST starts (GPU not on CST's verified list)
import cst.interface as ci
de = ci.DesignEnvironment.new()            # own new CST process
de.set_quiet_mode(True)                    # no dialogs
pid = de.pid()                             # write it to <stem>_cst_pid.txt: the only pid you may kill
try:
    prj = de.open_project(SRC)
    prj.save(COPY, include_results=False)  # signature: save(path='', include_results=True, allow_overwrite=False)
    prj.close()                            # close() = without saving
    prj = de.open_project(COPY)
    assert os.path.normcase(prj.filename()) == os.path.normcase(COPY)
    m = prj.model3d
    m.add_to_history('<caption>', vba)     # executes the VBA and records it; DELETES results
    m.RunScript(r'<work>\macro.bas')       # VBA Sub Main, not recorded in history
    m.run_solver()                         # blocks; RuntimeError on error
    info = m.get_solver_run_info(timeout=60)
    prj.save()
finally:
    try: prj.close()
    finally: de.close()
# if pid is still alive 60 s later: taskkill /PID <pid> /T /F  (your own pid only)
```

- From scratch: `prj = de.new_mws()`, add blocks, `prj.save(path)`.
- Other `Model3D` calls in the installed help: `start_solver()` (asynchronous) with
  `is_solver_running()`, `pause_solver()`, `resume_solver()`, `abort_solver()`,
  `get_tree_items()`, `full_history_rebuild()`, `get_active_solver_name()`. Project:
  `get_messages()`, `folder()`, `Project.get_studio_version(cst_file)`. Environment:
  `DesignEnvironment.connect(pid)`, `connect_to_any()`, `running_design_environments()`,
  `print_command_line_options()`.
- Attaching with `connect(pid)` to a solve you did not start is for read-only queries, and
  aborting it needs the user's OK (an `abort_solver` queued behind a blocking COM
  `Solver.Start` timed out; only a click on Abort in the CST window worked).
- VBA objects are reachable from Python: `m.Plot.ExportImage(...)`,
  `m.SelectTreeItem(...)`.
- A `run_solver()` exception whose only errors are
  `ERROR: Template based post-processing result ...` while Model.log has
  `Solver finished at:` is a post-processing failure of an inherited template, not a
  failed solve. Treat it as a warning, judged by the report.
- `cst.results.ProjectFile(path, allow_interactive=True)` reads results in the same process
  right after `run_solver()` + `prj.save()`. The installed help says interactive mode reads
  a project that is open in CST at the same time, but only what was saved; unsaved changes
  or a running solver give outdated or ill-formed data, and it is slower than
  `allow_interactive=False` (the default).

## 3. VBA history blocks for a model built from scratch

Standard CST objects, used in working build scripts (values are placeholders):

```vb
With Units
  .Geometry "mm"
  .Frequency "GHz"
  .Time "ns"
End With
Solver.FrequencyRange "<fmin>", "<fmax>"
With Background
  .Type "Normal"
End With
With Boundary
  .Xmin "expanded open"     ' likewise Xmax, Ymin, Ymax, Zmin, Zmax
  .Xsymmetry "none"
End With
ChangeSolverType "HF Time Domain"
With Mesh
  .MeshType "PBA"
  .SetCreator "High Frequency"
End With
With MeshSettings
  .SetMeshType "Hex"
  .Set "StepsPerWaveNear", "20"
End With
With Material
  .Reset
  .Name "<substrate>"
  .Epsilon "<er>"
  .TanD "<tand>"
  .TanDFreq "<f>"
  .TanDGiven "True"
  .TanDModel "ConstTanD"
  .Colour "0", "1", "1"
  .Create
End With
Component.New "<comp>"
With Brick
  .Reset
  .Name "<name>"
  .Component "<comp>"
  .Material "<material>"
  .Xrange "<x0>", "<x1>"
  .Yrange "<y0>", "<y1>"
  .Zrange "<z0>", "<z1>"
  .Create
End With
' Cylinder: .OuterRadius .Axis "z" .Zrange .Xcenter .Ycenter
Solid.Insert "<comp>:<a>", "<comp>:<b>"
With DiscretePort
  .Reset
  .PortNumber "<n>"
  .Type "SParameter"
  .Label "<label>"
  .Impedance "50.0"
  .SetP1 "False", "<x>", "<y>", "<z1>"
  .SetP2 "False", "<x>", "<y>", "<z2>"
  .Create
End With
With Monitor
  .Reset
  .Name "farfield (f=<f>)"
  .Domain "Frequency"
  .FieldType "Farfield"
  .MonitorValue "<f>"
  .Create
End With
With Solver
  .Method "Hexahedral"
  .CalculationType "TD-S"
  .StimulationPort "All"
  .StimulationMode "All"
  .SteadyStateLimit "<dB>"
End With
```

Acceleration block (append right before a solve; the last such block in history wins):

```vb
With Solver
  .UseParallelization "True"
  .MaximumNumberOfThreads "16"
  .MaximumNumberOfCPUDevices "1"
  .RemoteCalculation "False"
  .UseDistributedComputing "False"
  .MPIParallelization "False"
  .AutomaticMPI "False"
  .HardwareAcceleration "True"
  .MaximumNumberOfGPUs "1"
End With
```

Stop rule with a record cap (time domain): `SteadyStateLimit` plus
`SteadyStateDurationType "Time"` and `SteadyStateDurationTime` = the cap (used in working
build scripts, but not found in the installed VBA help: probe it first, section 7). CST has no
minimum duration; check it afterwards. Choose the energy limit deep enough for the weakest
quantity you need (`references/numerics-and-reporting.md`).

Build speed: a model with about 580 history entries built so slowly that it hit a 4 h job
timeout. Batch geometry into fewer history blocks.

## 4. RunScript macros

Pattern that worked: write `<name>.bas` = helper subs + `Sub Main`; `Main` opens its own
log (`gFh = FreeFile: Open "<log>" For Output As #gFh` ... `Close #gFh`) and writes
parseable lines; Python calls `m.RunScript(path)` and reads the log back (latin-1).

- Format numbers locale-proof: `Replace(Format(x, "0.000000"), ",", ".")`.
- Validate all inputs before the first `AddToHistory` call inside the macro.
- A destructive macro can refuse to run unless a guard file sits next to the project:
  `If Dir$(GetProjectPath("Project") & "_strip.ini") = "" Then Exit Sub`. That stops it
  from ever running on an original.
- A probe macro that writes `GetProjectPath("Project")` to a text file confirms which
  project is active before anything changes.
- Parameters without a rebuild: `StoreParameter "<name>", "<value>"` then
  `RebuildOnParametricChange False, False`; the next `run_solver()` uses the new values.
- Walk the result tree: `Resulttree.GetFirstChildName(parent)` and
  `GetNextItemName(item)` (recursive) for `1D Results` and `Farfields`.
- Iterate ports: `Port.StartPortNumberIteration`, `Port.GetNextPortNumber` (-1 at the end).

## 5. Exports

Touchstone:

```vb
With TOUCHSTONE
  .Reset
  .FileName "<stem>"
  .Impedance 50
  .FrequencyRange "Full"
  .Renormalize True
  .UseARResults False
  .SetNSamples 1401
  .Write
End With
```

writes `<stem>.s<n>p`.

Far field to ASCII:

```vb
On Error GoTo fail
SelectTreeItem("Farfields\farfield (f=<f>) [<port or label>]")
With FarfieldArray
  .UseArray "FALSE"          ' reset before each export
End With
With FarfieldPlot
  .Reset
  .Plottype "polar"          ' or "3D"
  .Vary "angle1"
  .Theta "0"
  .Phi "<phi>"
  .Step "<deg>"
  .Step2 "<deg>"
  .SetLockSteps "True"
  .SetPlotRangeOnly "False"
  .SetThetaStart "0"
  .SetThetaEnd "180"
  .SetPhiStart "0"
  .SetPhiEnd "360"
  .SetTheta360 "False"
  .SetPlotMode "Directivity"  ' or "Realized Gain"
  .SetScaleLinear "False"
  .DBUnit "0"
  .UseFarfieldApproximation "True"
  .SetCoordinateSystemType "spherical"
  .SetAutomaticCoordinateSystem "False"
  .SetPolarizationType "Linear"
  .Origin "free"
  .Userorigin "0", "0", "0"
  .Plot
End With
With ASCIIExport
  .Reset
  .FileName "<file>"
  .Execute
End With
' then check Dir$("<file>") <> "" and log Err.Description in the fail branch
```

- Count `<project>\Result\farfield*<label>*.ffm` first; 0 = skip.
- A polar export at phi = P gives theta 0..180 at P, then 180..0 at P + 180: map to a
  signed angle.
- Reject any far field with max gain at or below -199 dBi (empty, from an aborted solve).
- Read results from a **copy** of `Result\Storage.sdb` (sqlite, `?mode=ro&immutable=1`),
  never the live file. Per-port active S is stored as `cS<port>(1)<label>`, port signals
  as `i<port>(1)[amp,phase],[fref]`.

Simultaneous excitation (CST 2026): the legacy `Solver.SimultaneousExcitation` is
rejected; use a `CombineResults` excitation list with `ActivateExcitation "Simultaneous"`.
The time-domain solver applies each phase as a time shift phase / (360 x fref), with fref
= the solver's default reference unless set, so wrapped phases are exact only at fref.
Set `Solver.PhaseReferenceFrequency "user", "<band centre>"` and
`CombineResults.SetReferenceFrequency`, use unwrapped phases, and amplitude -1 for
180 degrees. Model.log echoes each port's `Stimulation ... [Amplitude a, Phase shift p
degrees]` and a `Phase Reference Frequency` line; check them.

## 6. Pictures without the screen

Flow of a working picture script (CST Python):

1. Copy only the `.cst` file into a work folder (copy failure: exit, no retry; the source
   may be in use). For a project open in a desktop CST, copy the folder with
   `shutil.ignore_patterns('*.lok')`.
2. Write the guard file, start your own quiet process, open the copy, assert the filename.
3. `m.RunScript(strip_macro)`: delete ports (`Port.Delete "<n>"`) and lumped elements
   (`LumpedElement.Delete "<folder/...:name>"`) via `AddToHistory`, in the copy only. CST
   VBA has no command that hides port symbols or labels.
4. `m.SelectTreeItem('Components'); m.Plot.DrawBox(False); m.Plot.ShowCutPlane(False)`.
5. Per view: `m.Plot.RestoreView('Perspective'|'Front'|'Top'); m.Plot.ZoomToStructure();
   m.Plot.Update(); m.Plot.ExportImage(png, 2400, 1500)`. Section view:
   `m.Plot.CutPlaneNormal('y'); m.Plot.CutPlaneRatio(0.5); m.Plot.ShowCutPlane(True);
   m.Plot.ZoomToRegion(x0, y0, z0, x1, y1, z1)`.
6. `finally`: `prj.close()` (never saved), `de.close()`, wait 3 s, delete the copy.

Facts:
- `Plot.ExportImage` for 3D views, `Plot1D.ExportImage` for 1D plots (BMP).
  `ExportImageToFile` works only via COM, not inside RunScript, and failed on a locked
  screen, leaving CST spinning with a stale `Model.lok`.
- `m.Plot.DrawWorkplane(False)` from Python raises "not a valid state"; add the history
  line `Plot.DrawWorkplane "false"` in the throw-away copy.
- A 3D far field shows the structure only with `FarfieldPlot .ShowStructure "True"`;
  `FarfieldPlot.Reset` and scratch-built projects leave it off. `Plot.RestoreView` does
  not move the far-field camera. A 3D plot right after a polar plot needs a tree
  re-select to render.
- CST does not switch the main view on its own: select the tree item, `FarfieldPlot.Plot`,
  then export.
- Display-only recolour keeps results: RunScript with
  `Material .Name "<m>" / .Colour r, g, b / .ChangeColour` (works on "PEC" too). History
  edits (`Solid.ChangeMaterial`, `Port.Delete`) wipe results: copies only.
- An `ExportImage` render hung while another session's CST solved in the same RDP
  session: no pictures on the server next to a solve.
- Timing seen: stripping a few dozen ports and lumped elements took about a minute.

## 7. Checking an API name before you rely on it

- Python: read the installed help, no CST needed:
  `C:\Program Files\CST Studio Suite 2026\Online Help\Python\source\cst.interface.html`
  (`DesignEnvironment`, `Project`, `Model3D`) and `cst.results.html` (`ProjectFile`,
  `ResultModule`, `get_run_ids(treepath, skip_nonparametric=False)`). Strip the tags with
  `sed 's/<[^>]*>//g'` and grep.
- VBA: an unknown method fails the **whole** macro at compile time, so probe a new method
  in a separate small macro on a throw-away copy first.
- Documented but unverified here: `FDSolver.Type` Auto / Iterative / Direct; "Domain
  decomposition" was not found in the help. The frequency-domain (tetrahedral) path has
  been run this way: mesh only first, then one probe frequency, then the full sweep. Its
  traps (Touchstone resampling, PEC substitution, out-of-core memory) are in
  `references/numerics-and-reporting.md` section 3a.

## 8. More traps

| Symptom | Cause | Fix |
|---|---|---|
| Macro fails to compile after adding an array | A new `Dim` clashed with an existing name | Scan all `Dim`s; compile-test locally before pushing to the server |
| `ExecuteCombine` error | `FarfieldArray.ExecuteCombine` takes 2 arguments in 2026.0 | Try both signatures |
| A 1D curve labelled "dBi" looks linear | CST draws a "dBi" y-label as linear power | Export numbers; convert yourself |
| Array settings ignored in far-field numbers | `FarfieldCalculator` ignores `FarfieldArray`; `ASCIIExport` applies it | Export through `ASCIIExport` |
| `1D Results\S-Parameters\S<p>,<label>` missing | Only excited ports have entries | Excite the port, or read the excited column |
| `Solver().Start()` (COM) returned 0 | 0 = aborted / failed; 1 or True = finished | Check the return value |
| A sqlite copy of `Storage.sdb` cannot be deleted | Connection still open | `con.close()` first |
| Two pictures look identical | The picture is named after a tree item, not after what it shows | Caption every picture |
| COM-started CST stays open idle after exports | The script did not quit it | Ask before closing it |
