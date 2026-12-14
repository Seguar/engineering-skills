# Board bring-up and functional validation

## Identity before action

Use a project-private inventory of the intended board and endpoints that must remain
untouched. Discover interfaces, routes, ARP and newly attached USB devices before using
credentials. Keep discovery bounded to the user's network; do not scan broad institutional
networks to compensate for missing physical connectivity.

A generic hostname or default address may identify another running PYNQ system. Images
can share SSH host keys; a vendor USB ID can identify many boards. Require consistent
board/model from DT, architecture, FPGA part and USB/network association. Record enough
context to prevent a later agent from using a similarly named SSH alias for the build
machine.

For serial: identify the newly attached adapter relative to a baseline, preserve other
ports and applications, select the documented baud/framing and avoid reset-control-line
changes or BREAK. Open/capture first, confirm readiness, then ask the user to reset if
needed. Do not say "press now" while the capture process is merely being launched.

First power-on of a new board: match the PCB revision to its schematic, set the
supply voltage and current limit from the vendor documentation for that revision, check
heatsink and fan, and leave RF, PCIe and other loads off for the first SD boot. Map the
boot-mode switches to logic levels and photograph the final setting. A vendor schematic
note on switch polarity can be inverted, and a wrong code can select JTAG boot, so the
board stays silent. After the first boot, read the latched mode (Zynq UltraScale+:
`devmem 0xFF5E0200`, BOOT_MODE_USER, low nibble against the UG1085 table) and record the
mapping as physical up/down per pole.
Switch off if the supply stays in current limit, the fan does not run or the board heats.

For Ethernet: inspect carrier before DHCP troubleshooting. Separate DHCP addresses from
static fallback aliases and avoid duplicate defaults across boards. Use a verified numeric
address for initial access; renaming a host neither assigns an IP nor enables mDNS.
Do not alter routes, addresses or DHCP policy without task authorization. A board on a shared
(non-isolated) network with factory credentials is the user's call: record the exposure
and ask, then follow their decision (a shared test board may keep factory passwords on
purpose). Install scripts that detect the distribution can reject PYNQ's
`ID=pynqlinux` (a VPN client's `install.sh` did); use the vendor's apt repository for
the underlying Ubuntu release. PYNQ kernels may lack nf_tables, so such a client's
netfilter warning can be harmless there. Reach the board by a stable name, since DHCP
addresses change.

## Read the actual boot stage

| Observation | What it establishes; useful next check |
|---|---|
| UART opens but receives no bytes | Adapter access only. Verify board power, connector and capture timing; silence is not proof of hardware failure. |
| U-Boot identifies CPU/board and reads SD | Bootloader and medium work to this point; inspect FIT selection and hashes. |
| Invalid saved environment, then fallback continues | A warning may be nonfatal. Follow subsequent output rather than treating the first error word as the cause. |
| `Starting kernel ...` only | A handoff message, not proven Linux execution. Check kernel format/load, boot arguments, UART and early console. |
| Linux banner plus early console | Kernel execution is proven; use the last completed stages and neighboring driver code to locate candidates. |
| Last line names a PL interrupt controller | Inspect DT/hardware/boot-time FPGA configuration. The next MMIO access to nonexistent fabric is a plausible cause, not proof from the line alone. |
| Root mounted and login works | OS boot verified. PYNQ programming, allocation and notebook execution are separate checks. |

Board-port traps seen on a first boot:

- Root device detected `(ro)` and the kernel panics mounting root rw (EROFS, -30): the
  microSD socket's write-protect pin floats. Add `disable-wp;` to the SD controller node
  in the board's device-tree source; a patched `system.dtb` on the FAT partition is a valid
  one-off test, but the fix belongs in the board source for the next release.
- U-Boot's DRAM line can count only the low DDR bank; check `MemTotal` in Linux before
  calling memory missing.
- No MAC stored in EEPROM or environment gives a random MAC each boot; pin one before
  relying on DHCP reservations or ARP-based identification.
- The RTC and clock may be far off and NTP unsynchronised; fix time before TLS, apt or
  log correlation.
- Each boot medium (microSD image, eMMC install) has its own SSH host keys. After a switch,
  a stale `known_hosts` entry raises a "host key changed" alarm that is not an attack and
  not a reason to accept blindly: confirm the booted medium (`findmnt /`) over a channel
  pinned to the expected key, keep one pinned `ssh_config` / `known_hosts` per medium, and
  back up `known_hosts` before replacing an entry.
- A small eMMC root fills on its own: `apt-daily` rebuilds the package caches (about
  90 MB on Ubuntu 22.04) and can push free space under an overlay-load margin. Turn the
  binary caches off (`Dir::Cache::pkgcache ""; Dir::Cache::srcpkgcache "";` in
  `/etc/apt/apt.conf.d/`), drop unneeded `deb-src` lines and `apt-get clean`; check
  `/var/cache/apt` first when root shrinks.
- A microSD used as a data card (board boots from eMMC) is missing after a cold power-on,
  with `Card stuck being busy` / `error -110 whilst initialising SD card`. Mount it with
  `nofail` so boot does not depend on it, and check `dmesg | grep mmc` after every cold
  boot. Trace one controller rebind with ftrace (`mmc:mmc_request_done`): CMD0 and the
  CMD8 echo answering, then every ACMD41 returning an OCR with bit 31 (power-up complete)
  clear, means the host, device tree and signal path work and the card's own controller
  is stuck in power-up. A soft reboot or rebind cannot clear it when the slot's VDD has no
  software switch (no bus-power control in the DT); power off, reseat, power on. If it
  recovers, read back a hashed test file before trusting it and keep no sole copies on
  that card. Commands, the reply table and the stress test (`scripts/sd_stress.py`)
  are in `references/sd-card.md`.

Use a one-time RAM boot-argument/DT test to isolate a suspected cause where supported.
Preserve root arguments, print the actual working DT/arguments, make the minimal change,
and verify it before handoff. Do not save temporary variables to persistent environment.
Read U-Boot's actual command help and boot-phase ordering; do not reuse commands blindly
across versions. For raw zImage/FIT/legacy images, verify the format and loader command.

Serial workers need bounded deadlines, live readiness/state, raw RX, a separate TX log
and a clean stop/port handoff. Parse the responses actually emitted: different commands
may print `Working fdt:` versus `Working FDT set to`. On a parser abort, inspect whether
the bootloader is still usable and resume safely instead of requesting repeated resets.
Do not open a second serial handle while an owned recorder still holds the port.

"RAM-only workaround" describes configuration persistence, not absence of storage writes:
normal Linux first boot may resize root, generate identity, create swap or update logs.
After a workaround succeeds, fix the source, rebuild the artifact and verify a normal
boot without manual intervention. Back up original boot files before a permanent repair.

## PYNQ functional gate

Choose checks for the actual advertised overlay, and stop on invalid metadata before
register access. For a small GPIO starter, useful checks are:

- Parse the installed bit/HWH pair; check exact part, IP names, addresses and ranges.
  Reject placeholder addresses; compare runtime dictionaries against the HWH address
  space. Clock configuration must use the real reference source and divisor selection.
- Program the matching overlay through the normal PYNQ API. A `download=False` parse
  proves metadata only. Do not use another board's bitstream even if the filename matches.
- Write a bounded set of output patterns, read actual hardware registers and restore
  data/direction in `finally`. Some output-slice `.read()` methods return a software
  cached value; some channel-level reads reject output mode. Use the proper register
  read and report the initial API exception separately if test usage needed correction.
- Sample input-only pins without driving them. Count samples and record whether a human
  physically actuated the controls; all-zero valid samples do not prove every input wire.
- PYNQ 4 refuses buffer allocation with "Overlay is not downloaded" until an overlay is
  loaded; load the matching overlay first, and do not count that error as a CMA failure.
- Allocate a representative buffer, write a known sequence, synchronize in both directions
  when applicable, compare, and free it even on failure.
- Authenticate to the actual Jupyter service, create one owned kernel, execute identity,
  version and a deterministic calculation, inspect the result and delete only that kernel.
- Repeat the relevant checks after normal reboot; recheck file hashes and persistent fixes.

Read back every PLL lock bit of a clock chip, not only the one a vendor script reports.
A vendor table can expect a reference input the board revision does not fit (check the
board photos against the schematic); a dual-loop chip then shows the second PLL locked
while the first is unlocked, so the converter clocks run from a free-running VCXO and are
not tied to the external reference.

Before chasing a reference lock, check the loop can lock at all. A vendor table may force
the first PLL into holdover with a manual DAC value, so it never tracks; release holdover
before judging it. Then sweep the DAC while counting a clock output on an analyser: if
the frequency does not move, the oscillator is a fixed TCXO/OCXO the chip cannot steer.
Measure its offset against the reference instead and correct it in analysis. Confirm
the reference actually arrives at the board connector (scope) before tuning registers.

## RF converter gate (RFSoC)

The short gate for an image release. The full converter method (clock tree, DAC
current, MTS targets, xrfdc, measurement procedures) is in the `rfsoc-bringup` skill.

- **Rails against the exact part.** A board sold for several RFSoC parts can set the
  converter rails for another family. Measure the ADC/DAC analog rails at their test
  points and compare with the exact device's DC table (DS926 for Gen3), not the
  schematic note. The DAC termination rail decides the allowed DAC current modes (PG269:
  fixed 20 mA at 2.5 V; 32 mA and VOP need 3.0 V). A vendor overlay can use a mode the
  board's rail does not allow; rebuild with a mode that fits.
- **Nyquist zone.** Set the RF-ADC Nyquist zone to the input's zone and read it back
  with the calibration mode. With the wrong zone the interleave calibration fails: an
  image spur near fs/2 − f_alias, SNR 10–20 dB lower and SFDR 20–40 dBc, in every zone of
  the other parity. A sweep across zones in both settings shows the mirror pattern.
- **Source harmonics.** An HD2 that stays at the same dBc at every input level is the
  generator's own harmonic. Put a low-pass or band-pass filter in before quoting ADC
  SFDR; quote noise-limited SNR without one.
- **RFDC clock source.** A design derived from another board must take each tile PLL's
  reference from the tile the clock chip really feeds (schematic), then distribute it.
  A tile with no reference leaves the converter and its fabric clock dead.
- **Low-frequency limit of a loopback.** The DAC waveform memory sets the lowest
  coherent sine (fs / memory depth) and the ADC capture length sets the bin spacing; go
  lower with repeat-table tones and phase-aligned captures. Quote the -3/-10 dB corners
  against each loop's own mid-band level and a "lowest detectable" frequency where every
  repeat clears both the noise and a playback-off control by a set margin (10 dB). One
  loop with a high-pass loss behind a transformer balun points at the balun: lost
  magnetizing inductance, such as a cracked ferrite core. Inspect it before blaming the tile.
- **External device clock.** A board whose clock chip runs from a fixed on-board
  oscillator cannot be disciplined by a 10 MHz feed. For an external clock, use the clock
  chip's distribution (Fin) path with its PLLs and VCO powered down. Rescale the dividers
  so the device clocks and SYSREF keep their rates. Measure one output with a counter
  before loading the overlay, and restore the stock profile on exit or abort. A software
  SYNC sets the divider epoch, so frequency lock alone does not give the same phase after
  a cold boot. Loss-of-signal detection may need another input mode, so it cannot gate a
  bipolar input.
- **Multi-tile sync (MTS) check.** Run it over every DAC-to-ADC loopback across many full
  reloads (clock chip, bitstream, clock lock), interleaving three modes per cycle: MTS
  auto, MTS with fixed latency targets, and no MTS as the control. In each reload send one
  short pulse on all DACs together (matched-filter arrival gives each loop's absolute
  latency) and a tone per loop (phase). Report two things apart: offsets between loops
  (against one reference loop; with MTS they repeat to a few ps, and their static part is
  cables and board paths unless the leads are calibrated) and the latency common to all
  loops. Auto targets can let the ADC latency flip by a few samples between reloads; a
  fixed target at or above the largest auto readback, checked on every clock profile in
  use, removes that. A sub-sample step common to all loops can remain that the MTS
  readback does not show: confirm it with the tone phase, and calibrate absolute latency
  per boot with one loopback pulse when it matters (ranging). Check a hung-looking run by
  its output files before killing it. Warm reloads do not cover cold power cycles.

## PL memory and transceiver gates

**Launching a test overlay from a script.** Under `sudo` a non-interactive PYNQ run can
fail with `RuntimeError: No Devices Found` before programming: the XRT environment of
the login shell is gone. Export `XILINX_XRT`, `LD_LIBRARY_PATH` and `PYTHONPATH` for the
board's XRT install and use `sudo -E`. PYNQ 4 can also reject the `.bit` itself
("is not a valid input") when a same-stem `.xsa` sits next to it; launch from a folder
holding only the verified `.bit`/`.hwh` pair, and hash-check that pair first.

**PL DDR (MIG) on a ported board.** A vendor PDF pin map can be wrong. Gate every memory
access on the calibration-done status and stop on a timeout. A sister board with the
same PCB family and a verified map (boundary scan, vendor example design) is the next
candidate; record the diff ball by ball. A pass means: calibration done; distinct
address tags written then read back on every address line in both polarities, including
the last aligned word; then several full passes over the whole aperture with an
address-dependent pattern, zero mismatches. Take the aperture from the HWH, not from the
datasheet. Throughput through CPU/MMIO is not the interface bandwidth; say which one
was measured.

**GTY/GTH loopback (PRBS).**
- Check each rate is reachable from the real reference and PLL before building:
  Vivado rejects some exact rates, and others need fractional feedback. Quote the
  part's speed-grade maximum from its datasheet.
- Before each dwell, inject one error on each TX in turn and confirm only the matching
  RX counter moves. This proves lane order and that the checker sees errors. Then reset
  the counters and start the dwell.
- A pass is lock on every lane, zero errors and zero sticky faults for the whole dwell
  (60 s PRBS31 is a practical gate). The zero-count 95 % BER bound is
  `-ln(0.05) / (rate x seconds)`. Soak the highest passing rate for longer before you
  call it margin.
- Label a failed rate by the first gate it failed (acquisition, injection, dwell) and
  keep each EQ setting tried. Run eye scans only on rates that passed the dwell.
- A rate that fails through a fixture: rerun it in the transceiver's near-end (on-chip
  PMA) loopback before you touch EQ. If every lane passes there at rates where the
  fixture loop fails, the fault is outside the transceiver core (connector, fixture,
  channel), and no setting inside the GT will fix it. Report both ceilings side by side.
- The GT eye scan is the receiver's internal statistical eye after equalisation; it is
  not an oscilloscope eye at a probe point. Say so next to the plot.
- Before powering a loopback or slot fixture, trace its power paths: a fixture rail can
  back-feed the board and bypass its power switch. Keep it unpowered when the test
  needs no fixture clock. End every run with TX inhibited and read back.

## Hard hang after an overlay download

No serial echo, no oops, and on the console an MMC "timeout waiting for hardware
interrupt" followed by RCU stalls: a CPU is stuck on an AXI access that never completes.
The usual cause is a slave or interconnect held in reset or without a clock. Find the
step before guessing: write each test step to `/dev/kmsg` at error level (or the serial
console), not to a file in `/tmp`, which the power-cycle loses. Do the first PL reads on
always-clocked ID and status registers, and only then the RF data converter. After each
power-cycle, re-run a known-good capture to show the board is undamaged. Fix the design
(see vivado-pynq) and ask the user before each run that may hang the board again.

Scope outputs narrowly. A GPIO test does not establish HDMI, FMC, RF converters, DMA or
interrupt support. A calculated clock is not an external measurement. A software test
can establish a service failed without proving why; capture its exact failure before
classifying or changing it.
