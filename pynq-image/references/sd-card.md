# microSD faults on a running Zynq MPSoC board

For a card that boots or mounts on one power-up and not on the next, or a slot that
mounts read-only. Diagnose from the board without unplugging anything first, then ask
for the one physical step that the evidence points to.

## Read-only slot at first boot

`mmcblk0 ... (ro)` followed by EROFS (−30) when root is mounted means the write-protect
pin floats on a microSD socket. Add `disable-wp;` to the SDHCI node: patch the DTB on
the card's FAT partition for a RAM-level test, then fix the BSP source and rebuild.

## Card no longer initialises

Symptom: `mmc0: Card stuck being busy! __mmc_poll_for_busy` and `error -110 whilst
initialising SD card`, then the mount is missing (with `nofail`, the board still boots).

1. **Reproduce without a reboot.** Unbind and bind the controller:
   ```sh
   echo ff170000.mmc > /sys/bus/platform/drivers/sdhci-arasan/unbind
   echo ff170000.mmc > /sys/bus/platform/drivers/sdhci-arasan/bind
   ```
   (`ff170000` is SD1 on ZynqMP; use the DT name of the slot.)
2. **Trace the commands with ftrace.** Dynamic debug is often not built in:
   ```sh
   cd /sys/kernel/tracing
   echo 1 > events/mmc/mmc_request_done/enable; echo > trace
   # unbind/bind as above, wait ~10 s
   cat trace > /path/sd_trace.txt; echo 0 > events/mmc/mmc_request_done/enable
   ```
3. **Read the init sequence:**

   | Reply | Meaning |
   |---|---|
   | CMD0 OK, CMD8 echoes 0x1AA | CMD/CLK/VDD reach the card; host, DT and signals work |
   | CMD5/CMD52 time out | Normal (not SDIO) |
   | ACMD41 R3 = 0x40FF8000 repeated, bit 31 never set | The card's own controller is stuck in power-up |
   | No reply to CMD0/CMD8 | Socket, VDD, level translator or card detect: check the hardware path |

4. **Check whether software can cut the card's power.** Look in the DT for a vmmc
   regulator, `has-power` or a bus-power MIO. If there is none, **a soft reboot cannot
   clear a latched card**, because VDD never drops. Say so before the user tries a
   reboot.
5. **Optional extra evidence:**
   - Read the SDHCI PRESENT_STATE register (CMD and DAT lines idle-high, card inserted)
     and the MIO bank voltage (1.8 V bank plus `no-1-8-v` means a level translator to a
     3.3 V card).
   - A long raw ACMD41 poll (tens of seconds) separates "slow card" from "stuck card".
6. **Physical step:** a clean power-off, reseat, power-on. If it still fails, try the
   card in a PC reader and a known-good card in the board.

## After recovery: stress test before trusting the card

Run `scripts/sd_stress.py` as root on the board. It never writes existing files: test
files live in `<mount>/.sdstress` and are removed at the end. The controller re-init
phase unmounts the card, so stop anything that uses it first.

```sh
sudo python3 sd_stress.py --out /dev/shm/sdstress --dev /dev/mmcblkN --part /dev/mmcblkNp1 \
     --mnt <mount> --ctrl <sdhci-device> --cycles 50 --passes 2 --minutes 20
```

`--dev`, `--part`, `--mnt` and `--ctrl` have no defaults: take them from `lsblk`, `findmnt`
and the slot's DT name (`ff170000.mmc` is SD1 on ZynqMP). The card must not hold the
running root file system.

| Phase | What it does | Pass |
|---|---|---|
| A | N unbind/bind re-inits, hash of three raw regions each time | 0 failed cycles |
| B | Fill free space with seeded pseudo-random files (fsync), drop caches, verify; P passes | 0 bad files |
| C | Random 4 KiB pwrite+fsync and O_DIRECT reads in a 512 MiB file against a RAM shadow, T minutes, then a full verify | 0 mismatches |
| D | Existing-file SHA-256 unchanged, `e2fsck -fn` clean, kernel log scan | 0 changed, rc 0, no errors |

A healthy old 8 GB SDHC card gave: re-init 0.05–0.10 s, write 8.7 MiB/s, read
19.8 MiB/s, 4 KiB fsync p50 5.6 ms and max 1.5 s. Second-long fsync stalls are SD
garbage collection, not a fault.

## Advice to give

- One latch at cold power-on, then a clean stress test: the card works, but it can
  latch again. Keep it as scratch only, keep no sole copies on it, and replace it with a
  current A1/A2 card.
- After each cold boot, check `dmesg | grep mmc0`.
