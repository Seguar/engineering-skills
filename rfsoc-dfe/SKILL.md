---
name: rfsoc-dfe
description: >-
  Build, drive and test the hard DFE blocks of RFSoC DFE parts (XCZU63/64/65/67DR) on
  real hardware under PYNQ. Covers the IP catalogue and hard primitives (DFE_DUC_DDC,
  DFE_FIR, DFE_MATRIX_FIR, DFE_FFT, DFE_PRACH, DFE_PQ_DECIM/INTERP, DFE_NL_FIR, DFE_CFR),
  licences (device entitlement, pc_cfr key, separate DPD adaptation product), embeddedsw
  dfe drivers (dfemix, dfeccf, dfeequ, dfeprach, dfeofdm) over libmetal or an MMIO shim
  with cffi bindings, the PS DMA test harness, TUSER triggers, reference models and
  frozen acceptance, DPD on the hard NLF, CFR, CDC review and the traps that broke
  first runs. Load `rfsoc-bringup` for the converters and clocks, and `vivado-pynq` for
  the build machine. Use it whenever a task says DFE, xdfe, DS883, mixer or channel
  filter, CCF, equalizer, PRACH, OFDM, FFT, resampler, NLF, DPD, CFR or PAPR, and on
  phrasings such as "test the 5G blocks", "is DPD in the chip", "what does the DFE
  part have that PYNQ lacks", "CCUpdateError".
---

# RFSoC DFE hard blocks

How to turn a DFE hard block into a tested PYNQ overlay with a Python driver. The
converter, clock and MTS side is in `rfsoc-bringup`; Vivado on the build machine is in
`vivado-pynq`. The project's own skill or map holds the board's paths, branches and rules.

## What the DFE silicon has (DS883)

| Vivado IP | Hard primitive | embeddedsw driver (xlnx_rel_v2025.2) | Core key |
|---|---|---|---|
| xdfe_cc_mixer 2.0 | DFE_DUC_DDC | dfemix | none |
| xdfe_cc_filter 1.1 | DFE_FIR | dfeccf | none |
| xdfe_equalizer 1.0 | DFE_MATRIX_FIR | dfeequ | none |
| xdfe_nr_prach 2.0 | DFE_PRACH | dfeprach | none |
| xdfe_ofdm 2.2 | DFE_FFT ×2 | dfeofdm | none |
| xdfe_fft 1.0 | DFE_FFT | none, write from the PG register map | none |
| xdfe_resampler 1.0 | DFE_PQ_DECIM / DFE_PQ_INTERP | none | none |
| xdfe_nlf 1.1 | DFE_NL_FIR (16 on the largest part) | none | none |
| pc_cfr 8.0 | DFE_CFR | none | `pc_cfr@2023.10` |

- `f_max` is 491.52 MHz for every block. A 100 MHz stream clock closes timing with
  ample slack and is enough for functional tests.
- "None" for the core key still assumes a valid RFSoC DFE device entitlement. Vivado
  ML Standard supports no RFSoC parts. Several cores are Pre-Production for the
  ZU6xDR and generate without an enable parameter.
- **DPD is in the silicon.** The DPD actuator is the hard DFE_NL_FIR, driven through
  `xdfe_nlf`. AMD's separate DPD product adds the adaptation software. Saying "no DPD
  core" is wrong.
- Ask the user before using a licence. Never print a licence file. Public pages say
  only which tool version was used.

## PYNQ gap

PYNQ ships no DFE drivers, overlays or notebooks, and its `xrfdc` predates DFE parts
(see `rfsoc-bringup`). Close the gap with:

1. Native libraries from the embeddedsw dfe drivers, built for aarch64 Linux against
   libmetal or a small MMIO shim (`xdfe_mmio_shim.h`). Pin the embeddedsw commit.
2. Python cffi bindings with a generated layout check of every struct (hundreds of
   checks), regenerated with `--check` in CI.
3. Your own Python drivers, from the PG register map, for blocks without an embeddedsw
   driver (FFT, resampler, NLF, CFR).
4. One overlay per block or block pair, with a notebook that runs the acceptance test.

## Test harness

- **No RF meaning? Use PS DMA.** AXI DMA MM2S (pattern from Python) → block → AXI DMA
  S2MM capture, with AXI-Lite control over PS HPM. RF loopback adds meaning only for
  the mixer and channel filter.
- When the overlay includes the RFDC, copy the RFDC and PS configuration unchanged from
  a design already validated on the board. Then check the new HWH against it field by
  field.
- **Drive block activation and coefficient or CC updates from a periodic trigger** on
  TUSER[0] or the block's trigger input, for example a pulse every 16 fabric clocks.
  Immediate triggers raised `CCUpdateError` on the mixer.
- **Hold the block's input TVALID low until configuration is complete**, then start the
  stream at the first full DMA frame. An always-valid input gave unequal even/odd
  sample delays in window CFR.
- Use the impulse response with identity coefficients to measure one integer pipeline
  latency, and apply it to every later comparison.

## Acceptance

1. Write a reference model before board access: NumPy, or AMD's bit-accurate C model
   when one ships. Freeze its vectors and tolerances in an `expectations.json` or
   `criteria.md` with a timestamp before the board lock.
2. Aim for bit-exact output (0 LSB) where the model is bit-accurate. Otherwise use
   explicit tolerances: dB, degrees, LSB, EVM %, CCDF dB.
3. Run the same notebook twice, or reload the overlay several times. The metrics must
   reproduce.
4. Report a measured-vs-predicted table with PASS/FAIL per row, timing (WNS/WHS),
   new critical CDC endpoints, branch and head SHA, and the teardown state.

Read `references/blocks.md` for each block's recipe and what to expect.

## Build rules on a shared build machine

- Before launching implementation, check free memory (≥10 GB) and the number of
  running implementations (<4). Use `-jobs 2` and `general.maxThreads 4`.
- Close timing (WNS and WHS ≥ 0, zero failing endpoints). Run `report_cdc` and compare
  with the baseline design. List only **new** critical endpoints. The RFDC
  `cdc_*_clk_valid` synchroniser endpoints (CDC-11) are already in typical baselines;
  their sign-off is the user's call.
- Verify that the `.bit` and `.hwh` are byte-identical to the members inside the `.xsa`,
  and record SHA-256 for all three.
- Vivado's LOC report can list only a shared site for two NLF cells. Enumerate the
  basic elements in the routed checkpoint to prove distinct placement.

## Parallel campaigns

- One branch and one worktree per block. Each task owns only its paths. Changes to
  shared files (`__init__.py`, the build script) are append-only registration lines,
  so an integrator can merge them.
- A board lock (atomic `noclobber` file) serialises board sessions. Do all builds and
  offline tests before taking it, and keep each session short (about 45 min or less).
- Each task deletes its own `/usr/lib/firmware/<overlay>.bin` at teardown and checks
  root free space before loading.

## Traps

| Symptom | Cause | Cure |
|---|---|---|
| `CCUpdateError` after a mixer CC update | Update scheduled on an immediate trigger | Use a periodic TUSER[0] trigger and schedule activation and CC updates on it |
| Equalizer phase off by a constant (−53° seen) for complex taps; identity passes | The driver's complex load builds rows [a,b] and [−b,a]; passing +b flips the imaginary part | Supply −b for the imaginary coefficient; re-run with the same bitstream and limits |
| CFR pulse shape wrong for fractional peak times | Coefficient RAM written in chronological order; the RAM has phase-bank groups | Probe the RAM with tagged coefficients; enable all stages during RAM writes (as the generated testbench does), then select the stages |
| Window CFR shows unequal even/odd delays | Input valid before configuration finished | Hold TVALID low through configuration |
| Mixer input garbled from the RFDC | Real 8-samples-per-beat ADC bus fed to a complex mixer port | Configure the RFDC for real-to-IQ DDC (for example 8× decimation, 2 words per clock); I in the low half, Q in the high half; check the slice order in the regenerated HWH |
| Driver works on one board, then fails on the cffi struct | Header or ABI drift | Regenerate bindings with the layout check against the pinned headers |
| Root at a few MB free mid-campaign | Firmware `.bin` and metadata pickle per overlay load | Clean up per task; free-space gate before each load |

## Files

| File | Read when |
|---|---|
| `references/blocks.md` | Setting up a test for a specific block, or judging whether a result looks healthy |
