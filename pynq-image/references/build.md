# Compatibility and build

## Version selection

Observed at these tags: PYNQ v3.1.2 uses AMD tools 2024.1 and PetaLinux; v4.0.0 uses
2025.2 and EDF and removed the older Zynq-7000 SD-image path. These are examples tied to
those releases, not permanent defaults. Recheck the selected tag's `sdbuild/README.md`,
build-system notes, Makefile and board files. Do not apply PetaLinux instructions to an
EDF build.

Prefer an x86-64 build host/container for the AMD toolchain. A machine coordinating the
work need not share that architecture. Check memory, disk, active jobs and ownership.
Reuse installed compatible tools; do not modify other projects or shared host resources.

Record a small manifest: PYNQ/board commits, family/part/revision, tool settings paths,
container image ID, prebuilt URLs and SHA256, runtime dependency commits and chosen
peripheral scope. Tool settings and private machine addresses belong in project memory.
Do not put licensed installers, signed download URLs or credentials in the port.

## Downloads and dependencies

Use the vendor's authorized download flow and reuse the authenticated session. A browser
can expose an active final transfer URL even when its completed-download list is empty.
When the supported interface exposes that URL, a private resumable downloader may be
more reliable than repeating large browser transfers. Keep the URL out of logs and Git;
do not bypass sign-in, terms or access controls. Do not launch duplicate authenticated
browsers or copy credential databases as a default retry strategy.

Stage installers and public rootfs/SDIST inputs separately. Verify exact byte size and
vendor checksum before installation; record SHA256. Respect an existing bandwidth cap.
An installer UI disappearing is not proof of download or installation completion.

Pin dependency Git revisions where upstream build steps clone moving default branches.
Record package versions; pinning the top-level tag alone does not imply bit reproducibility.
Leave tool installers/licensing to their authorized flow; the board port need only
consume compatible installed settings scripts.

## Port and image build

1. Read the selected revision's external-board convention: board specification, hardware
   build, BSP/DT additions, packages and overlay installation. Use a dedicated checkout.
2. Start from the exact part and official board preset if supported. Verify DDR, PS
   peripherals, clocks, pin interfaces and required AXI address regions against hardware.
3. Give IPs and external interfaces different names. Build matching bit/HWH/XSA, with
   setup/hold timing and DRC checks; retain logs and source hashes.
4. Inspect generated HWH with the bundled script. Also parse it with the **installed**
   PYNQ metadata frontend; static HWH correctness does not prove runtime interpretation.
5. Configure DT board additions explicitly. Do not assume a generic template selects the
   proper Ethernet PHY or console. Read the generated DTS and final embedded DTB.
6. In the applicable PYNQ 3.x flow, keep `PYNQ_BOARDNAME` and `FPGA_MANAGER` exported for
   all direct PetaLinux invocations as well as the Makefile-driven build. Check the
   actual recipe: `BB_ORIGENV` may be excluded from dependency signatures, so changing
   an environment variable can require a targeted device-tree clean/rebuild.
7. Use one persistent build job with logs, PID/session, phase and exit status. Preserve
   download/build caches; do not use broad clean commands to diagnose a small failure.
8. Validate the **final** FIT: kernel architecture, selected configuration, embedded DTB,
   board identity, RAM, UART alias/status/console, clock sources, PHY handle/address,
   and consistency of enabled PL nodes with boot-time configuration.

A generic upstream DT branch can add a PL interrupt controller absent from the design.
Linux's interrupt-controller initialization may touch that MMIO region before an overlay
is loaded and stall the CPU. For a manager-driven design use the intended polling/overlay
DT policy; for a static design configure the matching fabric before Linux. Do not merely
remove all PL nodes from a design that needs them, or copy another board's magic address.

## Host and container traps

| Symptom | Check and correction |
|---|---|
| Old tools hang during post-install tasks | Read process/log state and shared-library dependencies; provide the genuine required ABI, never a different-ABI symlink. Stop only owned stuck children and rerun the specific failed task. |
| BitBake cannot write a user-namespace UID map | Distinguish container restrictions from host AppArmor policy. Use a scoped build-container profile allowing the needed namespace operation rather than disabling host protection globally. |
| ARM chroot says `Exec format error` | Check binfmt support and interpreter architecture. A static ARM QEMU registration with flag `F` keeps the interpreter available across chroot/mount namespaces. Verify with an ARM `/bin/true` before resuming packages. |
| Environment-dependent DT unexpectedly changes | Check every invocation, including finalizers and packaging. Clean the affected cached recipe when its signatures ignore the environment. |
| A post-WIC exception is ignored by Make | Inspect expected output, fallback handling, partitions and boot contents. An ignored error is neither automatically success nor automatically failure. |
| Wrong runtime GPIO addresses despite valid HWH | Check placeholder values, IP/external-interface name collisions and exact metadata package revision; stop before MMIO. |
| Reported PL clocks differ by a constant ratio | Compare actual PS reference frequency and selected PLL against library defaults. Read DT/HWH/registers; preserve explicit clock overrides and test any version-guarded compatibility patch. |

Device-tree numeric clock cells use big-endian representation. Locate the actual clock
controller/property in the selected DT; do not assume a previous board's node path.

For deterministic patches, reject unexpected upstream source, preserve license notices,
make the patch idempotent and validate it before deploying. Re-test the corrected path;
changing a number until a test passes is not a diagnosis.
