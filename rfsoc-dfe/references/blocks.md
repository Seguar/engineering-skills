# DFE blocks: test recipes

Test recipes for each hard block, written for PYNQ 4.0.0 and Vivado 2025.2. Use them as
a template, not as a datasheet. Every recipe uses the PS DMA harness unless marked RF.

## Mixer (DUC/DDC) + channel filter (CCF): RF loopback

- **Setup:**
  - RFDC configured for real-to-IQ with 8× decimation: 2.5 GS/s gives 312.5 MS/s complex on a 312.5 MHz fabric clock.
  - Mixer uplink with CPS=1, one antenna, CCID 0 active.
  - CCF non-switchable, 16-bit I/Q, with a single nonzero tap at first so the gain is known.
  - DAC tones selectable from Python; a TUSER[0] pulse every 16 clocks.
- **Checks:**
  - Each tone lands on its exact FFT bin after the NCO shift.
  - Gain is within ~0.03 dB of the FIR prediction.
  - With two simultaneous tones, the out-of-band one is rejected.
- **Expect:** two-tone rejection equal to the quantised-FIR prediction.

## Equalizer (DFE_MATRIX_FIR)

- **Setup:** one complex channel at 100 MS/s with four complex taps. Run three filters: identity, delayed complex gain, and a shaped filter.
- **Acceptance:**
  - Gain error ≤0.1 dB and wrapped phase error ≤1° at five frequencies.
  - Impulse and step responses within 2 LSB.
- **Expect:**
  - A latency that matches the delay register.
  - 0 LSB on impulse and step, once the imaginary-tap sign is right (see Traps in SKILL.md).

## Standalone FFT (DFE_FFT)

- **Setup:** 256-point complex tone at bin 37.
- **Trap:** the raw output is two padded 32-bit lanes per bin in **bit-reversed** address order. Reorder before comparing.
- **Expect:** an exact match to AMD's fixed-point model on every bin after the reorder.

## OFDM DL→UL (DFE_FFT ×2)

- **Setup:** one 20 MHz NR carrier at 15 kHz spacing, 2048 points, 1272 active subcarriers, 30.72 MS/s, two antenna lanes.
- **Traps:**
  - Configure frame routing after activation, or the driver's operational-state assertion fires.
  - Requesting DL deactivation right after UL deactivation can swallow the frame pulse UL needs. Wait for each transition.
- **Expect:** 0 differences from AMD's model on every complex value; report the QPSK round-trip EVM next to it.

## PRACH (DFE_PRACH)

- **Setup:**
  - A 1024-sample replay buffer carrying an NR short preamble.
  - CC 0 at 15.36 MS/s in one of 16 TDM slots.
  - A −3.84 MHz NCO and ×4 DDC.
  - Separate activation, update and frame triggers.
  - Capture timestamps every valid beat.
- **Expect:**
  - The output rate the configuration sets (3.84 MS/s, 64 clocks per output here).
  - A preamble delay within ±1 sample of the prediction.
  - Bit-exact output against AMD's model after a one-sample circular alignment.

## Resampler (DFE_PQ_DECIM / DFE_PQ_INTERP)

- **Setup:**
  - 2/3 decimator: 3072 samples in, 2048 out.
  - 2× interpolator: 1024 in, 2048 out.
  - Coherent tones at 79/N cycles per sample.
  - Reference: the PG392 bit-accurate C model.
- **Expect:** 0 code error against the C model after a fixed alignment (21 samples here); measure alias and image rejection with the coherent tones.

## NLF (DFE_NL_FIR) as a plain FIR

- **Setup:** Q1.15 constants +16384 and −8192 in two units with OUT_SCALE=0, giving y = 4x[n] − 2x[n−1].
- **Expect:** 0 code error on impulse and tone after the block's fixed latency (23 samples here).

## NLF as a DPD actuator, closed loop against a digital PA model

- **Setup:**
  - Two `xdfe_nlf` instances: the actuator, and a second NLF programmed as a PA model with compression and memory.
  - Actuator: 16 delays, two 256-entry complex LUTs, 32 terms, envelope powers through 4, total order through 5.
  - Python fits the inverse from training captures.
  - The evaluation frame is held out: 160 QAM subcarriers, 10.3 dB PAPR.
- **Actuator checks:**
  - Both LUT banks and the live bank edges give 0 code error.
  - A fabric bank switch takes effect 17 clocks later.
- **Report:** worst ACPR, NMSE and EVM on the held-out frame with DPD off and after each iteration.
- **Limit:** a digital PA is not a real amplifier. Never claim linearisation of real hardware from this test.

## CFR (DFE_CFR, pc_cfr 8.0)

- **Setup:**
  - One 20 MHz carrier at 100 MS/s; 64 random-phase symbols of 4096 samples, 262,144 samples in total.
  - Three peak-cancellation stages, with an optional window-CFR stage.
  - Threshold 6.02 dB above the input mean power.
  - The pulse is quantised to Q14 and packed into four phase banks.
  - A constant-envelope pilot checks that sub-threshold samples pass unchanged.
- **Acceptance:** CCDF within ±0.8 dB of the model, a 0.01% tail cap, EVM within a band around the model, ACLR ≥35 dB, sub-threshold error ≤3 counts.
- **Expect:** bit-exact output over three reloads of each mode. Report the peak PAPR before and after, the EVM and the ACLR.
