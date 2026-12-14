---
name: rfsoc-bringup
description: >-
  Bring-up and characterisation of the RF data converters (RFDC) on any Zynq
  UltraScale+ RFSoC card under PYNQ, Gen1 to Gen3 and DFE parts. Covers RF rails
  against DS926 for the exact part, DAC current mode versus DAC_AVTT (20 mA, VOP), the
  LMK/LMX clock tree and which tile gets the reference, PLL1 holdover, an external
  10 MHz reference, GTY-to-DAC timing across loads, board hangs on
  the first AXI read (unclocked RFDC, held proc_sys_reset), console tracing, Nyquist
  zone and TI calibration, tones, sweeps, DAC-to-ADC loopback, MTS latency targets, the
  PYNQ xrfdc gap (rfdc v8.1, no MTS), PYNQ runtime traps, board locks and teardown.
  Load `rfsoc-dfe` for DFE hard blocks, `pynq-image` for images, `vivado-pynq` for
  builds. Use it whenever a task says RFDC, RF-ADC, RF-DAC, tile, LMK04828, SYSREF, MTS,
  Nyquist zone, xrfdc, loopback, SFDR or ENOB, and on phrasings such as "the board
  stopped answering after loading the overlay", "spurs in the second zone", "measure
  the DACs", "sync the tiles".
---

# RFSoC RF data converter bring-up

Use this for the analog/clock side of an RFSoC card: rails, clocks, tile start-up,
measurements, MTS and the converter software stack. It does not build images
(`pynq-image`), run Vivado (`vivado-pynq`) or test the DFE hard blocks (`rfsoc-dfe`).
The project's own skill or map holds the board's facts, rules and paths; load it as well.

Every rule here comes from a failure that cost hours on a real board.

## Gates, in order

| Gate | Done when | Before moving on |
|---|---|---|
| 1. Identity | DT model, aarch64, FPGA part from the overlay HWH match the card | Photo of the markings; part and speed grade |
| 2. Rails | Every RF rail measured with a DMM and compared with DS926 **for the exact part** | Out-of-range rails recorded and flagged on every later result |
| 3. Clock tree | Schematic path known: reference → LMK/LMX → which tile pins; PLL lock read back | Overlay clock source matches that path |
| 4. Status-only | Overlay loads, first read of an always-clocked register returns, tiles reach state 15 | No playback, no capture yet |
| 5. Single tone | Tone on the expected FFT bin, two repeat captures agree | Full scale at the connector known |
| 6. Sweep | Response and noise per channel, per Nyquist zone | Generator harmonics separated from the ADC |
| 7. Loopback | Each DAC→ADC pair spot-probed, then swept | Output level ≤ ADC full scale proven |
| 8. MTS | Latency and offset per tile, repeated over reloads | Fixed targets chosen from the spread |

## Rails and DAC current

- **Check DS926 for the exact part, not the family.** Cards that take several RFSoC
  generations (the silkscreen lists ZU2x/4x/6x) can carry dividers set for another
  generation. Seen: ADC_AVCC 0.93 V on a ZU6xDR, where the minimum is 0.980 V and
  0.925 V is the ZU4x value. Record such a rail on every result taken on it.
- **Measure a divider before you rework it.** Such a card need not carry its schematic's
  resistor values, and a fix computed from the schematic can move the rail the wrong way
  (on one card a planned swap would have taken ADC_AVCC from 0.93 to about 0.81 V). Card
  off, ohmmeter nulled:
  - log every rail's resistance to GND first (same meter, range and probe polarity); a big
    drop after a fix means a solder bridge;
  - in circuit, both resistors of a regulator's feedback divider read about
    R_top || R_bottom, because the rail's low resistance to GND closes the loop. With the
    measured rail V and the reference Vref, k = V/Vref - 1 = R_top/R_bottom, so
    R_bottom = R|| (1 + k)/k and R_top = R|| (1 + k). The bottom resistor is the one with
    an end at 0 ohm to GND;
  - prefer a resistor soldered on top of the bottom one, nothing removed: the measured
    voltage already pins the ratio, so a 5 % error in the estimated values moved the
    result by 4 to 24 mV in two cases, while replacing one resistor depends on the other's
    unknown value (about 0.1 V).
- SysMon has no RF-rail channels. Measure at the test points with a DMM, board running.
- **DAC_AVTT decides the DAC current mode** (PG269): 2.5 V allows only the fixed 20 mA
  mode, while 32 mA and VOP need 3.0 V. Vendor examples may run VOP at 40 mA, which is
  out of spec on a 2.5 V card. On such a card, build overlays with the fixed 20 mA mode,
  read the current back (about 20,037 µA per block) and never call `SetDACVOP`.
- On a 3.0 V card VOP behaves: read back within 0.2 % from 2.25 to 40.5 mA, the tone
  monotonic over 24.4 dB (25.1 ideal). 40.5 mA gave +6 dB over 20 mA, flat to 10 GHz,
  and twice the pulse height. Decoder mode 2 lowered H2/H3 mainly at 40.5 mA (H2 at
  0.5 GHz −64 → −80 dBm) and changed nothing for pulses.
- About 20 mA gives roughly +1 dBm CALC at the connector; one card measured −2.9 dBm
  through its cable at 500 MHz. Compare with the ADC full scale before cabling a
  loopback without attenuators.

## Clock tree

- Read on the schematic which tile receives the LMK/LMX output. Enable the tile PLL
  **only** there and distribute from it. A tile PLL with no reference gives no RFDC
  clock, so no fabric clock, so the first AXI read hangs the board (see Traps).
- A dual ADC tile may serve only as the clock source for the quad tiles. Leave it
  enabled at a rate its PLL can reach, even when its inputs are unused.
- **LMK PLL1:** vendor tables may force holdover with a manual DAC (on the LMK04828,
  register 0x14B), so PLL1 never tracks. Check `PLL1_LD` as well as `PLL2_LD`. If the
  card has no TCXO fitted or no reference input, run PLL1 in holdover and say so.
- The "VCXO" may be a fixed oscillator the LMK cannot steer. Test it: measure a clock
  output with a counter on the 10 MHz reference, then sweep the manual DAC 0→1023. No
  change means you cannot lock to an external reference. Correct the measured ppm
  offset in analysis instead.
- For an external device clock on such a card, use the clock chip's distribution
  (Fin) path with its PLLs and VCO powered down, rescale the dividers so device clocks
  and SYSREF keep their rates, count one output before loading the overlay, and restore
  the stock profile on exit. A software SYNC sets the divider epoch, so frequency lock
  alone does not repeat the phase after a cold boot.
- **Several cards on one clock:** a shared Fin locks their frequency, not their phase.
  Each card's SYSREF divider starts at a random point after every SYNC. Bring a SYSREF
  or SYNC edge to every card from the source that makes Fin, locked to the same
  reference (a star). Before you reuse a clock output to pass Fin or SYSREF on to the
  next card, trace what it feeds. On one card the clock output jack was cabled to the
  GTY reference input, so it had to stay at 250 MHz. Better candidates: LMK outputs
  that end at unfitted capacitor pads, and the jacks of features that are not used or
  not fitted (PPS, GNSS).
- Check which LMK input the external clock jack reaches on each board revision before
  planning that path. On the LMK04828 only `CLKin1` has the Fin (distribution) mode;
  `CLKin0` feeds PLL1 or the SYSREF mux, and the SYSREF mux reaches only the SDCLKout
  outputs, not the device clocks. Revisions of one card differ: one card's jack goes to
  `CLKin1`, its revision with another RFSoC part to `CLKin0`. On a `CLKin0` board the
  jack is a PLL1 reference, which locks only when the oscillator is a tunable VCXO and
  the table's forced holdover is released.
- Put every instrument on one 10 MHz reference chain and write the chain down. Check
  the reference really arrives (scope at the tee) before blaming a PLL. If an analyser
  flags an external-reference fault mid-run (+521 on a UXA), stop: make it the master
  (internal, 10 MHz out on), put the generators on external, and read every
  instrument's reference status before acquiring.
- **LMK04828 PLL1 from an external 10 MHz.** On an eval kit's clock card the reference
  input jack feeds `CLKin0` (confirmed by lock), while the stock tables run PLL1 from the
  card's 10 MHz TCXO on `CLKin1`. Only two words of that table change: `R327` (0x147)
  becomes `0x01470A` (CLKin0 selected) and `R340` (0x154) becomes `0x015464` (R divider
  100, same 100 kHz PFD). Gate on `PLL1_LD` = 1 with holdover 0; keep the TCXO table as
  the fallback.
- Check every derived clock against the data sheet's limits, not only the lock: one
  design fed the RF-DAC tile PLL 625 MHz, above the 615 MHz maximum in DS926, while every
  lock and MTS check passed. On the LMK04828 the PLL2 phase-detector frequency sets the
  in-band noise: 5 MHz (N = 600) to 40 MHz cut the DAC clock jitter (10 kHz-20 MHz) from
  290 to 194 fs, more than the 272 fs calculated, all of it between 10 and 100 kHz. Split
  the phase noise into bands before changing tables, measure A-B-A with fresh loads per
  state, and re-check the timing null after a clock-table change.
- Check a synthesizer output's swing on a scope before cabling it into an MGT reference
  SMA input, against the range in the board's user guide (−0.5 to +1.3 V on one eval
  kit). If it was cabled without that check, keep the output off until the design sets
  a low output power.

## Bring a new overlay up safely

1. Build with PS-domain resets for every PS-visible slave (`pl_resetn0` synchronised
   on its clock). Make the first read an always-clocked ID or status register, then
   the clock status, and only then the RFDC.
2. Add a clock guard: read MMCM lock, fabric frequency counter and SYSREF counter
   before touching the RFDC. An AXI firewall in front of the PL slaves turns a hang
   into SLVERR. Linux handling of SLVERR may still be untested.
3. Echo each step to the console before running it:
   `echo "<3>STEP n: ..." > /dev/kmsg`. A UART capture then shows the last step
   before a hang. Logs in `/tmp` or on the network are lost with the board.
4. Run `--status-only` first: program the clocks, load the overlay, read status, no
   playback or capture.
5. Stage files on a data card or `/dev/shm`, not on a small root.

## Tones, sweeps and Nyquist zones

- **The Nyquist zone setting drives the TI calibration.** With zone 1 set, even-zone
  inputs show an interleave image at fs/2 − f_alias (SNR 42–50 dB, SFDR 23–43 dBc).
  With zone 2 set, the odd zones degrade the same way. Set the zone of the input
  (`XRFdc_SetNyquistZone`) and read it back. Calibration mode 2 is the default.
- **Calibrate and use in the same ADC calibration state.** Freezing the background
  calibration (`CalFreeze`) cut one load's repeat-to-repeat edge spread from 0.60 to
  0.08 ps sd. Frozen 1 s after each load, it baked in a per-load offset (6.6 ps sd over
  6 loads, 1.5 ps live); frozen after 20 s it was no better than live (0.9 ps). The
  frozen state moved the scope-to-ADC offset by up to 5 ps, so a trim made live does not
  hold frozen. Freeze only after at least 20 s, or keep it live.
- The ADC DSA sits ahead of the noise: the floor stays at the same dBFS/Hz, so each dB
  of attenuation costs a dB of SNR. Its 3 dB steps measured 2.94 dB (−0.53 dB at 27 dB).
- **DAC NRZ or mix-mode by band.** At 10 GS/s mix-mode (Nyquist zone 2) overtook NRZ at
  4.85–4.97 GHz on two cards, about fs/2, and kept 5–11 GHz usable: −11 to −28 dBm at
  40.5 mA, where NRZ fell to −40 to −63 dBm from 9.5 GHz up. Use NRZ below fs/2 and
  mix-mode above.
- Check an NCO's sign with a known tone: on one DDC a −312.5 MHz NCO put 349.5 MHz at
  +37.0 MHz (out = in + NCO) at every decimation factor.
- A constant HD2 at every level is the generator's own harmonic. Use a filter, or
  report SFDR as limited by the source.
- Give levels relative to ADC full scale and state the full scale at the generator.
  Say whether cable loss is de-embedded; usually it is not. Check the bench cables on a
  VNA first (`references/measurements.md`), and set each result next to its expected
  value with a verdict (`engineering-project`).
- Use bin-centred (coherent) frequencies. For very low frequencies, play a repeated
  table and capture phase-aligned; the native coherent floor is set by the table and
  frame lengths.
- Plots use linear frequency axes unless the user asks otherwise.

Read `references/measurements.md` for the loopback, sweep, MTS and fault-finding procedures.

## MTS

- Auto MTS latency can change between reloads (for example ADC 440 or 444, a 1.6 ns
  step at 2.5 GS/s). Measure several warm reloads, then set **fixed targets** above the
  largest auto value (seen: ADC 448 / DAC 432 against auto 440–444 / 416).
- MTS readback does not show every step. A common 0.30 ns step was seen only on
  loopback tones and pulses. Confirm alignment with a measurement, not only the API.
- Each MTS call is a separate synchronisation. When comparing two implementations
  (Python vs C), compare each whole latency/offset signature against several runs,
  not one call against one call.
- The MTS status is a bit mask: 8 is a marker mismatch, 0x20 target low (0x28 both).
  A mismatch on every load of a new DUC build is usually the FIFO map (see Traps).
- GTY lanes are outside MTS (Traps). An on-board RF-ADC can replace the scope as the
  reference of their closed-loop trim: about 7 s per trim; tolerance 1 ps with 32
  repeats held 1.5 ps sd over 6 loads (scope-checked), against 3.1 ps sd at 3 ps with
  8 repeats.

## PYNQ software stack

- Upstream PYNQ v4.0.0 `xrfdc` builds against embeddedsw xilinx-v2020.2 (rfdc v8.1).
  It predates DFE parts, has no MTS bindings, and its cffi structs lack `Name` and
  `LinkCoupling`, so it cannot be relinked to rfdc v13. Some board images do not
  install `xrfdc` or `xrfclk` at all.
- Choices: small C helpers built against the current rfdc (Nyquist zone, DAC setup,
  MTS), or rebuild `xrfdc` against rfdc v13: update the structs, have the config
  parser fill master tiles and coupling, add MTS, data-scaler and coupling wrappers.
- Prove a cffi port with a compiler layout probe over every struct, plus a negative
  control (change one field width; the probe must fail). Validate on the board:
  tile layout, PLL lock, StartUp/CustomStartUp to state 15, Nyquist zone round trip,
  DAC current readback, fixed and auto MTS identical to the C helper, one loopback.
- Clock helpers need `gpiod` v2 and `spidev` in the PYNQ venv.

## Board ownership and teardown

- **One writer per board.** Take an atomic lock before any board session and remove it
  after teardown:
  `( set -o noclobber; echo "<task> $(date -Iseconds)" > <lockfile> ) 2>/dev/null && echo acquired`.
  Do builds and offline tests first, and hold the lock only for the board session.
- Teardown: stop playback, read DAC busy=0 and fault=0, disable the blocks, stop DMA,
  verify generator RF OFF over SCPI, check that no test process is left, delete your
  overlay firmware file, release the lock.
- Is the board also the network hop to the instruments (scopes or supplies reached
  through its LAN port)? Then switch their outputs off and read them back before you halt
  the board. After the halt nothing can be read or switched remotely. Tell the user which
  front-panel switches are left.
- Board access and instrument settings change between sessions: re-identify them at
  the start of each session (`*IDN?` gives model and serial). Trust the reply over an
  inventory: a scope listed as the 63 GHz model answered as the 33 GHz one.
- **Shared instruments.** Before you send SCPI to an instrument or ask for its cables to
  move, find out who uses it (cables in photos of the bench, other sessions' locks and
  threads) and ask that session; it sends nothing to the instrument until you tell it
  the cables are back. Give the user a move table (from, signal, to), a list of what
  stays, and photos marked at both cable ends, board and instrument, in matching
  colours. Before its next run the owning session re-checks its cabling with one test
  tone per channel.
- **Powering a card off** when the user asks: check that no lock or test job is active,
  stop the services, `sync`, remount every file system read-only (root, data, SD card),
  then switch the supply channel and its main output off over SCPI and check that SSH
  no longer answers. A supply reachable only through the card cannot be switched on
  again remotely: tell the user how to restore power and how long the boot takes.

## Traps

| Symptom | Cause | Cure |
|---|---|---|
| SSH and ping die during overlay load; console silent; later RCU stalls and an mmc "Timeout waiting for hardware interrupt" | CPU stuck on an AXI read to an unclocked or reset-held slave | Power-cycle. Check the tile-PLL reference path, then the resets (next row). Add the trace, guard and status-only run before a retry |
| First AXI read hangs in a design derived from another project; the vendor example works | `proc_sys_reset` `aux_reset_in` tied to constant 0 while `C_AUX_RESET_HIGH=0` (active low): `peripheral_aresetn` is held low forever | Tie aux inactive, drive the reset from `pl_resetn0`, set `dcm_locked=1`; read the generated reset polarity params |
| PYNQ: "<name>.bit is not a valid input" | A same-stem `.xsa` beside the `.bit` makes PYNQ treat the bitstream as an XSA | Launch from a folder holding hard links to the `.bit`/`.hwh` pair only |
| Overlay load fails only over non-interactive SSH | XRT environment not set in non-login shells | Source the XRT/PYNQ environment explicitly in the remote command |
| "Overlay is not downloaded" on `allocate` | PYNQ 4 needs a loaded overlay before allocation | Load the overlay first |
| Root filesystem fills during a test campaign | Each overlay download writes `/usr/lib/firmware/<overlay>.bin` (~20 MB); the PYNQ metadata pickle can reach ~22 MB; pip caches | Require ≥60 MB free before loading; delete your own `.bin` at teardown; never pip-install or cache on a small root |
| One channel ~30 dB low with a high-pass shape; tile config reads the same as its neighbours | Broken balun ferrite core: no magnetising inductance, only winding capacitance couples | Rule out cable and receiver (known-good lead, second instrument), then inspect the balun; log a live level monitor while it is probed |
| PLL1 never locks on the external reference | Holdover forced by the vendor table, or no signal at the input | Release holdover; confirm the reference with a scope at the input |
| Interleave images (fs/2 − f, fs/4 ± f) at −35…−40 dBc in a loopback, rising 6 dB/octave; calibration mode and freeze change nothing | Burst playback: the ADC time-skew calibration needs a continuous signal (PG269: τ ≈ 0.4–1.7 ms) and a capture right after the burst starts sees it untrained; a "settle" with no signal does not train it | Keep the tone on continuously through the settle, freeze while it is on, and put one tone in each calibration mode's band; an ADC driven by a CW signal generator showed −70 dBc for the same image |
| Group delay from a phase slope and pulse arrival disagree by 5–8 ps on some channels | A constant phase offset between channels is dropped by a free-intercept slope fit but moves a pulse centroid | Compare like with like (same method, or synthesize the pulse through the measured response) before calling it a timing change |
| GTY lanes against the RF-DACs spread 12–17 ps p-p over reloads while DAC to DAC holds about ±2 ps (one board; 30 reloads of a later build: 31–36 ps p-p, σ 7–8 ps, DAC to DAC 5 ps p-p) | Each GTY lane's TX phase after buffer-bypass alignment lands differently per load (about ±7 ps); MTS does not cover the GTYs. The spread is continuous: no quantisation step showed in 30 loads | Measure the no-reload floor first; re-trim the TX phase interpolator (TXPIPPM) after every load when a few ps matter, closed-loop (next row). Above 16.375 Gb/s the PI is not available (UG578): a 20 Gb/s lane has no fine trim (17 ps p-p over 10 reloads) |
| Enabling the TX phase-interpolator override moves a GTY lane by tens of ps; a code sweep that wraps lands whole bits later (10 Gb/s) | The PI is a phase rotator, not an absolute setting: 64 codes per UI (1.59 ps per code, within 3.2 ps of a line, a few 1 ps backward steps). Override switched on after buffer-bypass alignment added +58 ps on one load; 127 → 0 came back 2 UI (202 ps) later | Trim closed-loop: measure, step along the shortest path, re-measure; never wrap. Leave the override disabled (the reset default) when not trimming. Against a scope reference this held every lane within ±2 ps over 30 loads (60 trims, 1–3 rounds, about 25 s per load with a slip check); about a third of the trims moved a whole UI net |
| After a rebuild the DAC-to-GTY delay is off by nanoseconds although every lock, alignment and MTS check passes | A new build changes the DAC pipeline delay (+5.5 ns between two builds; the design notes predicted 6.4 ns) | Re-measure the null (the DAC sample offset) for each build and give a bench agent that build's expected values |
| A cable carries another DAC than the board's connector table says | The add-on board's map was wrong at one of the two jacks checked | Map by signature before trusting the table (`references/measurements.md`, DAC measurements) |
| Pulse-edge timing shows ps-level jitter that follows the duty cycle | AC coupling: the baseline wanders with the duty cycle, and a fixed threshold turns that into timing error (2.4 against 0.33 ps rms on one capture) | Time each edge at that pulse's own 50 % level, from its local low and high |
| An RF-ADC VCM pin reads 0 V while its tile runs (one third-party RFSoC card) | The build uses AC coupling: VCM read 0 V on the AC-coupled overlays and 0.70 V on every used pin once the ADCs were set to DC coupling (`Link_Coupling` 1) | Measure VCM with a DC-coupled build before calling a buffer dead. Map the pins by ball: on a dual tile the vendor's net labels gave the second pair another tile's number |
| Two consecutive MTS runs give different offsets | Normal: each sync is separate | Compare signatures across several runs; use fixed targets |
| A DAC setting is accepted and reads back, yet the output does not change: inverse sinc (reads back 0), QMC gain and offset, coarse delay | The build uses the bypass (raw) DAC datapath, which skips those blocks | Prove a setting by measurement, never by readback; these need a DUC datapath build. The ADC coarse delay does work in a raw capture: one sample per code (400 ps at 2.5 GS/s) within 1 ps, other inputs untouched |
| DAC MTS fails with status 8 ("SysRef capture mismatch") on every load of a DUC build whose I/Q pairs feed only blocks 0 and 2; the old bitstream syncs under the same runtime | The HWH lacks the DAC FIFO-enable fields, so the rfdc v13 Python binding falls back to slice availability and checks markers on FIFOs that carry no stream. PYNQ binds the RFDC lazily from its own IP description; `ol.ip_dict` after download is a different copy, so editing it changes nothing | Derive `C_DAC_Fifo<tile><block>_Enable` from the HWH's DAC AXI-Stream ports and update `ol._ip_map._description["ip"]["rfdc"]["parameters"]` just before the first RFDC access; check `FifoEnable` in the bound driver. Status 0 on 5/5 loads after the fix. A second board (another RFSoC part, unchanged bitstream) synced 10/10 loads with the same runtime fix. Run the old bitstream under the new runtime first to split a driver fault from a build fault |
| A 20 Gb/s GTY eye is closed while 10 Gb/s is clean (0 errors in 62 Mbit) | Channel loss: an add-on SMA card lost 2.1/5.5/11.4/22.3 dB at 2.5/5/7.5/10 GHz on good cables; with lossy everyday cables the same path read 2.7/7.4/15/29 dB | Check the cables on a VNA, then measure the channel from a 10 Gb/s step response. Expose TX emphasis (`TXDIFFCTRL`, `TXPRECURSOR`, `TXPOSTCURSOR`) as registers so it can be swept without a rebuild; over 20 dB at Nyquist is beyond TX emphasis alone (the best FFE opened a 6 mV eye; `references/measurements.md`) |
| A clock card's lock LEDs stay dark although every PLL reads locked over SPI | The clock script left an LMX2594 MUXout pin in SPI readback (`R0` `MUXOUT_LD_SEL` = 0) after its read-back | Switch MUXout to readback only around the SPI reads and restore `MUXOUT_LD_SEL` = 1 (lock detect) afterwards; the lock LEDs then light |

## Files

| File | Read when |
|---|---|
| `references/measurements.md` | Planning or running tone, sweep, loopback, MTS or crosstalk measurements, writing acceptance criteria, or chasing a single bad channel |
