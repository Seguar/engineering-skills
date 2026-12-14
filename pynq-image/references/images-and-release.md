# Image sizing, flashing and release

## Make a candidate that fits

Measure raw byte capacity of the **actual** SD card. A nominal capacity label is not
sufficient, and compressed size says nothing about required card size.

Work on a separate image copy and positively track its loop device/mounts. Inspect the
partition table, filesystem sizes, used/free blocks, UUIDs and boot references. For an
ext4 shrink: run filesystem checks, determine the supported minimum, choose usable free
headroom, shrink the filesystem while unmounted, shrink its containing partition without
changing its start, detach mappings, then truncate only beyond the new last sector.
Check the filesystem and partition boundaries again. Preserve bootloader/FAT contents and
partition IDs; never substitute hardcoded sizes from a previous board image.

For a raw partition with start sector S, length N and logical sector size B, image bytes
must be at least `(S + N) * B`; filesystem bytes must fit entirely inside `N * B`.
Account for any later partitions and GPT backup structures. This arithmetic is not a
complete GPT-aware resizing procedure; use appropriate partition tooling for that layout.

A card smaller than the release image needs a separate size variant, not a forced
shrink of the release: drop regenerable package caches and manual pages, lower the ext4
reserved-block share, and make first-boot swap conditional on free space after growth.
Keep the original image, publish the variant's own raw byte count and checksum, and test
its growth on a disposable image sized to the real small card. Check that an on-board
eMMC target is large enough too; vendor eMMC is often smaller than the schematic says.

Before the first eMMC write, back up the user area, both boot partitions, EXT_CSD and CID
to other storage with checksums, and verify the backup. Read the wear fields
(`LIFE_TIME_EST_A/B`, `PRE_EOL`) and what the part actually holds: a low-cost board can
carry a recycled eMMC with another product's bootloader on it. Check the boot-partition
config and the boot-mode switch mapping, write the recovery steps down, and wait for the
user's OK before writing.

## Sanitize a clean public image

Use a clean offline build candidate, not a clone of a used card. Inspect retained
shell history, authorized keys, notebooks/outputs, credentials, DHCP leases, private
network settings, machine identity and caches. Remove inherited SSH private host keys
and ensure fresh keys are generated **before SSH starts**. Clear/reinitialize machine
identity and random-seed state according to the image's init system. Verify systemd
ordering/drop-ins if used, and exercise the target key generator in an isolated test.
Do not accidentally regenerate keys on the running board while preparing a release.

Keep required factory credentials clearly documented; they are not personal secrets.
Never distribute tool installers, AMD account files, signed URLs or license keys. Retain
third-party notices, package versions and corresponding source locations/revisions.

Compare candidate runtime files against those physically tested: boot kernel/DT,
bitstream/HWH, Python wrapper and compatibility patches. Such matching strengthens the
provenance but does not replace fresh-boot testing of the exact packaged image, including
first-boot key generation, root expansion and network initialization.

## Flash and verify

Map a user-specified drive letter to its unique physical device. Record model, serial,
bus, capacity and system/boot flags privately. Revalidate immediately before opening for
write; abort on ambiguity, insufficient capacity or a system disk. Dismount/lock volumes
on that device only, use normal administrator elevation and flush the raw write.
Read back exactly the raw image byte count and compare SHA256. Check the actual fresh
boot on the intended board. Do not claim flashing succeeded from process creation, a
progress dialog, file copy into the FAT partition or an old result JSON.

Read back **before the first boot**: the first boot can grow the root partition and write
the filesystem, so a later hash no longer matches the image. Identify the card again after
every reconnection; the device path or disk number can change. On Linux, read back the
exact byte count in one pipeline under `set -o pipefail`:
`sudo dd if="$target" bs=4M count=<bytes> iflag=count_bytes,fullblock | sha256sum`.

A raw write that fails part-way with I/O errors (Windows error 483, kernel I/O events,
the reader reporting media changes) usually means the card reader, not the image. Stop,
treat the card as partially overwritten, and retry through a different reader (a built-in
PCIe reader is more reliable than a cheap USB one) before blaming the card. Never reuse a
reader that broke a write for a read-only backup either.

When a machine has two readers that look alike, record which one passed full read-backs
and which one failed, by FriendlyName and PNPDeviceID on Windows. On one machine a
built-in PCIe reader passed, while a USB reader failed raw writes with error 483 at
about 1 GB and reported media changes on reads. A flash script or brief must refuse a
target on the failing reader and ask the user to move the card.

Keep output evidence fresh: timestamps, source hash/bytes, device identity, written/read
counts, readback hash, completion status and safe-removal state. A card can remain mounted
after verification; do not say it was ejected unless that action succeeded.

## Deliver and publish only within authorization

- Finish the destination copy and verify its hash. Keep earlier candidates intact unless
  deletion/replacement was authorized; clearly identify which version supersedes them.
- Publish source from an explicit clean allowlist, never the whole working tree. Exclude
  private progress files, credentials, host and network identifiers, logs and used-board
  state.
- Put compressed images in release assets rather than giant Git objects. Check the
  hosting service's current limits; compress or split assets if needed. Preserve a raw
  image checksum as well as the compressed checksum, byte count and extraction guidance.
- Include exact build inputs, tool versions, compatible device families, overlay scope,
  test report, package manifest, notices and useful recovery instructions. Avoid presenting
  a tiny starter overlay as a complete reference design.
- Upload to a draft when practical, verify remote asset states/sizes/digests, then publish
  and check a public download. Keep source tags and asset hashes traceable; do not rewrite
  published tags just to hide an intermediate mistake.
- An overlay package from a private source repo (for example one zip per line rate with
  `.bit`, `.hwh`, `.xsa`, the Python runtime, README and SHA256SUMS): write a new README
  for outsiders, since the internal one carries build-machine paths and private notes;
  name the source commit and leave build inputs and internal reports out; search the
  `.hwh`, `.xsa` and the `.bit` header for build paths, user and host names before upload.
  In a repo whose main release is an SD image, mark the overlay a pre-release and not
  Latest, so the image stays the default download. A fresh anonymous download must match
  the uploaded zip byte for byte.
- Correcting a published release (for example a wrong clock path in a pre-release
  README, fixed with the user's OK): replace only the wrong file, inside each zip too, and
  its SHA256SUMS lines; leave every other entry byte-identical (compare CRCs); keep the
  originals locally; download the replaced assets back and compare hashes; check the
  release body for the same wording. Keep the tag.
- Preserve the user's acceptance condition. If only an installed runtime was tested,
  disclose that fact and the clean-image gap. An authorized prerelease can convey this
  boundary; it is not a reason to declare the final fresh-image test complete.

A compact release manifest records source commits, tool/container versions, dependency
revisions, part/revision, file hashes and sizes, tested hardware scope, first-boot changes,
verification level, release URL and destination-copy result. Keep physical device serials,
private network addresses and authentication details outside public evidence.
