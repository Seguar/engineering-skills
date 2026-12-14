# Vendor SPICE models in ADS (spicetoads)

ADS 2027 ships a SPICE-to-ADS netlist translator, `spicetoads`, in
`<ADS>\spice_translator\` (launchers `spicetoads.bat`, `spicetoads.ps1`, `spicetoads.sh`
and the Python package `keysight.ads.spice_translator`). Its header says
"Translated with Power Electronics Netlist Translator". Translation takes under a second.

## Run it

The form that worked, in a remote snippet with `scripts/ads_env.ps1` loaded:

```powershell
$env:PYTHONPATH = "$b\spice_translator"
& "$b\tools\python\python.exe" -m keysight.ads.spice_translator.cli.spicetoads `
    "$w\<model>.lib" "$w\<model>_ads.net" --dialect pspice --log "$w\<model>_translation.log"
```

`Invoke-SpiceToAds IN OUT [pspice|ltspice] [LOG]` in `scripts/ads_env.ps1` wraps exactly this.

- Usage from its own help: `spicetoads input_filename output_filename --dialect {pspice|ltspice} [--log <path>]`.
- Return codes: 0 success, 2 usage or argument error, 3 translation failed.
- Give absolute paths: the module is imported from the install folder, and relative paths
  are easy to get wrong. Without `--log` it writes `spice_translation.log` into the
  working folder.
- The log lists "Input format: pspice", input and output file names and "Translation
  completed". It does not list the problems below; you find them on the smoke run.

## Prepare the input

- Translate the vendor's **original** model file, not a hand-simplified copy made for
  another simulator. Reason: the point of a second simulator is an independent model path.
  Keep the original under `<model>_<vendor>_orig.cir|.lib` next to the translation.
- Rewrite TAB-separated continuation lines (`+IS<TAB>value`) as `NAME=value` before
  translating: the translator mis-read them. Keep the values unchanged.
- Remove a parameter only if the reference simulator ignores it too, so both tools simulate
  the same model, and say so (seen: a vendor `IMAX` that ngspice reported as "unrecognized
  parameter (imax) - ignored"; ADS then uses its own default).
- **The same vendor model on the ngspice side.** A TI TINA / PSpice amplifier model ran in
  ngspice only with `set ngbehavior=ps` in a `.spiceinit` in the working directory; ideal
  `T` lines made its transient about 1000 times slower than `LTRA` lines; and a `CJO` on
  the extra pin ESD diodes stalled the transient, so they run without it.
  Write which of these the reference deck uses next to its result.

## Fixes the output needed

Write them into a copy, `<model>_ads_fix.net`, and list every fix on its first line, so
the next reader sees what differs from the translator's output.

| What you find | Cause | Fix |
|---|---|---|
| The model defines or uses a parameter named `pi` | ADS reserves `pi` | Rename it (for example `pi_v`) in the definition and in every expression; keep the value |
| `Vdc==` in the output | PSpice `V... DC = 0` with blanks around `=` | Set `Vdc=0` |
| A parameter referenced in another case than it is defined (`L=LX1`, `lx1=`) | ADS is case-sensitive | Make the case match |
| hpeesofsim rejects a local parameter line | The line was written with a leading blank at the end of a `define` block | Write it without the blank |
| PSpice `VSWITCH` | Comes out as ADS `spice_vswitch` | Works; keep it unless the reference copy differs on purpose |

Read the translated file once from top to bottom before the first run; the first three
are visible in the text.

## Prove the translated model

1. Smoke the model alone: a DC operating point, or one cell of it (a current source, a
   MOS stage) with a short transient. It must reach its end with a clean log.
2. Compare DC values node by node with the reference simulator on the same circuit.
3. Expect log notes from macromodels: "Resistor ... is shorted", "Inductor ... is
   unusually large" (1/(2 pi) H elements are a common macromodel trick), spare node
   removal (details in `<TopDesignName>_data\spare_removal.txt`). They are normal; an
   error or an ignored parameter is not.
4. Check the pin order of the subcircuit against how the reference copy is wired.
5. State in the report which model was translated, from which vendor file, with which
   fixes; if a model could not be loaded, say so and label the nearest equivalent used.

## Model limits (any simulator)

- **A macro holds only at the supplies it was characterised for.** An amplifier model
  valid at +-15 V diverged at +-7.5 V. Outside that range screen the arm against the
  datasheet (output swing and slew at that supply), label it a datasheet screen, and do
  not book a score from it. A model can also run at a legal supply and still fail at your
  levels: on +6/-2 V one amplifier model stuck at -0.5 V below a ~1.5 V command (input
  common-mode range), and a whole arm's score sat on that. Step the command over every
  level the schedule uses, at each arm's rails, and check that the output follows before
  scoring.
- **Macros leave out protection.** A gate-driver model had no UVLO, so arms below the
  real part's UVLO simulated a driver that would be switched off. Check every arm's
  supplies against the datasheet's operating range, not only the model's.
- **Changed supplies can start a macro latched.** With lowered rails an amplifier model
  settled at t = 0 into a latched operating point (output stuck high; the calibration
  run came out 150-270 % off). Solve the DC point at the known-good supplies and ramp
  the changed ones to their new values inside the warm-up (1-2 ns of a 7 ns warm-up
  was enough), then check the calibration run before scoring.
- **A vendor model that will not run at your edges.** One buffer model stopped with
  "timestep too small" at 100 ps edges in every wiring and option set; its robust options
  ran but ended at -239 V, and it converged only with 500 ps edges and an offset. Stand in
  a behavioural macro with every parameter tagged ASSUMED, compare the two at the slowest
  edge both run (rise 427 against 410 ps, delay within about 100 ps), tag the macro's
  scores ASSUMED, and decide on the part from its datasheet facts too (a unity buffer
  with no disable pin was dropped on those).
- **Parts of a model may not parse.** A PSpice `VSWITCH` power-down comparator did not
  parse in ngspice-46, so the amplifier ran always enabled. Say in the report which pins
  were not simulated and check them against the datasheet.

## Confidentiality

Vendor model files and their translations are licensed material: workstation and server only,
never a public page, hub or artifact, and no model-card content in any picture. Take
models from the vendor's own site only and keep a manifest row per file (URL, SHA-256,
licence terms such as no redistribution); open each file once to check that it is the
part named.
