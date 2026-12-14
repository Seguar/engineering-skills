# Post-processing: S-parameters, TDR, line models, cascade, pulse and eye

Run on the workstation in a per-study venv (uv; numpy, scipy, matplotlib, scikit-rf). The
bundled `scripts/si_post.py` implements the numpy-only parts (port map, mixed mode, TDR,
line model, PRBS7 eye, `Model.log` port Z) so a check works without the venv. Keep one
post-processing library for every solver in the study (rule 9 of the skill).

## 1. Reading Touchstone from CST

- The port order is in the header comments: `! Touchstone port n = CST MWS port k ... mode
  m`. Read them up to the `#` option line and build the map; a multipin pair port gives
  two Touchstone ports (mode 1 = P, mode 2 = N in the order you defined the mode sets).
- The export is renormalised to 50 ohm per single-ended port.
- Touchstone v1 2-port data order is S11 S21 S12 S22; for more ports it is row by row
  (S11 S12 ... per row). Writers that get this wrong swap S21 and S12 silently.

## 2. Mixed mode

- Reorder to [P1, N1, P2, N2], then convert (scikit-rf: `rf.Network(...).se2gmm(p=2)`) to
  [D1, D2, C1, C2] with differential z0 100 ohm and common z0 25 ohm.
- In that order: Sdd11 = s[0,0], Sdd21 = s[1,0], Scd11 = s[2,0], Scd21 = s[3,0].
- Write the mixed-mode Touchstone as a separate `_mixedmode` file so it is never mistaken
  for the single-ended export.

## 3. TDR impedance

1. Resample S11 (or Sdd11) on a uniform grid starting at DC: extrapolate the real part to
   DC, imaginary part 0 there.
2. Gaussian low-pass for the step edge: 10-90 % rise `tr = 0.3394 / f3dB`. The edge is
   [ASSUMED] (an instrument-like 25 ps was used); state it on the plot.
3. Impulse = `irfft` with `nfft` = next power of two >= 16 n.
4. Step = cumulative sum of the impulse **started at -4 tr**: `cumsum(roll(h, n0))[n0:]`
   with `n0 = 4 tr / dt`. The Gaussian is zero-phase, so half of the port reflection lands
   at negative time; starting at 0 shifted whole curves by up to 20 ohm.
5. `Z = z0 (1 + rho) / (1 - rho)` with rho clipped to +-0.99, plotted against round-trip
   time (or distance with the line's velocity).
6. Sanity: every curve must settle at its port reference (50 single-ended, 100
   differential) at the port and far end. A reference line reads its port-mode Z.
7. Resolution: pass a frequency-independent reflection through the same transform (DC
   extrapolation, edge, any band-edge taper). Its 10-90 % rise is the effective rise time,
   slower than the edge you chose: a 35 ps Gaussian with a cosine taper over the top 20 %
   of the band gave 48.5 ps. State it on the plot. Reflections whose round-trip times are
   closer than that merge, so do not label one peak or dip as one pad or via (met: via
   arrivals 27 ps apart merged with the connector and lands; 66 ps apart separated the two
   transitions, but not a land from its barrel).

## 4. Summary numbers per block

- Values at fixed frequency points; worst Sdd11 up to the reported band edge; worst Scd21;
  TDR minimum and maximum inside a time window with their times; delay at one frequency
  from the unwrapped phase; insertion loss per mm for a line window; first -1 dB and -3 dB
  crossing for a 2-port output path. Write them to `results/<block>/<tag>_summary.json`.

## 5. Line model from a straight run

From the Sdd 2-port of a straight pair (or S of a single line) of length L:

- ABCD of the 2-port; `Zc = sqrt(B / C)` with the sign chosen so Re Zc > 0.
- `e = A + B / Zc = exp(gamma L)`; `gamma = (ln|e| + j unwrap(angle e)) / L`.
- Any length l: `A = cosh(gamma l)`, `B = Zc sinh(gamma l)`, `C = sinh(gamma l) / Zc`,
  `D = A`; convert back to S at z0 100 (differential) or 50.
- One model per stack layer, or one for both when the stack is symmetric (say so).
- Section length = routed length - length already inside the blocks.

## 6. Cascade

- Common frequency grid (for example 10 MHz to 25 GHz, 2491 points, about 10 MHz step:
  `rf.Frequency(0.01, 25, 2491, 'GHz')`); interpolate real and imaginary parts per element.
- Connect with `**` in scikit-rf (2-ports) after reducing each 4-port block to its Sdd
  2-port; keep mode conversion as a separate check per block.
- Prefer the converged (`_d1.5`) files of pair blocks.
- Behavioural part models when vendor files are missing, all [ASSUMED]:
  - gain from the datasheet table, with the last slope continued beyond the table;
  - minimum phase from |H| (cepstrum);
  - extra delay to match the datasheet group delay;
  - series-Z 2-port for DC blocks and series parts; a simple roll-off for a balun.
  Replace them as soon as the user supplies the vendor S-parameters, and re-run.

## 7. Pulse and eye (linear, small-signal)

- Bits: NRZ +-1, 32 samples per UI, Gaussian edge: `tr(10-90) = 1.519 tr(20-80)`; the
  transmitter edge is [ASSUMED] from its datasheet class.
- Optional 3-tap FFE normalised to sum |taps| = 1 (swing-limited transmitter).
- Channel H(f) interpolated on the bit-rate grid including DC, zero above f max.
- PRBS7: `x^7 + x^6 + 1`, seed `0x7f`, 127 x 4 bits, skip the first 20 bits.
- Delay by cross-correlation with the ideal NRZ.
- Per sampling phase: opening = min(ones) - max(zeros) over the transmitted bits.
  Eye height = best opening / (mean one - mean zero, both over all phases), so it can
  exceed 1 for an almost ideal channel; eye width = fraction of phases that are open.
  Report the delay modulo one PRBS period (the sequence repeats).
- Pulse: 10 consecutive ones, normalised base to peak; report the 10-90 % rise, the 50 %
  width and the delay.
- Run the lane rate and a few lower rates without FFE for a parts-limited chain.
- **Not modelled** list next to every eye number: amplifier compression, real transmitter
  swing and FFE limits, connector (if none), crosstalk, power integrity, fab tolerance.

## 8. Figures

- One PNG per block: S-parameters (single-ended or mixed mode) and TDR side by side, with
  the number tags in the caption.
- Check plots for the method: mesh density convergence and the port-wall variant on one
  figure, so the reader sees why the numbers can be trusted.
- Build every figure by script from the result files; never edit a figure by hand.
