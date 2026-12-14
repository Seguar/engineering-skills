# Write-up rules (reports, reviews, PDFs)

## The rule

House rule: say clearly and shortly what you tested, how, what the results are, what
they mean (conclusions) and the ways to resolve.

It holds for a chat answer, a markdown write-up, a PDF, a review. Why: numbers without
the setup, or findings without the options to fix them, send the reader back to ask for
both.

## Template

```
TL;DR: <two or three lines: the verdict and the one thing to decide>

## <Topic 1>
| | |
|---|---|
| Test | what was checked, against which criterion |
| How | tool, model or setup, inputs, what was simplified |
| Results | the numbers, each with its evidence label; the figure |
| Conclusions | what the results mean; what is NOT proven |
| Ways to resolve | the options, each with its cost or consequence; the choice stays open |

## <Topic 2> ...

## Not proven / open
## Sources (files, commits, run ids)
```

Review rules that stay in force:

- **A TL;DR first.**
- **Say plainly what is not proven.** A simulated circuit is not working hardware; a
  datasheet headline is not a measured value.
- **Pictures over text.** One figure that shows the result beats a paragraph.
- **Explain what each graph shows:** axes, what to look at, what good looks like.
- Short sentences, tables over prose.
- **Setup figures.** Draw every instrument, cable and the shared 10 MHz reference chain
  (its own dashed line with a legend). Ask about the wiring rather than inferring it
  from a measurement log. Use vendor product photos for catalogue instruments and your
  own photos for the device under test. Record each image's source URL in a list next to the
  figure source and put a credit line under the figures. Say that stock photos show
  demo screen content, not your settings.
- **Signal-path figures.** For one channel of a path use the stage-report style: the
  chain schematic with numbered probe points, a strip of the stimulus, and one waveform
  panel per probe with the expected level dashed and a reference case in grey. A plain
  cell schematic drawn with a schematic library was dropped in its favour.
- **Board datasheet.** A measured-characteristics datasheet for a board reads like a
  chip datasheet: a functional block diagram up front, then a connector-configuration
  page (top-view outline and connector table). Mark each label measured or from the
  datasheet/schematic, and mark the rest unverified. Where the evidence and the brief
  disagree, follow the evidence and say so.
- **Short spec before fab.** Two pages: a block diagram of the card and what it plugs
  into, one colour per signal domain; the characteristics table with a source tag on every
  value; one schematic per channel type; the open items. The first line says nothing is
  measured yet. Name the node of every level (converter pin, amplifier output, the line
  into its load) and mark input-side levels "not an output level": a host-pin DC range
  was read as the card's output level.
- Ways to resolve are options, not decisions. Decisions on parts, money and scope are the
  user's (house rule).
- **Show which element limits.** When a chain misses a target, rerun it with one element
  at a time replaced by an ideal version and put the results in one table. It names the
  limit instead of arguing for it. When the ideal version scores like the real parts, the
  limit sits outside the chain (the schedule or the target itself): try headroom there
  before replacing parts.
- **Compare against a control run the same way.** A delta against archived scores taken
  with another schedule, training set or chain mixes the change under test with
  everything else. Run the control under the same conditions, or label the delta as
  mixed. When the control did not get the candidate's freedom (a refit, a new schedule),
  the claim is "not worse", not "better". The same holds between two candidates: put both
  through the same calibration or firmware flow, or part of the gap is calibration, not
  hardware.
- **Give the worst case next to an average.** An RMS over many steps hides large single
  misses: a single-digit RMS score can hold single-step errors of tens of percent. Quote
  the worst case and where it happens.
- **Expected next to measured** (house rule). A results table gets an Expected
  column with its source tag (DATASHEET, CALCULATED, an earlier MEASURED run, a stated
  assumption) and a Verdict column; a large gap is a finding, not a footnote. Work the
  expectation out before the run where you can, so the run tests it: an edge from the
  cascade of the instrument, cable and path, or from the measured channel magnitude (one
  computed 112 ps against 113 ps measured, which proved the path set the edge); noise
  after N averages as sigma/sqrt(N). A figure draws the expectation as a dashed line
  under the solid result.
- **Put the reference through the same model as the result.** A transient simulation books
  the energy of every switching edge; a static calculation does not. A hardware row from a
  transient run can then score closer to the target than an "ideal" row calculated
  statically. Simulate the ideal case too and quote the hardware against it; a device that
  beats its own ideal points at two different models.
- **Check the seams of a windowed run.** A long transient cut into short windows starts
  each window from its own initial state, so the first steps of each window can read far
  too high. Run a second pass with the windows shifted and keep only the settled steps of
  each window.
- **Integrate the signed current for mean-current limits.** A charge metric built as the
  integral of max(i, 0) counts only the charging half of a displacement current and
  overstates the mean. Electromigration and supply limits follow the signed mean.
- **Size a mechanism before you name it.** Put a number next to each proposed cause (for
  junction charging, 1/2 C dV^2 with the device's documented capacitance) and drop a cause
  that explains only a few percent of the effect.
- **Re-check a cure from a reduced deck on the full load.** A deck that stands in for the
  neighbours (injected currents, a fitted equivalent) can drop the mechanism under test. A
  timing cure can pass while the unloaded neighbours carry no stored charge and fail once
  they are added. Add an aggregate block that carries the neighbours' charge and loading
  before you quote a cure.
- **Check the inputs a run actually read against the hard limits.** A new script that
  re-creates inputs (schedules, stimuli, sweep tables) must repeat every constraint step
  of the generator it replaces. One export script skipped a current-limit scaling step, so
  a whole series of scores sat on inputs over the device's limit. Run the limit check on
  the files the simulator read, and mark the earlier scores as on non-legal inputs until
  they are re-run.
- **Hold a hard limit inside the fit, with a margin, and quote each score with its peak.**
  An unconstrained fit can score far better than the same arm held to the cap, by breaking
  the cap. Trained to the limit itself, a fit can still break it on held-out data
  (transitions the training window lacked); train to a margin below it. Check the peak on
  held-out data, not on the training window, and mark earlier unconstrained scores as
  optimistic. When the breaking event lies outside the training window, add a penalty
  window over it.
- **A fit with parameters at their bounds is overfit until shown otherwise.** A retrain that
  drives parameters to their limits can score well on its training window and several
  times worse on unseen data. Box each trained parameter to its warm start plus or minus a
  few steps of its Jacobian scale and rerun. Write the rule that picks the quoted run
  before reading the results.
- **A failing verdict after a timing change may be the deck's.** When a cure moves one
  edge, every source tied to that event must move with it. A deck that moves only one edge
  while coupled sources keep the old schedule can fail a cure that works. Before you act
  on such a verdict, check the deck moves the coupled sources too (one shared helper), and
  reproduce a second team's numbers with the fixed deck.
- **Check that a fit has converged.** Continue it from its best point with a fresh search
  and restart it from its start point. If either moves the score by more than the repeat
  spread, quote the score as an upper bound.
- **Differences below the tool agreement are a tie.** When a second simulator agrees within
  some margin, arms that differ by less than about twice that margin are not ranked. Say
  "no measurable difference". The same holds for the repeat spread of a trained result.
- **Look at the waveform before quoting an edge time.** A 10-90 % time jumps when ringing
  sits near the 10 % or 90 % level; one review reported the fastest trace as the slowest.
  Compare edges normalised alike, or give the share of the swing reached at fixed times
  after the edge and the time to settle within 5 %. Sample a waveform table finer than the
  fastest ringing: a 0.25 ns grid turned a 0.32 ns ringing into a false 1.5 ns period.
  Ringing that averages out over the scoring window matters for peak and reverse stress,
  not for the averaged score; say which one a fix improves.
- **A new device model: check the limits, then re-baseline.** When a designer's simulation
  replaces an analytic model, check the old drive levels against the new limits first.
  Give the new source its own tag, list every result built on the old model as invalid in
  one machine-readable file (keep the files), and re-baseline the variant the designer
  expects to work first.
- **Adapt the method before judging the device.** A drive tuned on the old model and
  re-scored on the new one scores the drive, not the device. Split the error into its
  causes and retrain the tuning before calling a verdict. When the new model also shrinks
  the score's reference, quote the errors on the old divisor too: most of a jump can be
  the divisor.
- **A share quoted at one operating point is not a constant.** Compute a loss share from
  the model at each operating point instead of carrying one factor through. The same holds
  for a correction factor measured on one schedule and applied to another: the result
  stays open until it is re-simulated on the case it corrects.
- **Give the break-even of an assumption that decides the verdict.** Report the value of
  the assumed parameter at which the verdict flips, and ask whoever can measure or
  simulate it.

## Evidence labels

A project review put one label on every number. Use them, or the project's own set:

| Label | Meaning |
|---|---|
| CONFIRMED | measured or checked by you in this work |
| DOCUMENT-REPORTED | stated in a project or customer document |
| CALCULATED | computed by you; give the formula or script |
| SIMULATED | from a simulation; give the tool and the run |
| DATASHEET | from a vendor datasheet; give the document and page |
| ASSUMED | an assumption; say why it is reasonable |
| UNKNOWN | not known; say what would settle it |

Never claim a part meets a requirement from its headline figures only: check the
conditions under which the figure holds.

## Delegated numbers

A delegate's or another session's number is a claim. Check it against the primary source
(the downloaded PDF, the result file) before it goes into a write-up, and label it.

## PDF and file mechanics

- On Windows, a PDF open in a viewer is locked; overwriting it fails. Write a new name
  (`<name>_<date>.pdf`) and say so, instead of asking the user to close the viewer.
- After a converter returns, wait until the file exists, then check the page count and
  look at each page (render pages to images and read them). A PDF nobody looked at is not
  done.
- On Windows, sessions converted HTML to PDF with headless Microsoft Edge. The exact
  command line was not recorded; check the options yourself before use (not verified).
  On Linux: `environment.md`, section 5. The `pdf` skill, where installed, is the
  companion for PDF work.
- Keep figures as files next to the write-up and reference them, so the markdown and the
  PDF show the same pictures.
