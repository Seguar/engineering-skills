# Blender assets: game-ready meshes made headless

Method for a mesh that a game engine or a renderer takes as it is: real-size geometry with
bevels, one baked PBR texture set, LODs, GLB and FBX, judged by renders. It was written
against Blender 5.3.0, from a project that built several part families with Python
generators on one shared pipeline library, then reviewed them and published them to the
hub. A project's own skill or map names its library, commands and budgets; this file holds
what carries over to other projects.

Sections: 1 Which tool · 2 Running Blender headless · 3 The pipeline · 4 Textures, frames,
sockets · 5 QA that finds real defects · 6 Traps (Blender 5.3) · 7 Publishing to the hub

## 1. Which tool

| Need | Tool | Why |
|---|---|---|
| A game or render mesh: UVs, baked PBR, LODs, GLB / FBX | Blender, driven by a Python generator | the hub's CAD records carry no UVs and no textures, and the hub runs no Blender |
| Exact fit or clearance of parts against each other (a module in its slot, a card in a bracket opening) | a fit check on the exported sockets, or CadQuery on the hub | exact dimensions; never the source of a game mesh |
| Publishing, review, versions, downloads | a documents-only hub project (section 7) | one permanent URL per source commit |
| Colourways or a painted look on a mesh you already have | AI texturing of that exact mesh (TRELLIS.2 texturing, local GPU) | keeps every triangle and invents no surface; fine lettering blurs, so labels stay in your own textures |
| Colour, brand or styling variants of a part your generator already makes | a local LLM that changes only the generator's parameters, with its renders fed back | the geometry stays yours, so QA and fit still hold; parts an LLM writes from scratch do not fit yet (below) |

CadQuery's tessellation of a filleted blank had 7 times the triangles of the same blank
bevelled in Blender (2 764 against 392 at 0.1 mm deflection, 140 times at CadQuery's export
default), and it had no UVs and no normals.

Local AI image-to-3D is not a source of game meshes yet. Measured in 2026 against
procedural ground truth (two boxy parts):
- No generated mesh was watertight, and each had 250 k to 1.7 M triangles.
- Four consistent views (Hunyuan3D-2mv) fixed proportions. On one part they cut the invented
  surface (more than 5 mm from the truth) from 30 % to 4 %; on the other they raised it from
  7 % to 46 %. Later runs on four renders of other authored parts kept the silhouette (a
  thin part within 0.6 mm mean) but closed openings (13 % invented surface on an open
  enclosure) and left open edges on every mesh.
- TripoSG (MIT) made shape-only meshes in 1.5 to 4 min, against 12 to 24 min for a
  two-stage generate-and-texture graph, with cleaner shells; PartCrafter split a part into
  pieces but misplaced or fused repeated sub-parts. Clean concept pictures gave cleaner
  fronts than real photos (a photographed part kept its retail box). None of 100-odd runs
  was game-ready.
- Four generated concept views instead of one: turnaround sheets from two image models, and
  camera edits of one concept by an image-edit model, into Hunyuan3D-2mv, at about 1.5
  times the time; the image-edit views scored best. Over 25 pairs against the front-only
  input on the same seed, likeness rose in 11, tied in 9 and fell in 5. Boxy parts with
  distinct sides gained (8 of 12 better); thin parts and a dense assembly rarely did (3 of
  13 better, 6 tied, 4 worse). On the dense assembly the front view alone scored 4 against
  3: the generated tiles disagreed on details and the mesh tore. Keep the front-only
  control in every comparison. Check that the views really show the front, rear and both
  ends: one set agreed in size within 0.5 % because two views repeated one face, and the
  mesh grew a duplicate of one feature; a "rear" view that repeated the populated face gave
  a board a second set of sockets on its back. A node that takes an image batch is not a
  multi-view model: ComfyUI's TRELLIS.2 conditioning encodes each image on its own, with no
  camera input and no fusion.
- Single-image routes rebuild a studio floor or backdrop as geometry: Hunyuan3D 2.1 put a
  round plinth under one assembly and a broad floor under a thin part. Cut the part out
  onto a plain background before the 3D step.
- InstantMesh made a four-view mesh in about 5 s, against 40 to 120 s for Hunyuan3D-2mv,
  with similar likeness on concept views. On renders of three authored parts its mean
  error was higher than Hunyuan3D-2mv's on all three (1.2, 5.0 and 20.3 mm against 0.25,
  3.1 and 19.3 mm). It is not licence-clean, although its weights card says
  Apache-2.0: the NeRF inference bundles EG3D-derived research-only code, and the
  single-image route uses CC-BY-NC Zero123++ weights. A model card's licence is not the
  stack's: audit the inference code and every weight before a route counts as clean.
- Check the licence of anything that ships: TRELLIS.2 is MIT, while the Hunyuan3D community
  licence excludes the EU, the UK and South Korea.

A local LLM writing the generator (two 35B models, two trials per task, 8 to 38 minutes per
trial):
- Variants on an existing, checked generator worked: every colourway trial passed QA and
  the fit. Renders fed back helped the stronger model, and a fixed-crop colour metric showed
  it (a light bar's mean blue minus red rose from 14 to 96 over three reviews). The weaker
  model once returned its palette byte for byte after seeing the renders, so measure a
  visual change instead of trusting the reply.
- Parts written from scratch reached the right envelope and passed the numeric QA, but not
  the mechanical contract: a closed saddle, solid posts over the screw holes, a plug frame
  12.5 mm off the origin. Unit and scale slips happened too (one part 55 m wide, another
  1.4 m long); the bounding-box check caught both, but only the stronger model fixed its own.
- So keep the mating geometry (connectors, key notches, saddles, holes, pivots, mounting
  frames) in checked templates and let the model vary layout, styling and materials. Assert
  each mating feature in the QA (section 5) and feed the failures back to the model.
- Harness: run the generated code in a container with no network and a read-only root
  (Blender mounted read-only); bound the rounds (six build errors, three QA, three render
  reviews); keep every proposal, log and result; send the exact signatures of the API calls
  that a traceback names. Without the signatures, the last four repairs of one trial repeated
  the same error.

Cloud models under the same harness: three cloud models answered the local model's recorded
prompts with the same build, QA and render feedback, through a file inbox and outbox, for
one colourway of an existing part and one part from scratch:
- All three passed QA and the fit on both, where the local model's from-scratch parts had
  failed the fit on every part. Only one kept LOD2 near 20 % (the others 42 and 52 %), so
  put the ratio ceiling (section 5) into the feedback.
- One model diagnosed a pipeline bug from the fit numbers (the stale join in section 6) and
  stopped joining. A model's workaround can point at a library bug: reproduce it in a
  minimal test before you fix it.
- Pin the pipeline library for every run that must stay comparable. The harness
  bind-mounted the live library, which a fix changed after the first runs, so the later run
  of another model checks out the old commit in a worktree.
- Write each answer once. Through the file outbox (the agent writes a reply, then renames
  it to mark it ready), one agent rewrote two answers after the rename, when the harness may
  already have read them. Say so in the agent's brief, and hash each reply on first read so
  that a later rewrite shows.
- Suspect the reference when a clash does not move. Three picture-to-code runs spent five
  rounds each on one board clash that stayed put while they changed their part; the fit
  check's solid slot model also clashed with a correctly keyed reference part. Run a
  known-good part through a check before you feed its failures back. When several models
  flag the same spec error (screws 4.7 mm outside the case depth), fix the spec and the
  prompt before new runs and leave the pinned runs on their copy.
- Say what the feedback is. Re-sent best-so-far results with repeated renders read as "my
  fixes are not built", and they hide regressions: one model never saw that its later
  answers came out worse, one of them out of tolerance. A prompt naming a library entry
  that did not exist cost every run one round. Label re-sent feedback, send the newest
  build's numbers beside the best one's, and check the prompt against the pinned library
  before a run.
- Audit the requests before you compare models. Replay the candidate selection over every
  recorded request to show that one rule held in every cell. A replay of 105 requests found
  one measured diagnosis that only one model had received, and one model had opened a
  render no request listed. Disclose each exception, and report that model's best result
  from before the extra help beside its final one.
- Machine load breaks wall-time comparisons. A model added later had the machine to itself,
  while the first three had queued behind other GPU jobs for up to 29 min per build. Compare
  rounds and the model's own answer time, and print "not directly comparable" beside the
  wall and build times.
- Agents that answer through files wait with one blocking loop per call
  (`engineering-project/references/delegation.md`).

From a picture instead of a spec (one part from a text spec, a local concept image, a cloud
concept image and a photo): the strong cloud model passed QA and the fit with all four, and
each picture steered its visible details. The local 35B model failed all four after the
full repair loop, once with a metre / millimetre slip that made the part 120 m tall. All
eight prompts carried a wrong keep-out from the spec, so the models had to learn the real
one from the fit feedback. Before a comparison, check every number in the prompt against
the measured fixture. Before the full bake, run a cheap preflight: units, fan axis, socket
frames, intersection with the fixture.

A local LLM writing CadQuery instead: one thin plug-in module passed QA and the fit after
two measured repairs; two boxier parts did not (17 to 22 min per part). One repair met the
exact envelope but moved the module's board 1.165 mm off its datum and crossed every slot,
so feed back the fit, not only the envelope. Mesh the solids at three deflections for the
LODs (0.25, 0.10 and 0.05 mm) and weld the vertices on CAD face boundaries before the
pipeline. A wider round (CadQuery for five more parts, code from one picture or from four
views, a second local model; 40 cells) built 24 models, and none passed both QA and the fit.
Repairs fixed scale and envelope, not the mating features (blocked screw holes, a frame
that closes its own rotor opening, a module 31 mm thick). CadQuery builds failed in OCCT on
rotor solids, an edge and a chamfer, and one model resent its previous source byte for
byte. So the template route above stays the way to new parts.

Colour editions by a local LLM on six checked generators (12 variants and two themed
assemblies in 2 hours):
- An adapter per part takes the model's JSON and calls the unchanged generator with the
  base variant's branch and seed. Check geometry identity on every LOD: triangle counts,
  bounds, and socket world matrices within 1 µm. All 12 matched, both themed assemblies
  passed the fit, and 8 of 12 passed the full QA.
- Build a base-valued control through the same adapter first. Two controls already failed
  the LOD image check, so the same failure in their variants was the pipeline's, not the
  palette's. One published base no longer rebuilt identically with the current pipeline
  (its decimator had changed), so the adapter replays the published path.
- Only what the variant table exposes can change. One part set its shell finish inside
  functions, so its editions reached only the print and the accents.
- A new palette changes the LOD image difference on identical geometry. A quick preview
  under the limit failed at full resolution (0.044 against 0.054), so judge at full size.
- Invented brand names: four of the six the model proposed were already in use (a game,
  an outdoor product, a registered company, a fashion trademark). Check each name with
  exact-name web searches before use, and keep the queries. Check the names in the spec
  itself too, app stores and software included: all four brands of one spec turned out to
  be an Android app, a software platform, a sports brand and a watch-face app, after models
  had shipped with them. Generic words (MAINBOARD, PROCESSOR, DESKTOP) avoid the question.
  The texture and render check before publishing looks for the spec's own names too: a
  model copied one from the spec onto its print, and the harness's name check missed it.
  Near misses fail as well: one rename rejected six candidates for being one letter from a
  live app or company, sounding like a known game character, reading as a snack brand, or
  matching a sold appliance or asset-pack name. Check the model strings within the product
  category too, keep the rejected names with reasons, and say that no trademark register
  was searched. Renaming the whole set keeps one style.
- Relettering results that are already published, after a rename: change only the printed
  strings, found in each result's own code or payload rather than by text recognition, and
  rebuild each in its own pinned environment. Accept a rebuild only with an identical
  geometry signature at every LOD and unchanged QA and fit verdicts. Keep the replaced
  files, leave prompts and logs with the words that were sent, add one dated line to each
  report, and keep a result that does not reproduce as it was, listed with the reason.
  Count the inventory first and stop above a set budget.
- A rename must reach every published copy, not only the results that visibly print the
  name. Missed at first in one rename: results textured on an earlier day (they keep that
  day's label artwork), GLB metadata (node, material and image names, custom extras), hub
  document titles, renders outside any manifest and old reference tiles inside comparison
  images. Rename metadata in the JSON chunk only, keep the binary chunk byte-identical,
  re-run the glTF validator and keep a record. Then sweep every published image and GLB
  texture with text recognition at native size and 2x in four rotations and check every
  hit by eye (2,096 images, 488 hits, 20 real). Paint new names only on your own artwork;
  on AI-generated textures blur the old lettering. Give the relettering delegate the goal
  "no old name legible in any published copy" with ordered fallbacks
  (`engineering-project/references/delegation.md`).

AI texture on a mesh you already have (TRELLIS.2 on five authored parts):
- Condition it on a render of that same mesh, not on a concept picture. The matched render
  won on all five parts.
- Its default rasterizer, nvdiffrast, is licensed for research and evaluation only. CPU
  Cycles replaced it: a positional UV bake matched the earlier textures within 0.6/255 on
  all six runs. The voxel package imported the rasterizer eagerly even on the texture-only
  path, so patch that import and prove it with a preflight that blocks the import. Record
  the whole licence chain: the texturer (MIT), its image encoder (a Meta licence) and the
  concept model.
- The texturer writes one opaque atlas over a flattened mesh, so glass, decals, emissive
  parts and moving parts are lost (an enclosure lost its glass panel). Carry the AI colour
  onto the asset's own material groups instead: five recoloured LOD0s kept their artwork,
  sockets, pivots and moving parts and passed QA. Recolour and check LOD1 and LOD2 before a
  package ships.
- An AI mesh cut to the triangle budget (meshoptimizer, then a Cycles bake of the source
  material, which kept front detail better than a voxel remesh) is a distant prop at best.
  It keeps the invented surface and the AI source's scale and alignment.

Cloud image-to-3D without an account (tried in 2026):
- Public Hugging Face Spaces answer anonymous `gradio_client` calls. TripoSR (MIT) returned
  a mesh in 2.4 to 6.0 s on a shared GPU, but a coarse one: smeared vertex colours, flat
  boards inflated, moving parts fused, openings closed. Use it as a preview only.
- Anonymous callers get 120 s of shared GPU time a day. A TRELLIS.2 Space reserved 240 s
  per job, so it never ran. A TripoSG Space asks 90 s per job, so it fits once a day and
  only as the machine's first request: three short TripoSR previews had used the quota
  before it. Retry such a Space with one scheduled request a day, record each refusal with
  the requested and remaining seconds and the error text, and never sign in. A cloud time
  measures the whole workflow (model, preprocessing, GPU, export), not the model.
- Paid APIs: Tripo's free account had a zero API balance, and its developer terms (§5.2.1)
  keep all rights in free-tier outputs with no commercial grant, so such outputs stay
  local. Meshy and Rodin need a paid plan for API access. Read the API terms, not the
  studio app's.

Concept pictures for any route: a local FLUX.1 schnell (Apache-2.0), or the image tool of
a subscription you already have (Claude models make no images). Z-Image-Turbo (Apache-2.0)
is a second local model: a median 13 s per 1024² image against 6 s for FLUX schnell, a
22 GiB peak, and invented print on half of its 16 images, so check every concept before
it is published. Real photos: CC0 or CC BY
from the Wikimedia Commons and Openverse APIs, the licence checked on the source record,
brand marks pixelated and checked by eye, with OCR as a second check. By eye means tile by
tile at 2x or more, against a written list of every tile: OCR does not see logos, and a look
at full size missed a chipset logo, a board-model silkscreen, chip and capacitor makers'
logos and CE and FCC marks. Five passes over six approved photos each found more, and an
independent sweep at the publishing step caught the first misses. Same-session
multi-view photo sets existed for 3 of 8 parts. A photo set that shows a known brand's
look stays local. So does a single photo: CC BY product photos with their marks masked
were live on a public page for days, although the same inputs had been kept from a cloud
model as identifiable products, and they had to be taken off. Replacements: CC0 or
public-domain photos of generic designs, every mark pixelated, the pixelated copy used at
full size, no maker or product name in the file name, and a person who looked at each one
approves it (6 of 14 candidates passed: dark, cropped, wrong part or branded failed). Where
a replacement differs from the spec (an older board, a smaller card), the report says so.
A mark masked after the runs: repeat a run only if the mark is legible in one of its output
textures or renders (extract the GLB's images and look at them in 2x tiles). Otherwise keep
the run, note in the photo's source record that the runs used the earlier copy, and show
the latest masked copy on the page with a credit note saying so.

## 2. Running Blender headless

- `blender -b --factory-startup --python-exit-code 1 --python <script> -- <args>`. `-b` opens
  no window. `--python-exit-code 1` turns a Python exception into a non-zero exit, so a runner
  sees the failure. Arguments after `--` reach the script.
- In background mode, operators act on the selection: select the objects and make one
  active before each operator. Edit-mode UV operators work without a UI area.
- Cycles on the GPU: `p = bpy.context.preferences.addons["cycles"].preferences`, then
  `p.compute_device_type = "OPTIX"` (or `"CUDA"`), `p.refresh_devices()`, `d.use` only for
  the GPU devices, and `scene.cycles.device = "GPU"`. Use OptiX for bakes and for renders
  (OptiX denoiser, or OIDN on the GPU).
- EEVEE needs no `DISPLAY`. The Vulkan backend (the default) and OpenGL
  (`--gpu-backend opengl`, through EGL when there is no display) both render headless. Unset
  `DISPLAY` so that no process touches the desktop session.
- Files: `export_scene.gltf(export_format="GLB")` and `import_scene.gltf`; FBX out with
  `export_scene.fbx`, back in with `bpy.ops.wm.fbx_import` (the C++ importer).
- Run long builds as their own background task or user unit. A `cmd &` inside a
  backgrounded shell dies when that shell exits.
- **Blender MCP** (the official server from Blender Lab, GPL-3.0 or later, Blender 5.1 or
  later). Without a GUI only its `*_for_cli` tools work:
  - bpy code run in `blender --background <file>`; the code sets a `result` dict, which comes
    back as JSON;
  - `.blend` summaries;
  - an offline search of the API reference and the manual.

  Each call times out after 120 s, so builds stay in scripts; use the server to inspect, to
  look up the API and for small edits. It starts Blender without `--factory-startup`. Code
  that saves writes the `.blend` it opened, so work on copies. The docs search matches whole
  words (`gltf export` finds the operator, `export_scene.gltf` finds nothing). Install it
  only when the user agrees, for the project that needs it (`find-or-make-skill`,
  third-party).
- Record where Blender is installed and the command that starts it in your setup checklist
  (`environment.md`).

## 3. The pipeline (one asset variant)

A generator models the parts at real size. One shared finishing step does the rest, in the
order that worked:

1. Apply the modifiers, and save the procedural source scene (before UVs and bake) outside
   the tracked tree.
2. Make a UV atlas per texture set. Smart UV Project all its baked parts in one multi-object
   edit, average the island scale, apply per-face texel weights (split an island by weight
   rather than averaging the weights over it), and pack with an 8 px margin. Join the static
   parts of each atlas before the bake, so each atlas needs one bake pass. Size an extra set
   for a small group (a connector area) from the main atlas's texel density, not its pixel
   size: an M.2 area at 2048 px came out at 35.5 px/mm against the board's 6.4, added about
   5 MB per board and pushed three assembled scenes over their texture cap. After adding a
   set, re-run the size check of every scene that contains the asset.
3. Bake per pass and per group into a float scratch image, composite the groups by their UV
   coverage masks, and grow a 16 px margin in numpy. Base colour, roughness, metallic and
   emission go through an emission shader: the values come out exact, and metals keep their
   colour. Normal (tangent space, OpenGL) and AO use the real shaders.
4. Give the asset one baked material in the glTF layout, including the occlusion group, and
   remove the helper UV layers.
5. Make LODs as decimated copies (section 6, first trap), re-shaded with Weighted Normal:
   LOD1 about 50 % and LOD2 about 20 % of the LOD0 triangles.
6. Export a GLB per LOD, the FBX (LOD0, plus one file with all LODs named
   `_LOD0/_LOD1/_LOD2`), and the `.blend` with its images packed.
7. Render the final scene (clay, wireframe) and run the QA. Then reset the scene, import the
   LOD0 GLB, and render the studio views and close-ups from it: the GLB is what the game
   gets.

Studio renders that held up: a CC0 studio HDRI at low strength for the reflections, three
area lights whose power is set from a target irradiance (so every asset size gets the same
exposure), a light-grey cyc backdrop, AgX, and cameras solved so the bounding box fills about
86 % of the frame. Back views turn the whole rig 180° about Z, so the backdrop stays behind
the part and the key light stays on the camera side.

## 4. Textures, frames, sockets

- Maps: BaseColor in sRGB; Normal as non-colour data, tangent space, OpenGL (+Y); ORM as
  non-colour data (R AO, G roughness, B metallic); Emissive in sRGB, only when something
  emits.
- Fine detail (pins, text, traces, perforation, small parts) lives in the textures and the
  normal map, not in the mesh. Bevel every hard edge and shade with Weighted Normal.
- Blender works in metres with Z up, and the glTF exporter writes +Y up (`frames.md`).
  Sockets and attachment points are named empties exported as glTF extras. Keep each LOD's
  socket names the same as LOD0's.
- The FBX references `../textures/`, so ship the FBX folder and the textures together. Keep
  `bake_space_transform` off so that nested parts keep their world poses.
- Anything that must glow or change colour in the game (a light bar) gets its own mesh and a
  material with a mask times `emissiveFactor`. Do not bake it into the shared atlas.
- Turn backface culling on in the materials of closed meshes, or the GLB says `doubleSided`.
- An exploded view of an assembly is a glTF animation clip on the assembled GLB whose rest
  pose is the assembly, so the fit check still runs on the rest pose. Export the end pose
  as a static GLB too, for viewers without animation. Move each part along its own removal
  path: the side panel first, cards and modules along the board normal, a part that the
  usual camera would not see (a unit in a bottom bay) sideways. Check the clip's channel
  count and duration after every conversion; web viewers: your page tooling. The paths may
  cross other parts (a board leaving through the chassis): the interference check belongs to
  the rest pose, so a brief should not ask for collision-free paths. A part added later (a
  drive under a card) leaves after the part that covers it. A rebuild keeps the published
  motion: one rebuild left three parts seated, and only a comparison with the published
  clip showed it.

## 5. QA that finds real defects

The first independent review of one published part scored it 7/6/4 (realism, beauty, game
readiness) while the automatic QA was green, because that QA compared only counts, names and
bounding boxes. These checks find the defects:

- **Textured LOD diff.** Render every LOD GLB textured from LOD0's cameras and diff the
  images. Smeared LODs had a bad-pixel share of 0.046 to 0.075; clean ones had 0.025 or less.
  Judge LODs textured, never only as wireframe. A relaxed limit for one LOD needs a written
  reason, and the QA fails a relaxed limit that has none.
- **LOD ratio ceiling.** Fail a set whose LOD1 keeps more than 60 % or LOD2 more than 30 %
  of LOD0's triangles, in the pipeline's QA and again in an independent check that counts
  the triangles of the exported GLB scenes. Relax a ceiling only with a written reason
  stored in the QA record. The first audit of one project's shipped sets found ten
  breaches, such as one part family at 68 % / 33 %.
- **LOD2 at its use size.** On dense parts the LOD2 image limit and the ratio ceiling (or a
  triangle budget) can exclude each other: one dense part's LOD2 met the default limit only
  at 42 % of LOD0. Judge LOD2 at the screen size where the game switches to it, or set
  a per-asset limit with a written reason and a render at that size as evidence.
- **Showing a LOD to a person.** At full frame LOD0 and LOD2 look alike, by design, and a
  reviewer sees no difference. Show matched 2x close-ups of the parts that changed, a
  pixel-difference map and wireframes, from the camera the viewer opens with. For a web
  viewer a lower LOD saves little next to the textures (your page tooling).
- **A LOD error that does not move with the share belongs to one part.** One part's LOD1
  image difference stayed at 0.045 from 48 % to 55 % of LOD0. Swapping one node at a time
  between LOD0 and the LOD put it on the outer shell, whose fillet edges collapsed into
  faceted strips. Joined into one part and kept whole at LOD1, the shell brought every
  part of that family to 0.004-0.007 at 50 % of LOD0.
- **Fit-check false positives.** A bounding-box containment test reported a pair 16.5 mm
  apart as touching: four screws exported as one closed mesh had a box that enclosed a
  whole plate. Test containment per island, or with a winding-number test on one point
  of the inner mesh. Seat parts by their sockets, not by a name match: renaming a part
  broke a seating test that looked for "body" in the name.
- **Regression rebuilds after a pipeline fix.** Build into a scratch copy of the whole
  source tree: an `--out` option moved the exports, but the launcher and the library still
  wrote logs and intermediates into the checkout. Compare per node at every LOD: triangle
  counts, world bounds (0.01 mm), sockets by name, and vertices with a two-way
  nearest-vertex check, because exporters reorder them. Promote a rebuild only when the
  native QA, the independent GLB check, the fit checks and a before/after eye check all
  pass. For a targeted fix (one fixture, new lettering), name beforehand the meshes allowed
  to change, list every mesh whose signature changed with the reason, and rerun every fit,
  not only the fixed one.
- **Sliver test** on the GLB: a triangle with longest edge² / area above 400 is a sliver,
  and slivers shade light stripes after a bevel.
- **UV projection test.** An island whose mean singular-value ratio is above 3 was projected
  edge-on; an honest Smart UV projection reaches at most 1/cos 66° ≈ 2.5. Re-project such an
  island flat along its own normal.
- **Atlas fill.** Every island costs a margin. Dozens of thin strips (bevel walls, ridges cut
  into chunks) dropped one atlas to 27 % fill. Weight thin walls down (0.5), and slice long
  islands only when needed.
- **Re-import.** Run the QA on the GLB as imported back, and render from that.
- **Dim light.** A 60 W key light at 0.36 m lights even an albedo of 0.02 to about 1.0, so
  dark materials look grey and emissive parts look pastel. About 6 W with 0.05 ambient and no
  environment map is closer to a game interior. In that light, polished metal reflects only
  the dark world. The game needs a reflection probe for that; the asset cannot fix it.
- **Fit between parts.** Check the exported sockets against the mating part's frames. Before
  you trust a clean result, run the checker once on a known-bad assembly (negative control:
  the previous version must still show its interference rows). See `collision-checks.md`.
  Zero contacts is a failed fit, not a pass: an overscale board that never reached its
  standoff datum showed no interference at all. Count the designed contacts,
  and fail a part the checker cannot seat. A face that sits exactly on its mating plane (a
  fan on the case wall) reads as a clash when the checker has no contact tolerance: a
  0.001 mm shift cleared it, and models learned to shave 0.05-0.1 mm, inside the size
  tolerance, to pass. Count contact within a stated tolerance as touching, and read a
  sub-tolerance shave in a model's answer as a sign of a false clash, not a fix.
- **Mating features.** A part can pass every count, name and bounding-box check and still
  not mount. Probe each feature on the exported GLB: a ray through each nominal screw hole
  must pass through a bounded hole, the key notch and the saddle must be open at their
  projected centres, the plug frame must sit where the spec puts it, and the seated part
  must clear the host. Hold the host fixture to the same standard: a connector built from
  solid boxes with a painted slot reports a crossing for any guest, right or wrong, so give
  it a real channel before you blame the guest.

## 6. Traps (Blender 5.3)

| Symptom | Cause | Fix |
|---|---|---|
| LOD1 / LOD2 textures smeared: logo stretched, text gone | COLLAPSE decimation ignores UV islands. The modifier's `delimit` works only in DISSOLVE mode, so setting it does nothing here | split the mesh along every UV seam, collapse, then weld coincident vertices; prove it with the textured LOD diff |
| A light stripe across a flat panel after the bevel | the curve filler filled a concave cap with n-gons that meet in T-junctions, and the bevel turned them into long slivers | one n-gon per cap, then a constrained Delaunay fill with interior points; run the sliver test on the GLB |
| A printed label smeared in the atlas | Smart UV Project projected the face of a very thin box edge-on | re-project high-ratio islands along their own normal (QA above) |
| Black anodised metal renders as a black void | authored as metallic 1 with base colour about sRGB 21 (F0 under 1 %) | make it a dielectric coat: base about sRGB 40, roughness about 0.4, and a fine bump so the baked normal is not flat. Real metals need a base of about sRGB 120 or more |
| Base-colour bake of a metal comes out black | the diffuse-colour bake ignores metallic surfaces | bake base colour, roughness and metallic through an emission shader |
| Islands baked earlier get overwritten | one object's bake margin spills into its neighbours in the same image | bake each group into its own image and composite by coverage masks |
| Selected-to-active AO is too dark | the low-poly target shadows its own high-poly source | hide the target from all ray types during that bake |
| Custom split normals lost | a `bmesh` round trip drops them | join with `bpy.ops.object.join` |
| Joined parts collapse onto the base's origin | an object created and placed in the same script keeps a stale `matrix_world` until the depsgraph updates, and a data-API join that maps parts with `inv(base.matrix_world) @ part.matrix_world` reads it | call `bpy.context.view_layer.update()` before reading `matrix_world` (or use `matrix_basis` for unparented objects). Self-test: unit cubes at x = 0 and 5 must span -0.5 to 5.5 after the join |
| Joined faces lose their colours | a data-API join copied the polygons but not the source's material slots, so every joined face fell to slot 0 (a shipped board lost its coloured port inserts) | merge the slot lists and remap each face's `material_index`; let the self-test check the material of each face |
| LOD highlights jump on brushed or polished metal | the decimate step cleared the custom split normals and re-shaded every LOD (smooth by angle plus Weighted Normal) | copy LOD0's corner normals onto each decimated copy: for each corner, the nearest LOD0 face (BVH, a few mm) whose normal agrees, then that face's nearest corner normal. One part's LOD1 image diff fell from 0.049 to 0.027. Make it opt-in per asset: on boards, enclosures and thin modules the kept normals measured no gain |
| Visible faces get fewer texels than hidden ones | per-face texel weights averaged over the island | split islands by weight |
| The target face is broken after `BMFace.copy_from()` | the call invalidates the target face in 5.3 | copy the material, smooth flag and face layers by hand, then `copy_from_face_interp()` for the corners |
| An exporter option silently has no effect | the keyword was renamed (`export_texcoords`, plural) | filter operator keywords against `op.get_rna_type().properties` and log the dropped ones |
| `use_nodes` deprecation, no `use_auto_smooth` | the 5.x API: nodes always exist; the EEVEE id is `BLENDER_EEVEE` again (4.2 to 4.x used `BLENDER_EEVEE_NEXT`) | drop `use_nodes`; smooth with `Mesh.set_sharp_from_angle()` |
| Studio renders blown out to white | fixed light power at changing distances | scale light power with distance² from a target irradiance |
| A closed mesh exported as `doubleSided: true` | Blender's default `use_backface_culling = False` | enable backface culling on the material |
| The GLB has no TANGENT although tangent export is on; the exporter logs "Could not calculate tangents" | faces with more than four corners. The UV or atlas step (island slicing, sliver dissolve) made n-gons where the source had none, and tangents need tris and quads | right before the export, triangulate faces with five or more corners (Triangulate modifier, `min_vertices = 5`, custom normals kept) on every LOD; `Mesh.calc_tangents()` must then pass |

## 7. Publishing to the hub

- A Blender asset goes up as a **documents-only** project, with no `model.py`. It holds a
  README spec card (dimensions with sources, triangles per LOD, texture sets, variants,
  sockets, how to regenerate, renders), `models/*.glb` with the main GLB first (the hub page
  draws it in 3D), the renders, and downloads as zips (FBX with textures, the `.blend`). The
  files came back byte-identical.
- Folders and titles: `hub-publishing.md`, "Folders and board versions".
- The hub's 3D viewer has no environment map and no Draco or meshopt decoder. Publish
  uncompressed GLBs, and expect metals to look darker there than in Cycles or a game engine.
- A public web page with model viewers and downloads needs light GLBs (LOD0, 1k textures,
  no `asset.extras`), a size budget, a scan of the GLB metadata and true-colour posters;
  the page side belongs to your page tooling.
