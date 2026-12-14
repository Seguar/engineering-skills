# Numerics gates, convergence and honest reporting

Method lessons from time-domain (FIT, hexahedral) studies. The thresholds a project uses
(stop level, record cap, mesh density, acceptance) belong to the project; the checks below
are how to know whether a number can be quoted.

## 1. Before scaling up: a numerics gate on a small model

Run these on a small model of the same physics, each with a stated threshold, PASS or FAIL,
and a proposal when it fails:

| Check | How | Why |
|---|---|---|
| Steady state | a deeper energy limit and a longer record; result within the threshold you stated | a shallow stop truncates weak quantities |
| Boundary distance | one variant with more air above the structure and more PML layers; repeat until a further step no longer moves the result | a boundary that is too close biases results without any warning |
| Mesh | refine (for example lambda/20) and compare | the difference between two meshes is your mesh uncertainty; say it |
| Route check | compute the same quantity two ways (for example a synthesised beam against a direct simultaneous excitation, or reciprocity) | catches set-up and post-processing errors |
| Metal near the boundary | variant with an open boundary instead of a metal floor | see section 3 |

## 2. Stop rules and record caps

- The energy criterion must be deep enough for the weakest quantity you need: a shallow
  stop truncates the weak ringing that a small coupling or a deep notch depends on.
- A solve that stops at the time cap ("stop max") is still a finished solve. Report the
  energy reached at the cap with the result.
- Convergence of a capped run: recompute the result from a shortened record (leave out the
  last 10 %) and from several cuts; quote the change. It grows at band edges where ringing
  has not settled; quote accuracy per band region. Report a per-direction FAIL of this
  check even when the band-worst number moves little.
- Exponential tail extrapolation was not reliable (it failed its backtests badly). Do not
  use it to rescue a short record.

## 3. Modelling artefacts met

| Symptom | Cause | Cure |
|---|---|---|
| Energy rising during a TD solve (unstable) | A PEC object extended into the CPML / open boundary | Keep PEC out of the PML region |
| Late, slow, high-Q tail; results too good or too bad after a geometry change | A very thin air gap (tens of micrometres) between a PEC floor and a metal part rang as a parallel-plate resonator | Open boundary instead of the floor, or close the gap; test suspicious results with a geometry variant |
| Results move noticeably with more air above | Open boundary too close | Boundary-distance variant (section 1) |
| In-band dip missed | Only a few monitor frequencies sampled | Sweep all monitor frequencies, or use the continuous band from S-parameters |
| Phase-offset simultaneous excitation behaves as a time delay away from one frequency | Simultaneous-excitation phases are time shifts referred to a reference frequency | Set the reference frequency deliberately (`references/api-and-vba.md` section 5) and say so when quoting results away from it |

## 3a. Frequency-domain (tetrahedral) solver: lessons from a PCB study

Met on a multi-hour PCB block study; each one cost a full solve to find.

| Symptom | Cause | Cure |
|---|---|---|
| Time-domain block ends at the pulse record cap without reaching the energy level | Long, low-loss board cut-out rings for a long time | Do not call it converged. Try the tetrahedral frequency-domain solver at one probe frequency first |
| Energy falls slowly (about 3 dB per ns) and stalls near -35 dB at the cap, although the in-band response settled long ago | Low-ohm L/R loops through lumped parts (decoupling capacitors as R + L), fed by the DC content of a pulse that starts at DC; a large series capacitor (1 nF) gives a 100 ns time constant on its own | Start the excitation band above DC (0.1 GHz reached -50 dB); model capacitors of 100 pF and more as R + L only |
| Exported Touchstone file is not passive (max singular value > 1) although the fields look fine | CST's dense Touchstone export resamples the S-parameters; the native S arrays were passive at every point | Read the native complex S arrays from the result tree and write the Touchstone file yourself (same port order, no resampling, no passivity enforcement). Check the max singular value of every matrix |
| Hexahedral frequency-domain solve prints that lossy metal is replaced by PEC | That solver does not keep the metal loss | Use the tetrahedral frequency-domain solver for lossy lines |
| Warning that dispersive materials touch the open boundary | The board stack reaches the open faces | Add an air layer on the open faces |
| Port reference impedance of the transient base mesh differs from the 2D reference by > 5 % | Port face too coarse at the base mesh | Fix the port / base mesh (for example a short extra feed face) before accepting any block |
| First iterative solve runs for many minutes with no finished matrix | Auto picked the iterative solver; slow conditioning | Force the direct solver if the matrix fits in RAM |
| Adaptive mesh passes take ~20 min each and memory commit exceeds physical RAM | Out-of-core direct solve at the top frequency | Lower the top adaptation frequency, try mixed-order tetrahedra (`FDSolver.MixedOrderTet True`), or cut the block smaller |
| Mesh delta does not fall towards the target after many passes | Edge ports on a dense BGA area | Discrete face ports between pad chords; test convergence on one block before queueing the rest |
| Both mesh checks pass, yet the native S is not passive (max singular value slightly > 1) at the lowest frequencies | Low-frequency inaccuracy of the frequency-domain solve | Check passivity over the whole band, not only at the adaptation frequencies; try low-frequency stabilisation (`LowFrequencyStabilization True`) and reject the block until it passes |
| A reopened, already meshed project rebuilds a much smaller mesh after a solver setting changed | The solver setting went in through `add_to_history`, which invalidates the stored mesh | Set solver controls with `RunScript` (outside the history). Print the checkpoint, retained and solve mesh counts and stop if they differ |
| `prj.save()` fails during a run | CST refuses to save while its solver is active | Save after `run_solver()` returns and before `close()`, also on the exception path, so an aborted run still keeps its mesh and partial results |
| The float direct solver setting has no effect | It applies only when the accuracy target is looser than 1e-6 | Set the target accordingly, and check a few points against a double-precision solve on the same frozen mesh before trusting it |
| The broadband sweep takes far more samples than expected | The sample-count setting is not a cap when the automatic interval is left open | Bound the sweep explicitly; do not assume a sample count limits it |
| Adaptive-history S values disagree with the exported S | Stored adaptive curves use another normalisation than the fixed 50 ohm native S | Compare like with like; never mix the two in one table |

Gate order that worked: reference lines (mesh converged, native S passive, impedance within
a few % of a 2D solver) before any production block; one block to convergence before the
rest. Keep the rejected attempts and say why each was rejected.

## 4. Comparisons

- Compare runs only on the same evaluation grid. Values stored from older runs on a
  different grid exaggerated a difference. Re-synthesise both sides from raw
  results.
- Name confounded comparisons: when two things changed, say so wherever the difference is
  quoted. State modelling assumptions explicitly ("our assumption").
- Never present a section or reduced model as the full structure. State the extrapolation
  method and its range.
- Before quoting a number that leaves the session, recompute it independently from a second
  data source (for example the exported file and the stored results). In past studies the
  numbers were almost never wrong; scope and wording were.
- Label each number by origin, for example [SIM], [CALC], [ASSUMED], when the project asks
  for it.

## 5. Report

- Order (house rule): what is tested, how, results, conclusions, ways to resolve. TL;DR
  first, say what is not proven, pictures over text, explain each graph. Full rule:
  `engineering-project`.
- With every number: the set-up (model, mesh, boundary, excitation, stop rule), the
  convergence caveat, and the source file.
- Caption every picture with what it shows (single element or array, which port, which
  frequency).
- Scale verification to urgency. Reuse existing results when they answer the question.

## 6. Documents and sharing

- Never edit a colleague's original document. Build the report on a copy, check the
  original's hash after every build, and close the copy in Word before a rebuild
  (`os.replace` fails on an open file).
- Word reports were built from raw OOXML (python-docx was not installed); insert pictures as
  real drawings. Check the layout with `scripts/render_docx_pages.ps1` (private hidden Word
  instance; it stops only the Word process it started).
- Drafts to colleagues or customers are written, never sent by the agent.
- Share models as model-only copies without results plus a README (house rule: the best
  practice for sharing projects).
- Publishing results on a public page: follow the project's own skill or map. Never put
  machine names, addresses, local paths, licence or VPN words on a public page.
