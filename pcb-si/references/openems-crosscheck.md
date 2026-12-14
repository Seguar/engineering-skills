# openEMS cross-check of a CST SI study

An independent second solver catches set-up errors that a mesh study cannot. Treat a
cross-check as a study of its own: same blocks, same ports and planes, same
post-processing code, calibrated models, honest difference table.

Effort seen: a working CST import path about 1 h; own openEMS geometry extraction about
2 h; the openEMS port scheme about one day (trapped energy and static charge included);
first trustworthy openEMS block about 3 working hours against about 35 min in CST. Plan
for it.

## 1. Install without installers (Windows simulation server)

From the sources, not re-checked:

- openEMS: the official Windows release asset `openEMS_x64_v0.37.0_msvc.zip` from
  `github.com/thliebig/openEMS-Project/releases`; check its sha256 against the digest the
  GitHub API lists. Unpack to `<root>\openEMS-0.37.0\openEMS` (`openEMS.exe`,
  `CSXCAD.dll`, the Python wheels).
- Python: the NuGet package `python.<ver>.nupkg` (`nuget.org/api/v2/package/python/<ver>`);
  its `tools\` folder is a complete Python (3.13 was used) with no installer and no
  licence dialog. Then `pip install numpy scipy h5py matplotlib`, and the CSXCAD 0.7.0 and
  openEMS 0.37.0 wheels from the release with `--no-index`.
- `CSXCAD_INSTALL_PATH`: set it in every run script, not permanently (no `setx`).
- Keep the downloads in `<root>\dl\`.
- Ask the user before installing anything on a shared machine (house rule).

## 2. Smoke test first

A 20 mm microstrip with two `AddMSLPort` ports, PML_8 / MUR / PEC boundaries,
`SmoothMeshLines`: S21 near 0 dB, line Z near target, and the throughput (Mcell-steps/s)
printed. It proves the install and gives the speed figure for planning.

## 3. Python API used (openEMS 0.37, CSXCAD 0.7)

```python
from CSXCAD import ContinuousStructure
from CSXCAD.CSProperties import CSProperties
from openEMS import openEMS
FDTD = openEMS(NrTS=N, EndCriteria=1e-5)
FDTD.SetGaussExcite(fmax/2, fmax/2)                # DC .. fmax
FDTD.SetBoundaryCond(['PML_8', 'PML_8', 'PEC', 'PEC', 'MUR', 'PML_8'])
CSX = ContinuousStructure(); FDTD.SetCSX(CSX)
g = CSX.GetGrid(); g.SetDeltaUnit(1e-3); g.SetLines('x', xs)
CSX.AddMaterial(name, epsilon=er, kappa=k)        # epsilon may be [ex, ey, ez]
pec = CSX.AddMetal('PEC')
sheet = CSX.AddConductingSheet(name, conductivity=s, thickness=t)
p = CSProperties.fromTypeName('DebyeMaterial', CSX.GetParameterSet(), order=n)
p.SetName(nm); CSX.AddProperty(p); p.SetMaterialProperty(epsilon=einf)
p.SetDispersiveMaterialProperty(k, eps_delta=de, eps_relax=tau)
prop.AddBox(a, b, priority=10); prop.AddLinPoly(pts, 'z', z0, length, priority=10)
prop.AddPolygon(pts, 'z', z, priority=10); prop.AddCylinder(a, b, r, priority=10)
le = CSX.AddLumpedElement(name, ny=2, caps=True, R=r, C=c, L=l, LEtype=0)  # 0 parallel, 1 series
ex = CSX.AddExcitation(name, exc_type=0, exc_val=[0, 0, 1]); ex.SetWeightFunction([...])
pr = CSX.AddProbe(name, p_type=0, weight=w, norm_dir=d)       # 0 voltage, 1 current
CSX.AddDump(name, dump_type=t, frequency=[f], file_type=1, dump_mode=2)  # file_type 1 = HDF5
CSX.Write2XML(path)                                # setup-only check
FDTD.Run(path, cleanup=True, verbose=0, numThreads=4)
port = FDTD.AddMSLPort(1, pec, start, stop, 'x', 'z', excite=-1, FeedShift=..., MeasPlaneShift=..., priority=5)
port.CalcPort(path, f, ref_impedance=50)          # uf_ref, uf_inc, Z_ref
from openEMS.ports import UI_data                  # ui_time, ui_val, ui_f_val
```

The boundary list above is an example order; set it per block.

## 4. Calibrate the models before comparing

| Item | Problem | What worked |
|---|---|---|
| Dielectric | CST uses Djordjevic-Sarkar; plain eps + kappa in openEMS gave 6.4x the loss at 1 GHz | fit a 4-pole Debye (poles fixed at 0.1 / 1 / 10 / 100 GHz) with `scipy.optimize.nnls` on stacked real / imaginary parts, eps'' weighted relatively; eps' within 0.005 and tan d within about 10 % over 0.1-25 GHz |
| Copper loss | a conducting sheet splits current over both faces: 0.53-0.56 x the analytic one-sided loss | PEC prism with sheets of sigma/4 on its faces (1.08-1.10 x, edge effects); inner planes = one sigma/4 sheet on the face toward the signal |
| Roughness | openEMS has no roughness model | read CST's K = Re Zs / Rs(smooth) from its material export; rough variant = sheet sigma / (4 K^2) at one frequency, or report the smooth result with the expected offset |
| Thin mask | the smallest z cell sets the time step | effective medium inside a thicker cell layer: eps_t = a er + (1 - a), eps_z = 1 / (a / er + (1 - a)), a = t_mask / t_layer (about 3x larger time step) |
| Conductor edges | the "thirds rule" (h/3 inside, 2h/3 outside) over-corrected for thin PEC prisms | mesh lines on the copper edges |
| Mesh grading | `SmoothMeshLines` did not grade between close fixed lines | own smoother: fixed lines, zone resolution, geometric grading away from small cells, merge tolerance about 0.02 mm |

Calibrate copper with a parallel-plate line (PMC side walls, PML ends) against the
analytic `alpha_c = Rs / (eta0 D)`, `Rs = sqrt(pi f mu0 / sigma)`; get gamma from voltage
probes along the line with the three-point recurrence `V[k-1] + V[k+1] = c V[k]`.

## 5. Geometry and ports

- Extract the block geometry yourself with pcbnew on the same archive copy
  (`references/blocks-and-geometry.md` section 3): refill zones in memory, union per
  copper layer the listed nets' tracks, arcs, flashed via pads and pads, add the pours,
  intersect with the block rectangle, write outlines and holes, plated holes, mask
  openings, part pads and the port cuts (copper intervals in a thin slab at the port
  plane) to `geom/geom_<commit>.json`. Plot the extracted geometry before meshing.
- Port ("tube port") copied from the CST waveguide port: a PEC plate with the port-frame
  aperture at the CST port plane, the cut cross-section extruded inside a PEC tube into
  the PML, a soft source per line, voltage and current probes at the port plane (current
  = mean of the two loop probes either side). One run per port line; power waves
  `a = (V + z0 I) / (2 sqrt z0)`, `b = (V - z0 I) / (2 sqrt z0)`; `S = B A^-1` per frequency.
  openEMS has no multipin port for arbitrary PCB cross-sections (only MSL, stripline,
  CPW, coax, rectangular waveguide helpers and lumped ports).
- Electric port wall over the board stack only (about +-1.3 mm), air beyond open. A wall
  over the whole face trapped energy between the walls and in the top PML; it never
  reached -50 dB.
- Lumped ports at a via or pad: the port must span only the gap between the signal
  copper and its reference, never a pad of the signal net on the reference layer (or the
  reverse). A port that straddled the via's own pad on the GND layer was shorted and the
  whole run was discarded. Plot the port box over the copper of both layers before running.

## 6. Running

- `run_block.py TAG (exc|all|setup|post) [threads]`: `setup` writes the XML, a setup info
  JSON and the mesh without running (cheap cell count); `post` collects probes and builds
  S; a file `sim/TAG.SKIP` makes queued jobs of that tag exit 0. Exceptions on one line,
  exit 3. Post-processing must be runnable per tag: a killed queue left orphans whose post
  had to be run by hand.
- Parallel job queue: `jobq.py NAME NPROC THREADS TAG[:exc,...] ...` starts one process per
  excitation, logs `logs/NAME__TAG__EXC.txt`, records peak memory and CPU time per job, runs
  post per tag when its last job ends.
- Threads: Debye, sheet and PML updates do not scale (4 threads about as fast as 8, faster
  than 12 or 16). Run many 2-4-thread jobs in parallel; a 16-core server saturated at
  about 120 Mcell-steps/s with 10-12 jobs, and per-job speed halved at 22.
- A scheduled task cannot delete itself while it runs ("Access is denied", or OK but still
  "Ready"): delete it by hand afterwards.
- The simulation server rebooted between sessions once and all jobs were lost: check
  uptime and tasks when resuming.

## 7. Reading probes: two traps

- **Static charge on DC-isolated conductors** (a pin island behind DC blocks, lines into
  the PML): the DC content of the Gaussian source leaves a constant tail, energy never
  decays, and the truncated tail gives a sinc ripple with a null at 1/T_run. Fix when
  reading the probes: add the analytic transform of the constant tail,
  `2 v_end exp(-j w T) / (j w)` with `v_end` = mean of the last 5 % of samples (openEMS
  probe DFT convention: `2 sum v exp(-j w t) dt`).
- Below about 0.5 GHz capped or short runs are unreliable: compute worst-case metrics over
  0.5 GHz to the band edge and say so.

## 8. Convergence

Halving z also splits thin copper (a model change). Refine x and y only and extrapolate.
- A run that stops at a static floor (charge on a floating plane, section 7) is still
  usable when the S-parameters built from the probe data at two times far apart (for
  example 50 min) agree to better than -80 dB for every port: record both snapshots and
  the difference in the report.
- Fine mesh near pins or vias gives the block's internal line a slow-wave artefact
  (impedance a few % low, delay per mm high). It depends on the line direction relative
  to the mesh, so it does not cancel between two blocks whose lines run differently:
  take a delay or phase difference only from a pair meshed the same way at a converged
  density, and check one reference line against the 2D solver.
Expect openEMS impedance 3-5 % low at the default density (staircase mesh) and loss about
17 % low with smooth copper against CST's rough copper (one study, Rq 1 um).

## 9. Comparing and reporting

- CST field data: ASCII export at a shared point file; field agreement = median and 90 %
  quantile of dE (dB) over the shared points per plane and frequency.
- Re-process the CST Touchstone files with the openEMS post code; its CST variant must
  reproduce the CST cascade exactly before you compare.
- Rerun one CST block on an idle server: the S-matrix should match the study run (max |dS|
  about 2e-5 was seen); that also gives clean speed figures.
- Tables: model differences (item | reference tool | cross-check tool | effect) and the
  comparison (item | CST [SIM-CST] | openEMS [SIM-oEMS] | difference | verdict: agrees, or
  differs with cause).
- When the licence server is down CST waits at "Waiting for License": leave the benchmark
  pending with the exact command in the report. Never automate the VPN.
- Where each tool fits (from the comparison): CST on the GPU for routine PCB SI blocks
  with fine features and many runs (conformal mesh, rough copper, Djordjevic-Sarkar,
  multipin ports, EDA import; watch the port base mesh); openEMS for independent
  cross-checks, licence-free batch studies and results others must reproduce, only after
  the calibration above.
- Speed, from the sources: CST on the GPU about 400-540 Mcell-steps/s per run alone; openEMS
  about 30 per job and 120 for the whole CPU. CST peak RAM 2-5 GB per block, openEMS
  0.2-0.8 GB.
- Committing or publishing the cross-check is the user's call.
