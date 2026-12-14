#!/usr/bin/env python3
"""Non-destructive stress test of a mounted SD card on a Linux board. Run as root.

Phases
  A  re-init: unmount, N x (unbind/bind the SDHCI controller, wait for the card,
     hash three fixed raw regions, compare)
  B  fill/verify: fill free space with seeded pseudo-random files (fsync each),
     drop caches, verify; P passes
  C  random 4 KiB pwrite+fsync / O_DIRECT pread in a 512 MiB file against a RAM
     shadow for T minutes, then a full verify
  D  existing-file hashes unchanged, e2fsck -fn, mmc/ext4 kernel messages
Existing files are never written. Test files live in <mnt>/.sdstress and are removed.
Standard library only. Example:
  sudo python3 sd_stress.py --out /dev/shm/sdstress --dev /dev/mmcblkN \
      --part /dev/mmcblkNp1 --mnt <mount> --ctrl <sdhci-device>
--dev, --part, --mnt and --ctrl are required (ZynqMP SD1 is ff170000.mmc).
"""
import argparse, hashlib, json, mmap, os, random, statistics, subprocess, time
from pathlib import Path

CHUNK = 4 << 20
FILE = 512 << 20
RESERVE = 200 << 20
A = None      # parsed arguments
LOG = None


def log(msg, **kv):
    line = json.dumps(dict(t=round(time.time(), 3), msg=msg, **kv))
    print(line, flush=True)
    LOG.write(line + "\n"); LOG.flush()


def sh(*cmd, check=True):
    return subprocess.run(cmd, check=check, capture_output=True, text=True)


def drop_caches():
    os.sync()
    Path("/proc/sys/vm/drop_caches").write_text("3\n")


def pct(xs, q):
    if len(xs) < 2:
        return xs[0] if xs else 0.0
    return statistics.quantiles(xs, n=100, method="inclusive")[q - 1]


def prng(seed):
    r = random.Random(seed)
    return lambda n: r.randbytes(n)


def blk():
    return Path(A.dev).name


def host():
    return blk().replace("mmcblk", "mmc")


def dmesg_lines():
    return sh("dmesg").stdout.splitlines()


def kmsg_errors(since):
    keys = (host(), blk(), "EXT4-fs error", "I/O error", "Buffer I/O")
    return [l for l in dmesg_lines()[since:] if any(k in l for k in keys)]


def test_dir():
    return Path(A.mnt) / ".sdstress"


def hash_existing():
    h, td = {}, test_dir()
    for p in sorted(Path(A.mnt).rglob("*")):
        if p.is_file() and td not in p.parents and "lost+found" not in p.parts:
            d = hashlib.sha256()
            with open(p, "rb") as fh:
                for b in iter(lambda: fh.read(1 << 20), b""):
                    d.update(b)
            h[str(p)] = d.hexdigest()
    return h


def card_present():
    devs = os.listdir("/sys/bus/mmc/devices")
    return any(n.startswith(host() + ":") for n in devs) and os.path.exists(A.dev)


def raw_regions():
    size = int(Path(f"/sys/block/{blk()}/size").read_text()) * 512
    return [(0, 4 << 20), (size // 3 & ~0xFFFFF, 4 << 20), (size - (4 << 20), 4 << 20)]


def raw_hash(regions):
    d = hashlib.sha256()
    with open(A.dev, "rb", buffering=0) as fh:
        for off, n in regions:
            fh.seek(off); d.update(fh.read(n))
    return d.hexdigest()


def phase_a(cycles):
    log("A.start", cycles=cycles)
    sh("umount", A.mnt)
    regions = raw_regions(); ref = raw_hash(regions)
    drv = Path("/sys/bus/platform/drivers", A.driver)
    fails, times = 0, []
    for i in range(cycles):
        (drv / "unbind").write_text(A.ctrl)
        time.sleep(0.5)
        (drv / "bind").write_text(A.ctrl)
        t0 = time.monotonic()
        while not card_present() and time.monotonic() - t0 < 15:
            time.sleep(0.05)
        dt = time.monotonic() - t0
        if not card_present():
            fails += 1; log("A.cycle_fail", cycle=i, wait_s=round(dt, 2)); continue
        time.sleep(0.3)
        if subprocess.run(["findmnt", A.mnt], capture_output=True).returncode == 0:
            sh("umount", A.mnt, check=False)
        ok = raw_hash(regions) == ref
        times.append(dt)
        fails += not ok
        if not ok or i % 10 == 0:
            log("A.cycle", cycle=i, init_s=round(dt, 3), hash_ok=ok)
    sh("mount", A.mnt)
    log("A.done", cycles=cycles, fails=fails,
        init_s_min=round(min(times), 3) if times else None,
        init_s_max=round(max(times), 3) if times else None)
    return fails


def phase_b(passes):
    tot, td = 0, test_dir()
    for p in range(passes):
        td.mkdir(exist_ok=True)
        st = os.statvfs(A.mnt)
        nfiles = max(1, (st.f_bavail * st.f_frsize - RESERVE) // FILE)
        log("B.pass_start", p=p, files=nfiles, bytes=nfiles * FILE)
        ws, rs = [], []
        for i in range(nfiles):
            g = prng(1_000_003 * (p + 1) + i)
            t0 = time.monotonic()
            fd = os.open(td / f"fill_{p}_{i:03d}.bin", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
            for _ in range(FILE // CHUNK):
                os.write(fd, g(CHUNK))
            os.fsync(fd); os.close(fd)
            ws.append(FILE / (time.monotonic() - t0) / 2**20)
            if i % 4 == 0 or i == nfiles - 1:
                log("B.write", p=p, i=i, mib_s=round(ws[-1], 2))
        drop_caches()
        bad = 0
        for i in range(nfiles):
            g = prng(1_000_003 * (p + 1) + i)
            t0 = time.monotonic(); mism = 0
            with open(td / f"fill_{p}_{i:03d}.bin", "rb", buffering=0) as fh:
                for _ in range(FILE // CHUNK):
                    mism += fh.read(CHUNK) != g(CHUNK)
            rs.append(FILE / (time.monotonic() - t0) / 2**20)
            if mism:
                bad += 1; log("B.verify_fail", p=p, i=i, bad_chunks=mism)
        tot += bad
        log("B.pass_done", p=p, files=nfiles, bad_files=bad,
            w_mib_s=[round(min(ws), 2), round(statistics.median(ws), 2), round(max(ws), 2)],
            r_mib_s=[round(min(rs), 2), round(statistics.median(rs), 2), round(max(rs), 2)])
        for f in td.glob(f"fill_{p}_*.bin"):
            f.unlink()
        os.sync()
    return tot


def phase_c(minutes, size=512 << 20, bs=4096):
    td = test_dir(); td.mkdir(exist_ok=True)
    path = td / "random.bin"
    shadow = bytearray(prng(77)(size))
    with open(path, "wb") as fh:
        fh.write(shadow); fh.flush(); os.fsync(fh.fileno())
    drop_caches()
    rng = random.Random(5)
    buf = mmap.mmap(-1, bs)
    fd_w = os.open(path, os.O_WRONLY)
    fd_r = os.open(path, os.O_RDONLY | os.O_DIRECT)
    nblk = size // bs
    t_end = time.time() + minutes * 60
    nw = nr = bad = 0; lw = []; lr = []; last = time.time()
    while time.time() < t_end:
        for _ in range(64):
            b = rng.randrange(nblk); data = rng.randbytes(bs)
            t0 = time.monotonic()
            os.pwrite(fd_w, data, b * bs); os.fsync(fd_w)
            lw.append(time.monotonic() - t0)
            shadow[b * bs:(b + 1) * bs] = data; nw += 1
        for _ in range(64):
            b = rng.randrange(nblk)
            t0 = time.monotonic()
            n = os.preadv(fd_r, [buf], b * bs)
            lr.append(time.monotonic() - t0); nr += 1
            if n != bs or buf[:] != shadow[b * bs:(b + 1) * bs]:
                bad += 1; log("C.mismatch", block=b)
        if time.time() - last > 120:
            last = time.time()
            log("C.progress", writes=nw, reads=nr, bad=bad,
                w_ms_p50=round(pct(lw, 50) * 1e3, 2), w_ms_p99=round(pct(lw, 99) * 1e3, 2),
                w_ms_max=round(max(lw) * 1e3, 1), r_ms_p50=round(pct(lr, 50) * 1e3, 3))
            lw = lw[-20000:]; lr = lr[-20000:]
    os.close(fd_w)
    big = mmap.mmap(-1, CHUNK); full_bad = 0
    for off in range(0, size, CHUNK):
        os.preadv(fd_r, [big], off)
        full_bad += big[:] != shadow[off:off + CHUNK]
    os.close(fd_r)
    path.unlink(); os.sync()
    log("C.done", writes=nw, reads=nr, bad_reads=bad, full_verify_bad_chunks=full_bad,
        w_ms_p50=round(pct(lw, 50) * 1e3, 2), w_ms_p99=round(pct(lw, 99) * 1e3, 2),
        w_ms_max=round(max(lw) * 1e3, 1) if lw else None)
    return bad + full_bad


def main():
    global A, LOG
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, required=True, help="result folder (events.jsonl, e2fsck.txt, kmsg.txt)")
    ap.add_argument("--dev", required=True, help="whole card device, for example /dev/mmcblkN")
    ap.add_argument("--part", required=True, help="partition mounted at --mnt, for example /dev/mmcblkNp1")
    ap.add_argument("--mnt", required=True, help="mount point of --part (must be in fstab)")
    ap.add_argument("--ctrl", required=True, help="SDHCI platform device name (ZynqMP SD1: ff170000.mmc)")
    ap.add_argument("--driver", default="sdhci-arasan", help="platform driver of the controller")
    ap.add_argument("--cycles", type=int, default=50)
    ap.add_argument("--passes", type=int, default=2)
    ap.add_argument("--minutes", type=float, default=20)
    ap.add_argument("--phases", default="ABCD")
    A = ap.parse_args()
    A.out.mkdir(parents=True, exist_ok=True)
    LOG = open(A.out / "events.jsonl", "a")
    k0 = len(dmesg_lines())
    cid = {f: Path(f"/sys/bus/mmc/devices/{d}/{f}").read_text().strip()
           for d in os.listdir("/sys/bus/mmc/devices") if d.startswith(host() + ":")
           for f in ("manfid", "oemid", "name", "date")}
    log("start", card=cid, phases=A.phases)
    before = hash_existing(); log("existing_hashed", files=len(before))
    res = {}
    if "A" in A.phases: res["A_fail_cycles"] = phase_a(A.cycles)
    if "B" in A.phases: res["B_bad_files"] = phase_b(A.passes)
    if "C" in A.phases: res["C_bad"] = phase_c(A.minutes)
    if "D" in A.phases:
        after = hash_existing()
        res["D_existing_changed"] = sum(before[k] != after.get(k) for k in before)
        if test_dir().exists():
            test_dir().rmdir()
        sh("umount", A.mnt)
        fsck = sh("e2fsck", "-fn", A.part, check=False)
        sh("mount", A.mnt)
        res["D_fsck_rc"] = fsck.returncode
        (A.out / "e2fsck.txt").write_text(fsck.stdout + fsck.stderr)
    errs = kmsg_errors(k0)
    (A.out / "kmsg.txt").write_text("\n".join(errs) + "\n")
    res["kmsg_lines"] = len(errs)
    res["kmsg_errors"] = [l for l in errs if any(k in l.lower() for k in ("error", "stuck", "timeout"))][:20]
    log("RESULT", **res)


if __name__ == "__main__":
    main()
