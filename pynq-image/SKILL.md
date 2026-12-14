---
name: pynq-image
description: >-
  Build, port, diagnose and validate PYNQ SD-card images for a specified FPGA board.
  Covers release/tool compatibility, external board ports, Docker and ARM chroots,
  device-tree and FPGA-manager consistency, UART bring-up, metadata and clock checks,
  PL DDR and GTY PRBS / eye-scan board tests, image sizing, safe flashing and release
  artifacts, and microSD faults on a running board ("Card stuck being busy", -110, a
  read-only slot) with a non-destructive stress test. Use for "make a PYNQ image",
  "the SD card disappeared",
  "port PYNQ to this board", "stuck at Starting kernel", or "verify and publish the
  SD image". Use vivado-pynq for the build machine and licensed tool setup.
---

# PYNQ image production

Produce a board-specific image with evidence for the requested level of support.
Use the project's map for board facts and permissions. Use `vivado-pynq` when working
in its build environment, and `engineering-project` for shared-machine coordination.
Neither a successful build nor a patched running installation proves a clean image boots.

## Start with compatibility and scope

1. Identify the FPGA family, exact part/package/speed grade, board revision, DDR,
   boot medium, console UART and intended overlay. Separate required peripherals
   from interfaces outside this port's scope.
2. Select the newest **compatible** PYNQ release, not merely the newest tag. Read the
   selected revision's build documentation, supported-board list and recipes before
   choosing tools. Old community ports provide clues, not compatible binary artifacts.
3. Record source commits, tool versions, host/container architecture, dependency
   revisions and prebuilt input hashes. Keep each incompatible toolchain/build tree
   separate. Read [references/build.md](references/build.md) for the build procedure.
4. Reuse existing authorization. Installing licensed tools, accepting vendor terms,
   erasing a card and publishing externally require authorization in scope; this skill
   grants none. Do not repeatedly request an approval already given.

## Preserve the hardware/software contract

- Generate bitstream, HWH and XSA together from the selected tool release. Check setup
  **and hold** timing and DRC. Synthesis alone is insufficient.
- Keep internal IP instance names distinct from top-level external-interface names.
  Some metadata frontends resolve a colliding external port instead of the AXI core.
- Match boot-time DT nodes to hardware actually configured before Linux probes them.
  An enabled PL device is not safe merely because its address exists in the DT.
- Export board identity and FPGA-manager mode in **every** direct build, wrapper and
  packaging invocation. Environment-dependent recipe behavior can escape cache signatures.
- Inspect the **final FIT's embedded DTB**, not just an intermediate DT source. Assert
  expected identity, RAM, UART, PHY/addressing and PL policy. Do not copy a legacy
  interrupt-controller address, clock rate or PHY address to another board.
- Check actual PYNQ runtime addresses/ranges against HWH **before MMIO access**. Stop
  on defaults, mismatches or ambiguity. `scripts/inspect_hwh.py` provides read-only
  inspection and optional runtime-dictionary comparison; see its usage below. It does
  not replace exercising the installed metadata frontend.
- Derive clock calculations from the board's real reference source, PLL selection and
  divisors. Distinguish calculated rates from instrument measurements; do not hide an
  incorrect reference assumption by changing the hardware frequency.

## Bring up the intended board

Read [references/bringup.md](references/bringup.md) before console or live tests. For
RFSoC converter work beyond its short gate (clock tree, DAC current, MTS, xrfdc,
measurements), load `rfsoc-bringup`; for DFE hard blocks, `rfsoc-dfe`.

Record a positive identity tuple: device-tree board/model, CPU architecture, FPGA part
from matching metadata, and the selected network/USB association. Generic hostnames,
factory IPs, shared SSH keys and USB vendor IDs alone are not unique identity.

Arm and confirm the UART capture is ready **before** telling the user to press reset.
Leave other boards and consoles alone. Capture first; use a reversible RAM-only
U-Boot diagnostic when appropriate, without `saveenv`. A Linux boot can still write
root storage, expand partitions or activate swap even if the DT workaround is in RAM.

For PL DDR, transceiver (PRBS, eye scan) and script-launched overlay tests, use the
"PL memory and transceiver gates" section of the same reference.

Do not ask for another physical reset if a parser mismatch left a usable bootloader
prompt. Read the actual prompt, validate state and resume the prepared operation.

## Verification levels

| Claim | Required evidence |
|---|---|
| Build produced | Successful build exit, expected artifacts, versions, hashes, timing/DRC and final FIT checks |
| Boot verified | Console evidence reaches the expected Linux identity and usable shell/root filesystem |
| PYNQ functional | Matching overlay programs; safe supported I/O and allocation tests pass; authenticated Jupyter kernel executes; results survive normal reboot |
| Downloadable image verified | Exact packaged bytes flashed and read back, then fresh-booted; first-boot behavior and scoped functional checks pass |
| Published | Authorized source and assets uploaded; remote sizes/digests and public download checked; validation limits stated |

For GPIO, distinguish actual data-register readback from an API's software shadow.
Restore outputs/directions in `finally`; do not drive input-only pins. Input samples
are not proof of physical input actuation. Free allocations and delete only test-owned
Jupyter kernels. Choose equivalent meaningful tests for non-GPIO overlays.

A representative allocation test writes, synchronizes, compares and frees an allocated
buffer. A Jupyter page or HTTP redirect alone does not prove kernel execution. Document
failed units honestly; do not disable unrelated services solely to make status green.

## Package, flash and deliver

Read [references/images-and-release.md](references/images-and-release.md) for the detailed
procedure. Keep the original image while shrinking or sanitizing a separate candidate.
Use measured card capacity, not its marketing size. Filesystem shrink precedes partition
shrink and truncation. Verify filesystem consistency and exact image boundaries.

Flash the positively identified **whole device**, not a drive-letter directory. Flush
and read back exactly the image byte count; require matching SHA256. Use standard OS
elevation and consent; do not bypass it. On ambiguous device identity or denied access,
stop before writing and report the concrete blocker. Preserve resumable work.

Keep one writer per build tree, physical board and serial handle. Delegate coherent
remote-machine operations when needed, rather than a new helper for every status read.
Hand resources back explicitly; preserve a usable shell/bootloader state across handoffs.

Keep build-ready, copied, flashed, boot-verified and published states separate. Each
handoff records its input/output hashes, owner, logs and completion status. A task launch
or process exit is not a delivery result; confirm the artifact at its destination.

Publish only when requested. Build public images from clean offline inputs rather than
cloning a used board. If the requested acceptance gate is unmet, fix it or state the
blocker; an explicitly authorized intermediate prerelease must disclose what remains
untested. Never promote an installed-runtime test into an exact-image validation claim.

Report: what was tested, how, results, conclusion and remaining steps. Give the exact
artifact/release path and the unverified boundary without repeating the whole build log.

## Resources

| Resource | Use when |
|---|---|
| [references/build.md](references/build.md) | Choosing versions/tools, building a port, or diagnosing build/chroot/cache problems |
| [references/bringup.md](references/bringup.md) | Identifying a board, capturing UART, diagnosing boot, checking PYNQ runtime, the RFSoC converter gate (rails, Nyquist zone, clock source, low-frequency limit, external device clock, MTS check), boot-mode readback, a hard hang after an overlay download |
| [references/images-and-release.md](references/images-and-release.md) | Sizing/sanitizing images, flashing, delivery and authorized publication |
| [references/sd-card.md](references/sd-card.md) | A microSD that mounts read-only, stops initialising or must be proven before reuse: ftrace of the init, power-switch check, stress test |
| `scripts/sd_stress.py` | Non-destructive SD stress test on the board (re-init, fill/verify, random 4K, fsck); usage in `references/sd-card.md` |
| `scripts/inspect_hwh.py` | Inspect HWH identity, interface-name collisions and address regions; optionally compare saved runtime metadata |

```sh
python3 scripts/inspect_hwh.py design.hwh
python3 scripts/inspect_hwh.py design.hwh --fail-on-collision
python3 scripts/inspect_hwh.py design.hwh --runtime runtime.json
```

The runtime JSON can contain a PYNQ IP dictionary directly, or `ip_dict` and optional
`mem_dict`. Use `--owner` and `--manager` when multiple processing/address spaces make
an address ambiguous. A zero exit without `--runtime` is inspection, not a runtime pass.
