# Cross-checking a circuit in a second simulator

Purpose: show that a result does not depend on one simulator's models or numerics. The
usual pair is ngspice (workstation) as the reference and ADS (simulation server) as the
independent tool. Same circuit, independent simulator.

## Method

1. **Capture the exact netlist.** Replace the reference script's run function with a
   catcher that raises with the netlist text, so nothing is simulated and you get exactly
   what the reference simulated. Save it as `<name>.ngspice.cir` next to `<name>.net`.
2. **Translate line by line** with a `translate()` function (table in `netlist-syntax.md`).
   Raise on any unknown line. Offer a `--net-only` switch that writes the netlist for
   inspection without running.
3. **Models:** linear and ideal parts are copied; vendor parts use the vendor's original
   model through spicetoads (`vendor-models.md`), not the simplified copy the reference
   used. Say exactly which model was translated and how.
4. **Same numerics where you can:** `MaxTimeStep` = the SPICE `tstep`; `Temp=27 Tnom=27`;
   the same stimulus. Note where the defaults differ (ADS trapezoidal by default; the
   reference may use Gear).
5. **Same evaluation code.** Copy the metric formulas unchanged and feed both tools'
   arrays through them, so the evaluation cannot differ. Keep the reference simulator's
   code path out of the ADS evaluation.
6. **Guard against silent short runs in both tools.** ADS: `reached_end` and the log check.
   ngspice: a guard that compares the last time point with tstop; ngspice can stop short
   without an error (seen: `method=trap` stopping at the same early time on every run).
7. **Write the agreement rule before the table**, for example: "CONFIRMED if the
   difference is <= <x> % of the reference value or <= <abs tol>; DIFFERS otherwise."
   Then fill the table. Every DIFFERS row gets a cause section.

## Finding the cause of a difference

Change one thing at a time, in both tools, and log each change as a row of a table
"Change (same input in both tools) | ADS | reference | difference".

| Suspect | Test | What it showed before |
|---|---|---|
| Threshold metric (settle to x %) | Report the metric at several thresholds around x | A peak sitting at the threshold makes the metric jump; not a real difference |
| Ideal line model | Replace every ideal line with an n-section LC ladder of the same Z0 and delay in both tools: `Ls = Z0*td/n`, `Cs = td/(Z0*n)`, `Cs/2` at each end of each section, n = 10-20 | A lossless SPICE `T` line with no DC current drifted tens of mV over tens of ns; `TLIN4` held DC. With the ladder both tools agreed |
| Hidden node capacitance | Remove `.options cshunt=...` in ngspice | `cshunt` puts a small capacitor on every node and damps ringing |
| Integration method | Run ADS with the same method as the reference (`IntegMethod`; probe first) | Gear damps an LC tank; trapezoidal keeps it |
| Initial condition / DC point | Compare the operating point node by node (`.op` vs the first ADS point) | Exposed the line-model drift above |
| Floating nodes | Look for "topology corrected" in the ADS log | ADS adds DC paths silently |
| Time step | Halve `MaxTimeStep` in both | Separates numerics from model differences |
| `uic` start | Drop `uic` (or set `.ic` on every node) and start from a DC operating point | `.tran ... uic` with uninitialised nodes (an LC ladder, a filter) gave nonsense start-up peaks |
| Averages from the raw vectors | Weight each sample by its time step (`np.trapz(v, t) / (t[-1] - t[0])`), never a plain mean | Transient steps are non-uniform: a plain mean over-weights the fine-stepped edges |

An "aligned" run (same line model, no `cshunt`, same integration method) that agrees
closely is the strongest evidence that the remaining difference is understood.

## Report

Follow the house report order (`engineering-project`): what is tested, how, results,
conclusions, ways to resolve; a TL;DR first; say what is not proven.

- Name the tools and versions, the server folder, which model went through which path.
- The agreement rule, then the table (quantity, reference, ADS, difference, verdict).
- One cause section per DIFFERS row, with the change table.
- State the run guards ("all N ADS runs reached their end time").
- Figures are **plots** (matplotlib from the arrays). Never call them screenshots; real
  ADS window captures exist only from a permitted GUI session (`gui-evidence.md`).
- Vendor-derived files stay off public pages, hubs and artifacts; list them as
  "workstation and server only".

## Running many cases

- One job list (JSON), one result JSON per stage, keyed by job; a batch skips finished
  jobs and can be restarted.
- Earlier batches ran at most two ADS processes on the server at once and at most about
  four local ngspice processes on the workstation; keep to that unless the project map says
  otherwise, and queue behind anyone else's job (SKILL.md, "Share the server").
- After an SSH drop resume by MD5 of the netlist (SKILL.md Recipe H) instead of re-running.
