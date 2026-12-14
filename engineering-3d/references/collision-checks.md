# Collision, clearance and keep-out checks

Read this when you set up or read the checks of a scene: overlaps, clearances, keep-outs, the
envelope, cables, and the checks of system views.

## What "checked" means

A scene is checked when a program says so with exit code 0, not when a picture looks right.
Run the checker on every scene, every design option and every swept value you touched, and
report the counts. A picture is for the reader; the count is the proof.

## The checker (`scripts/check_overlap.py`)

```bash
python3 scripts/check_overlap.py --selftest                      # 19 geometry cases, must all pass
python3 scripts/check_overlap.py <scene>.json [<scene2>.json ...] # exit 0 clean, 1 overlap or unreadable file, 2 schema error
python3 scripts/check_overlap.py <scene>.json --clearance 0.5    # also list pairs closer than 0.5 mm
python3 scripts/check_overlap.py <scene>.json --clearance 0.5 --strict --json > report.json
```

Standard-library Python, a port of the checker the sources used (which ran in Node). Scene
format: see the script's `--help` and `references/scene-generators.md`.

**Method.** Each part becomes convex primitives: a box (with Euler XYZ rotation in degrees) is
an oriented box, a `cyl` a finite cylinder, a `ring` a solid cylinder (its inner radius is
ignored, which is conservative), a `tube` one capsule per segment (round joints). For two
primitives the signed depth `g = min over unit n of [hA(n) + hB(-n)]` (h is the support
function) is the penetration depth when positive and minus the clearance when negative. The
minimum is searched over separating-axis candidates, a Fibonacci sphere and a pattern search.
Results are exact for these shapes to about a micrometre, not bounding-box approximations.

**Severities.**

| Finding | Default | With `--strict` |
|---|---|---|
| overlap deeper than `--tol` (0.1 mm) | error, exit 1 | error |
| overlap between 1 um and `--tol` | listed as minor | listed as minor |
| keep-out intruded deeper than `--tol` by a part not in `allow` | warning | error, exit 1 |
| non-contact pair closer than `--clearance` | warning | error, exit 1 |
| schema error (unknown kind, missing fields, duplicate id, units not mm) | exit 2 | exit 2 |
| `contact` or `allow` pattern that matches no part | warning | warning |
| explicit `contact` whose bounding boxes are more than 0.5 mm apart (stale) | warning | warning |
| part outside the envelope `box` by more than 0.05 mm (except `outside_ok` categories) | warning | warning |
| route `len` more than max(1 mm, 3 %) off its polyline | warning | warning |

Depths below 1 um count as touching, not overlap. Parts in `skip_cats` (default `lane`: traces
drawn as overlays) are not solids. Parts with an `opt` belong to one design option; each option
is checked with the common parts, separately.

Decide per project whether keep-out intrusions and clearances are errors, write it in the
project map, and use `--strict` when they are. Without `--strict` a keep-out intrusion does
not change the exit code, so read the warnings: exit 0 alone does not prove the keep-outs.

## `contact` discipline (the trap that hid a real overlap)

`contact` exempts a pair from the check. A glob that also matches a part the piece does not
touch hides real overlaps: in the sources a window plate listed a whole panel family with a
glob, and a plate grown 1 mm per side still passed.

- Use exact ids. Use a glob only when every part it matches is touched.
- The stale-contact warning catches an exact id whose part moved away; delete that contact.
- After a change, run once with `--clearance 0.2`: a touching pair that is not in `contact`
  shows as a close pair with clearance 0, and you decide whether it is real contact.

## Sweeps and options

- Check every design option (`opt`) and every value of a key dimension you are still choosing.
  In the sources a geometry check ran 55 checks for each of 3 values of a key length before a
  variant was published. Write the sweep as a loop over generator runs into a scratch folder
  (the output-directory variable), then run the checker on each output.
- A variant audit that checks something design-specific (all contacts real, every cable
  reachable, a compliance scan) runs next to the checker; keep its exit code meaningful too.

## Checks beyond geometry

- **Cables.** Route length computed from the polyline; cable part not shorter than the route;
  P and N legs of a pair within the stated skew length; bend radius not below the cable's
  minimum (compute the radius at each polyline corner where the route bends).
- **Access.** A keep-out for every volume a finger, tool or mating plug needs, with the parts
  that may be inside it in `allow`. A keep-out must start where the access starts: one in the
  sources began above the jacks it was meant to guard.
- **Envelope.** Parts that must stay inside the box are checked against `box`; jacks, plugs,
  nuts and cables may stick out (`outside_ok`).
- **Datasheet sizes.** A collision check is only as good as the part sizes. Take them from the
  datasheet drawing and cite the source in the generator.

## System views (exploded, bench, rack)

Those views are often built in the page, not in the generator: several modules side by side,
in a rack, with system cables. Check them where they are built:

- A check hook in the viewer (`?check=1`) that runs the part-to-part collision count and the
  cable router for every topology and module count, and writes the counts into a data attribute.
- Read the counts from a headless run (`references/scene-generators.md`) and report them:
  "0 collisions; 0 route hits, 0 route fails, 0 unmatched" for every topology and design.
- The exploded pose must not collide either, and cables must stay attached during the tween.

## On the hub

The hub has its own overlap gate and a `hammerola measure <build> <a> <b>` command for the
smallest gap between two parts (on mesh records within a stated tolerance). Use them for CAD
models built natively on the hub; see `hammerola` for what the gate covers. For a scene JSON,
run the checker here before you export: the hub only sees the exported meshes.
