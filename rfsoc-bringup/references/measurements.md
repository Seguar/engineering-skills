# RFSoC converter measurements

Procedures that worked on real boards, with the numbers that counted as healthy.
Values are examples (a ZU6xDR part and others); judge a new board against its own
datasheet.

## Labels and acceptance

- Label every number **MEAS** (instrument or capture), **CALC** (derived) or **D**
  (datasheet). Never let a CALC stand in for a MEAS.
- Write the acceptance limits **before** the measurement, in the notebook or findings
  file, with the reference model that predicts the result. Do not move a limit after
  seeing the data; report a miss as a miss.
- The runner that applies frozen limits must repeat the qualification trial's set-up
  steps. If the trial restored a configuration after each overlay reload and the runner
  does not, the runner identifies groups from reset hardware and the frozen rows come back
  NOT_APPLICABLE or INCOMPLETE. Replay the qualification data through the runner offline
  before the board run, and treat a FAIL as a hardware result only after that.
- Each result: test, how, result table, conclusion, next step. Keep raw captures
  (`.npz`/`.npy` plus JSON metadata) next to the plots.

## FFT scaling

- Normalise the spectrum one way and use it for everything. With coherent-gain
  scaling (`|2·FFT(x·w)/Σw|²/2`), a tone summed over its window bins is too large by
  the window's ENBW: Blackman-Harris 4-term 1.976, about +3 dB. Divide the integrated
  tone by the ENBW, exactly as for the noise, or SNR, SNR_FS, NSD and SFDR all come out
  about 3 dB optimistic. This happened once in a published result and needed a
  correction.
- Cross-check NSD against the open-input RMS in codes:
  NSD = 20·log10(rms / full-scale rms) − 10·log10(fs/2).
- Before quoting "at spec", compare with DS926 for the exact part. Use AMD's RFSoC
  Frequency Planner (v2.1 supports DFE parts) for spur **positions** and jitter. Its
  spur **levels** are editable model defaults, not datasheet limits.

## Single tone on one ADC

1. Program the clocks once and load the overlay once for the whole series.
2. Generator → known cable → ADC input. No filter unless stated.
3. Step the level (for example −20, −10, −6, −3, 0 dBm) and take two captures per
   level. Report dBFS, SNR, SINAD, ENOB, SFDR and the worst spur's identity.
4. Healthy example at 2.4576 GS/s, 150 MHz: full scale ≈ +5.3 dBm at the generator,
   noise floor ≈ −152 dBFS/Hz, HD3–HD5 ≤ −79 dBc; SFDR held at ~49 dBc by the
   generator's HD2.
5. Open (unterminated) inputs show fs/4 and fs/2 spurs. These are interleave and
   clock spurs, not a fault.

## Frequency sweep

- One script, one clock programming, one overlay load. Save one file per point plus a
  summary JSON and a plot.
- Report the response relative to a low reference frequency (for example 100 MHz) and
  give the first −3 dB crossing as CALC.
- Run the sweep once per Nyquist-zone setting when the band crosses zones. Compare
  zone by zone (see the Nyquist trap in SKILL.md).
- Crosstalk: drive one channel, capture all channels, and report victim/aggressor in
  dBc as a matrix. Cabled crosstalk includes the cables; say so.

## DAC measurements

- Scope at 50 Ω: Vpp and AC Vrms → dBm. Turn the scope's waveform streaming off for
  SCPI fetches (`:WAV:STR OFF`), or the block header comes back as "#0".
- Spectrum analyser for the upper band and the images (mix mode, second and third
  zones). A carrier below the noise at a given RBW is "unresolved", not zero.
- Phase between DACs: fit phase over frequency on a multichannel scope capture. Drop
  bands where the scope's own sample rate aliases the image.
- Screenshots straight from the instruments over SCPI (analyser `MMEM:STOR:SCR` then
  `MMEM:DATA?` in one session; scope `:DISP:DATA? PNG`). While you drive an instrument,
  keep its screen showing the measurement (someone may be watching the bench) and post
  the screenshots. In a report, mark each screenshot: a title strip (run, settings,
  stage), each trace's colour and name checked against that capture's own settings,
  the scales, and 2–4 numbered arrows placed from the waveform data and explained under
  the picture.
- Keysight Infiniium over SCPI: the trigger acts on the raw channel signal, not on an
  inverted display. A client killed inside `:DIGitize` leaves the scope blocked; a HiSLIP
  device clear (IVI-6.1, port 4880, a short socket script) frees it. Never kill a client
  mid-acquisition: let it time out, then clear. Set every setting a script relies on
  (`:WAV:FORM WORD`, byte order, source) in that script: one never set the format,
  worked only after another script had set it, and failed when it ran first.
- **Blank screenshots.** A native Infiniium screenshot taken after `:DIGitize`, or after a
  script switched channels off, shows an empty graticule; one run sent a whole set
  like that. The recipe for a retake: the wanted channels
  `:CHANn:DISP ON`, `:ACQ:AVER ON` with `:ACQ:COUN 64`, `:RUN`, wait about 6 s, then
  `:DISP:DATA? PNG` while it runs. Overlay two states with a waveform memory
  (`:WMEM1:SAVE CHAN2`, then `:WMEM1:DISP ON`). Draw an eye with the scope's eye mode or
  infinite persistence. Save a setup JSON with each PNG (channel map, scales, trigger,
  averages). Look at every image before it goes anywhere. Close software that draws on
  the scope screen (an "Exit 89600 VSA" box), or note it in the JSON. Afterwards, put
  the channels back on and the scope in `:RUN`.
- **Eye on a real-time scope.** The scope's eye mode needs a board clock that is not
  locked to the scope: with both on one 10 MHz, the samples land on the same few points
  of every bit and no eye forms. Put the board on its own oscillator for the eye (the
  scope's clock recovery with a first-order PLL worked), then back on the shared
  reference. Check which clock table a build loads by default first: one build's
  default was the locked one, so its first eye run was invalid.
- **Averaging on a shared reference.** The same lock makes an interleaved scope's
  fixed-pattern spurs coherent with the signal: tones at multiples of fs/8 (10, 20 and
  30 GHz on an 80 GSa/s eight-way scope) added 1.3-1.5 mV that stayed flat from 16 to
  1024 averages, while the random noise fell as 1/sqrt(N). With the board on its own
  oscillator they fell 5-20 times. Take averaged pulse-shape captures with
  the board unlocked, keep the shared 10 MHz for absolute timing, and try the scope's
  self-calibration (inputs disconnected) when the spurs grow.
- **The scope's bandwidth sets the shortest pulse you can see.** On a 6 GHz scope (edges
  about 58 ps) a 50 ps transceiver pulse came out 125 ps wide at 38 % height; only
  pulses of about 200 ps or longer showed their programmed width at close to full
  height.
  Report the shortest full-height pulse and the placement step, and name the scope as
  the limit; the true minimum needs a faster scope. An edge trigger on a toggle above
  the scope's bandwidth timed out: set the level to mid-swing and let the scope
  auto-trigger, so the script does not hang.
- Map each jack to its DAC by signature before trusting a connector table: one DAC at a
  time over all of them, fixed tone and code, and note which instrument channel shows
  it; the others should sit at the noise floor. One add-on board's table was wrong at
  three of the four DAC jacks checked. For ADC inputs, step one block's DSA
  (or send a pulse of known polarity) and see which capture input moves.
- A ripple in a swept response: its period gives the electrical distance between two
  discontinuities (adapter, pigtail joint, balun), not a cable length. Get the real
  cable lengths before naming the cause; one "34–39 cm lead" read from a ripple was a
  reflection, and the leads were 10–15 cm pigtails plus 75 or 100 cm cables.
- **Bench cables are part of the result.** Check each cable on a VNA before you trust
  loss, edge or absolute-delay numbers. The everyday 1.25 m SMA cables of one bench lost
  about 8.5 dB at 10 GHz, differed from cable to cable, and some seatings cut 14-18 dB
  notches at 10-50 MHz; a week of edge, channel-loss and offset numbers carried them.
  De-embed each path with its own cable's s2p, never with another cable's
  response. Use a matched phase-stable set for edges and timing; two ~0.9 m cable types
  differed by 33 ps, so do not mix them on time-aligned channels uncorrected. Relative
  timing survives a bad cable if nothing was reseated during the run; absolute offsets
  do not.
- **Cable swap test.** To tell the cable from the device, swap cables on the same lane
  and scope channel while a control channel keeps its own (the control repeated within
  1-6 ps). A feature that stays with the lane is not the cable: a slow fall tail stayed.
  Cheaper cables slowed edges more than their VNA magnitude predicted, so
  check them on the scope too.
- **Mirror test for a slow tail.** A linear channel gives mirrored start and end edges.
  Compare both edges of long pulses (tens to thousands of bits) with normal and inverted
  data: one transceiver's pulse ends carried 10-19 % of the step at +150 ps on every leg
  while its starts were clean, so the tail came from the transmitter (driver and
  termination), not from the cable or card; a swing sweep agreed (the rise sped up with
  swing, the fall stayed about 250 ps). Rule out a digital cause first: read back the
  words actually written to the pattern memory and take single-shot captures of each edge
  (no averaging); the tail was in all 64 shots and no bit after the end came out high.
- **Edge times with a tail.** A shelf of 10-15 % of the step sets a 90-10 % fall time
  however fast the edge above it is: with emphasis the falls followed the tap-model
  prediction down to about 15 % and still measured 100 ps against 62 ps predicted, while
  the rises matched within 1-2 ps. Report 20-80 % next to 10-90 %, draw each measured
  edge over its predicted one with the mirrored rise as the linear reference, and keep
  the full averaged traces of every swept setting: edge figures asked for later were
  drawn from them without a new bench session.
- **Edge baselines.** Normalise an edge from a baseline window that lies before the
  pulse, and plot the windows on the trace. A capture that began only 1 ns before the
  trigger put the pulse inside a 200-sample baseline window and reported a 111 ps rise as
  95-104 ps.
- **Expected edge first.** Before the run, work out the edge the setup allows: scope
  alone, scope plus cable, then the channel. The 10-90 % edge computed from the measured
  channel magnitude (112 ps) matched the measured 113 ps, against about 62 ps expected
  for a good breakout card, so the board path set the edge. Report each
  result next to its expectation (rule in `engineering-project`).
- Sub-sample DAC timing: shape the edge (a raised-cosine transition over a few samples,
  six in the test) and shift it by a fraction of a sample. At 10 GS/s ten programmed
  10 ps steps all moved the edge later (9.0–11.4 ps each, 100 ps -> 101.1 ps, within
  0.9 ps of a line) with 0.7 mV of amplitude change. Measure each step
  from averaged 50 % crossings; do not assume the programmed value.
- **Pulse pre-equaliser.** A linear model built from the measured one-sample pulse
  predicted the longer plain pulses within 0.8–1.5 mV rms, so a FIR designed offline
  from it (least squares, taps constrained to unit DC gain, sum = 1) played as
  predicted: 8-sample rise 132 → 98 ps with 8.7 % overshoot, where a first-difference
  pre-emphasis y = x + k(x − x[n−1]) at k = 0.5 gave 18 %. Fits without the sum
  constraint came out mis-scaled.
- **Transceiver FFE from the measured channel.** Fit the channel from a step response,
  predict the eye for each pre- and post-cursor code (the transceiver guide's tables map
  codes to dB; on GTY, UG578, the post-cursor spans 0-13.67 dB and the pre-cursor saturates
  at code 20, 5.67 dB), then sweep the best few on the bench. The prediction held within
  2 % at 10 Gb/s (410 against 418 mV); at 20 Gb/s, with about 22 dB loss at Nyquist, the
  best setting opened only 6 mV x 6 ps (1 error in 15 Mbit), so that loss needs receive-side
  equalisation as well.
- **Per-lane offsets finer than one bit.** A GTY TX lane moves its pattern in whole bits
  (50 ps at 20 Gb/s). The TX phase interpolator (TXPIPPM) that gives finer steps is
  specified only up to 16.375 Gb/s (UG578; read in a design study, not yet tried on a
  board). For 10-30 ps offsets, run those lanes at a rate where the interpolator works,
  or check whether whole-bit steps are enough. In one simulated design they were: a 50 ps
  lane stagger did the job of a 10-30 ps one.
- **Sub-ps timing needs the faster scope.** Lane edge jitter read 0.33 ps rms at 10 Gb/s
  and 1.82 ps at 20 Gb/s on a 6 GHz scope, 0.13–0.15 and 0.37–0.59 ps on a 33 GHz one:
  the slower scope's trace noise dominated. Split lane skew from scope-channel skew by
  swapping the two channels on the same load (one swap: lane plus cable +37.8 ps,
  channels 1.5 ps).
- **BER from scope captures.** A software CDR (crossing-phase tracker) and a PRBS checker
  on long captures bound the BER: 0 errors in N bits gives BER < 3/N at 95 %
  (62.4 Mbit → < 4.8e-8). Validate the checker at a rate where the eye is open first.
- **Lane-to-lane crosstalk on serial lanes.** Let the aggressor lanes play a pulse (one at
  a time, then together) while the victims hold 0, average (256 here), and subtract a
  no-aggressor baseline; then compare eye and BER with the neighbours on PRBS against
  quiet. Four GTY lanes through an SMA add-on card: at most 1.2 mV at 10 Gb/s and 0.84 mV
  at 20 Gb/s (-49 to -55 dB, ten times better than the -30 to -40 dB assumed) and no eye
  change. At 20 Gb/s the lane pattern sat about 14 ns off the DAC marker used as the
  trigger, so capture at least 200 ns around it.

## DAC→ADC loopback

1. Prove the DAC's maximum output is below the ADC full scale (current mode, AVTT). If
   it is not, add attenuation.
2. Confirm each cable pair with the user, then spot-probe every pair at −12 dBFS and
   then 0 dBFS at two frequencies, with a peak gate (stop if an ADC peak passes
   −3 dBFS).
3. Before blaming hardware, read back the whole tile configuration of a bad channel
   against a good one: current, decoder, inverse sinc, Nyquist/mix, mixer, datapath,
   interpolation, FIFO and interrupt state.
4. Sweep in the first zone and in mix mode; build the N×N matrices.
5. Repeat N warm reloads (LMK, overlay, MTS) and log latency and phase per reload. Run
   cold repeats only if the user wants them.

## MTS characterisation

- Signal: a pulse plus several tones (for example 90–130 MHz) on every loopback.
- Interleave the modes per reload (auto / fixed / off), 12 reloads each, so drifts
  hit all modes equally.
- Report: loop-to-loop span (ps and degrees), tile-pair difference, absolute latency
  per mode, and the latency/offset readback per reload.
- Healthy example: with MTS, span ≤ 1.9 ps across 8 loops; without MTS, tile pairs
  −0.39…+1.31 ns apart.
- Measure the no-reload floor first (about 10 captures of one load), then the reloads.
  A reload spread means something only against that floor: in one GTY-to-DAC run it was
  4–10 times the floor, and all of the excess sat on the GTY side (see Traps).
- Slip check: put one marker per long frame (8.192 µs on one build), not one per SYSREF
  period. A marker repeating every SYSREF period (160 ns there) looks the same after a
  whole-period slip, so it cannot show one.

## Overnight drift

- Report two windows: the whole run, and a settled window that starts about 15 minutes
  after the load with the signal on all the time. The first frames after a load are a
  different state, not only a colder one: the time-skew and gain calibration is still
  untrained (in one run the sub-ADC gains of every channel went from matched to a
  0.2–0.7 dB spread within minutes and stayed there) and the die is still warming. That
  single step can be most of the night's span, so temperature slopes fitted across it
  are upper bounds, not coefficients.
- Make the pulse period, counted in ADC samples, not a multiple of the number of
  interleaved sub-ADCs (four in the part measured; check the data sheet). With a
  multiple, every edge lands on the same sub-ADC, so that sub-ADC's timing skew biases
  the arrival and never averages out.
- A loopback whose DAC and ADC share one clock cancels the clock's own drift. Write
  "drift against an external reference: not measured" instead of leaving it implied.
- Give the single-frame noise (from frame-to-frame differences in the settled window)
  next to every span, so a reader can tell drift from noise.
- A temperature coefficient needs a real step, 10 °C or more. CPU load is not one:
  four cores for 30 min warmed the PL by about 1 °C on one board, less
  than the warm-up after a reboot. Use the fan or airflow (ask the user) or a PL
  heater, and let the post-boot warm-up settle first.

## Chasing one bad channel

1. Swap in a known-good lead that was just verified on a healthy channel.
2. Measure with a second, independent receiver (scope and analyser).
3. Read the tile config back (loopback step 3).
4. Look at the response shape. A high-pass deficit that grows towards low frequency
   points to the balun or coupling path.
5. Run a live level monitor (for example 5 readings/s with a timestamped CSV) while the
   user presses or inspects parts, so changes line up with touches.
6. Visual and mechanical inspection by the user; no rework without their OK.
