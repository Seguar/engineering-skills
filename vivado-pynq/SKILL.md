---
name: vivado-pynq
description: >-
  Use Vivado, Vitis and PYNQ on a Linux build machine (an x86_64 host or VM) over
  SSH. Covers finding the tools, batch Tcl, device and licence checks, the PYNQ v4.0.0
  Docker image-build flow with AMD 2025.2 tools and EDF, external board ports,
  persistent logs and build evidence. Use for Vivado or PYNQ on the build machine,
  "build an overlay", "build the SD image", RFSoC tool checks, missing device
  support, or choosing the FPGA build machine. Load the project map for board
  details and engineering-project for shared-machine rules. For producing, diagnosing,
  validating or releasing an SD image, load pynq-image for the portable workflow.
---

# Vivado and PYNQ on the build machine

Run FPGA tools on the build machine (an x86_64 Linux host or VM, SSH alias
`build-host`), using SSH and batch commands. A coordinating machine of another
architecture (arm64, for example) does not run Vivado; it hands the work over.
Load the board's project skill for its design, constraints and publication rules.
For an SD image, also load `pynq-image`: it covers compatibility, final device-tree
invariants, board identity, physical validation, sizing and release gates across versions.

## Find the existing setup

Read the project map or your personal `CLAUDE.md`, and `~/.ssh/config`. They hold
the build machine's SSH alias, install paths and resource limits; keep addresses and
credentials there, outside this skill. Set `FPGA_BUILD_HOST` to that alias
(`build-host` in this skill) before using remote commands.

What your setup needs (record your values in the project map or personal `CLAUDE.md`):

| Item | Record |
|---|---|
| Build machine | SSH alias (`build-host`), OS, x86_64, cores, RAM, disk |
| Vivado environment | `<xilinx>/2025.2/Vivado/settings64.sh` (`<xilinx>` = the install root, for example `/tools/Xilinx`) |
| Vitis environment | `<xilinx>/2025.2/Vitis/settings64.sh` |
| PYNQ | `<work>/PYNQ`, tag `v4.0.0`, commit hash |
| RFSoC-PYNQ (RFSoC boards) | `<work>/RFSoC-PYNQ`, tag `v4.0.0`, commit hash |
| Docker | the `pynqdock` image; record its image ID before a build |
| Licence evidence | `<work>/licence-check/`: `check.tcl`, `check.log`, `console.log` |

Install a licence only at the user's request; do not repeat an installation or print
its contents. Out-of-context (OOC) synthesis passes per RFSoC part are the licence
evidence; read `check.tcl` and the per-part results in `check.log` for their exact
device and package selections. Those passes prove a small synthesis worked, not full
implementation, licensed IP availability, a working SD image or a boot on hardware.
An older board repository (a 3.x port, for example) is not a verified v4 port.

Recheck versions, free RAM/disk, running jobs and ownership before a heavy run:

```bash
ssh "$FPGA_BUILD_HOST" 'hostname; uname -m; free -h; df -h <work> <xilinx>; docker ps; ps -eo pid,etime,args | grep -E "[v]ivado|[v]itis|[b]itbake|[m]ake BOARDS"'
```

Inspect the progress notes of other sessions on the machine too: an empty process
list between campaign steps does not release a shared machine. The PYNQ build README
asks for at least 100 GB free; a full build takes hours. Check actual free space, not
disk capacity. Cap parallel jobs to what free RAM allows: on one 32 GiB build machine
about 6 implementation jobs fit, and 12 jobs plus a second concurrent run were killed
for lack of memory. When several sessions share the machine, check for about 10 GB
free memory and fewer than 4 running implementations before an implementation, and
use `-jobs 2` with `general.maxThreads 4`. Rebuild design variants one after another;
parallel variant rebuilds once hung a build machine by OOM for about 20 minutes, and
only a reset (with the user's OK) brought it back.

This skill grants no permission to resize, upgrade or reboot the build machine or to
stop other jobs: ask first.

## Batch Vivado and Vitis

On the build machine, source the verified environment in the same shell as the command:

```bash
source <xilinx>/2025.2/Vivado/settings64.sh
vivado -version
# Run inside the project's chosen run directory, after placing its Tcl there:
vivado -mode batch -source build.tcl -log vivado.log -journal vivado.jou
```

Source the Vitis environment for Vitis commands, and check the installed CLI
before choosing a flow; do not assume an older SDK/XSCT recipe matches 2025.2.

- Inventory the exact FPGA part with `get_parts` before building. Installed
  device support and a licence are separate checks.
- Record source commit, tool version, part, command, run directory and exit code.
  Inspect the log and expected outputs; Tcl may catch an error and still exit zero
  (a licence-check script that catches errors does exactly this, so inspect every
  PASS/FAIL).
- A successful implementation also needs timing and DRC review. Do not equate
  successful synthesis with meeting timing or a valid board pinout.
- Keep `.bit`, `.hwh` and any `.xsa` from the same design run. Match names and
  metadata expected by the board's PYNQ overlay flow.
- For a long run use the build machine's existing persistent job mechanism, or a named
  tmux session if installed. Save PID/session, logs and final exit status. Do not
  depend on a live SSH connection or launch a second copy after a disconnect.
- **The checked-in Tcl may not be what the board runs.** Before changing a
  deployed design, compare the repo's block-design Tcl with the deployed HWH
  (cells, IP settings, clocks, addresses). If they differ, recreate the block
  design from the deployed HWH (a small HWH-to-Tcl script, rebuilding any
  uncommitted custom RTL from its HWH ports and parameters), rebuild it unchanged
  first, and confirm cells, connections, addresses and timing match before you
  add anything.
- **Moving large PL buffers to the PS.** A Python MMIO read of a multi-MB PL
  RAM costs tens of ms (about 69 ms per 2 MB measured). An AXI CDMA in simple
  mode that copies the existing RAM into DDR through an HP port is the smallest
  change (about 1 ms per 2 MB) and leaves the capture logic as it is. Wait for the
  capture to finish before the copy, invalidate the cache per call, prove the DMA
  data bit-identical to the MMIO read on hardware, and keep the old image
  selectable. After the copy is fast, a per-frame search for the frame offset
  becomes the limit: if the offset is stable, reuse it and re-check it about
  once a second (this more than doubled the frame rate in one case).

## PYNQ version and board compatibility

Read these **on the build machine at the checked-out revision** before choosing a command:

- `<work>/PYNQ/sdbuild/README.md`: Docker invocation, mounts and prebuilt inputs.
- `<work>/PYNQ/sdbuild/BUILD_SYSTEM.md`: board `.spec`, `edf.env`, XSA and EDF ports.
- The selected board repository's README, Makefile and board specification.

The checked v4.0.0 tree uses Vivado/Vitis 2025.2 and AMD EDF (Yocto/bitbake) for
boot artefacts. PetaLinux is no longer required by this flow. Older v3.1 web
guides describe 2024.1 and PetaLinux; do not mix their commands into v4.
The upstream [v4 build documentation](https://github.com/Xilinx/PYNQ/blob/v4.0.0/sdbuild/README.md)
is a reference; the local revision remains the build authority.

The v4.0.0 PYNQ tree has built-in `ZCU104` and `VCK190` board directories.
An RFSoC or custom board needs its own compatible board directory; the presence
of another board repository does not prove it is compatible. Use `BOARDS` and,
for an external port, `BOARDDIR` as the local build system specifies. A v4 board
port requires matching `.spec` and `edf.env`; inspect its bitstream, XSA, device
tree, DDR and clocks against the actual hardware.

## Docker image builds

Run on the build machine, from the chosen PYNQ checkout. Set `BOARD` to the verified
board directory name first, and `XILINX_TOOLS` and `PYNQ_DIR` to your paths. This
template builds the package and rootfs from source; use the local README's prebuilt
mode instead when appropriate.

```bash
export BOARD="${BOARD:?Set BOARD to the verified board directory name}"
export XILINX_TOOLS="${XILINX_TOOLS:?Set XILINX_TOOLS to the AMD 2025.2 install folder}"
export XILINXD_LICENSE_FILE="$HOME/.Xilinx"
cd "${PYNQ_DIR:?Set PYNQ_DIR to the PYNQ v4.0.0 checkout}"
docker run --init --rm --network host \
  -e XILINX_TOOLS -e XILINXD_LICENSE_FILE \
  -e BOARD \
  -v "$XILINX_TOOLS:$XILINX_TOOLS:ro" \
  -v "$XILINXD_LICENSE_FILE:$XILINXD_LICENSE_FILE:ro" \
  -v "$PWD:/workspace" \
  --privileged pynqdock:latest \
  bash -lc 'cd /workspace/sdbuild && make BOARDS="$BOARD" REBUILD_PYNQ_SDIST=1 REBUILD_PYNQ_ROOTFS=1'
```

Use a nonempty `BOARD` selected from the verified specification. Add an explicit
mount and `BOARDDIR` for an external board; host paths outside the checkout are
not automatically visible in the container.

- Tools stay on the build machine and are mounted at their original absolute paths;
  the container entrypoint sources their settings scripts.
- Mount a local licence path at the same path in the container. A licence server
  uses its existing server setting rather than a file bind mount.
- This flow needs privileged container operations for filesystem mounts and
  QEMU chroot; run it only on the build machine.
- If rebuilding `pynqdock`, follow the README's UID/GID build arguments to avoid
  output ownership surprises. An existing image is not a reason to rebuild it.
- Prebuilt mode expects matching tarballs in `sdbuild/prebuilt/`; files merely
  present elsewhere (a shared `<work>/prebuilt` folder, for example) are not
  automatically picked up.
- Preserve `sdbuild/edf-cache/` for repeat builds. `make clean` removes build and
  output directories; do not use it to diagnose a failure without checking what
  would be lost. Keep separate output/run folders when possible.

## Traps and evidence

| Symptom | Check and cure |
|---|---|
| `settings64.sh` missing | Install layouts differ: version-first `<xilinx>/2025.2/Vivado` or product-first `<xilinx>/Vivado/2025.2`. Verify with `ls`. |
| Device missing | Check installed parts before changing anything. A batch `xsetup -b Add` can refuse an existing install; inspect the install log and plan a supported modification/reinstall only when requested. |
| Container reports no licence | Check its environment and mount visibility without printing the licence; a host-side pass does not prove container access. |
| Old board script invokes PetaLinux | It may be a v3 board port. Read its requirements and port deliberately rather than treating it as v4-ready. |
| Board hangs on the first AXI read after download | Check every reset input tied to a constant against its polarity parameter. A `proc_sys_reset` with `aux_reset_in` tied to 0 while `C_AUX_RESET_HIGH=0` holds `peripheral_aresetn` low forever, so interconnects and AXI-Lite slaves stay in reset. Drive the reset from `pl_resetn0` through a synchroniser and tie aux inactive. Check RFDC tile clock sources against the schematic. An AXI Protocol Firewall on the HPM port turns an unanswered read into SLVERR. |
| Build machine unreachable after a reset | Its DHCP address can change. Reach it by a stable address in the SSH alias, with `HostKeyAlias` set to the old name so the known host key still matches; back up `~/.ssh/config` before the change. |
| Build finished but no usable image | Inspect the make status, board logs, image and boot artefacts. Then test boot separately on the intended board when authorized. |

Expected SD images and boot artefacts are under `sdbuild/output/`; hash delivered
files. Report what was tested, command/revision, result, what it proves and the
next unresolved step.
