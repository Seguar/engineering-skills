# Materials, workholding, dust and tools

Depth for `SKILL.md`. Cutting numbers are starting points scaled to a 150 W spindle at
up to 13000 RPM and a 1200 mm/min feed cap; none of the non-PCB numbers here is proven.
Run the first cut in a new material at about 70 % feed override and watch the chips.

## 1. Workholding

| Hold-down | Use it for | Do not use it for |
|---|---|---|
| Vacuum bed | PCB blanks, thin sheet, engraving: light side load, large flat area | aluminium, brass, anything thick or small, heavy roughing |
| Low-profile vise | aluminium and brass blocks and bars, small plastic blocks | thin sheet (it bows), parts wider than the jaws |
| L bracket + side clamp | plate that must stay clear on top: aluminium, brass, acrylic, PCB blanks | stock too thin to take a side push without lifting |
| Top clamps on an MDF spoilboard | wood, MDF, plastic sheet and blocks | where the tool path crosses a clamp: check the retract height |
| Double-sided tape, or masking tape on both faces + CA glue | small or thin parts, acrylic, through-cut profiles | oily stock, long hot cuts in plastic, thin PTFE laminate |
| Tabs in the toolpath | every through-cut profile, whatever holds the stock | |

- **L bracket plus side clamp** gives a repeatable corner: push the stock into the
  bracket, clamp from the side, and the top stays free for facing and probing.
- **Vacuum bed:** cover every part of the bed the stock does not cover (paper or film) and
  tape the edges of the blank; until the edges were taped, a sheet could be pushed
  sideways by hand. Keep suction on from before probing until the job ends. A through-cut
  leaks vacuum along the kerf: cut outlines last, with tabs.
- **When the vacuum bed runs from the dust collector's hose**, there is no extraction at
  the cutter while the bed is in use. Clean up after.
- **Spoilboard** under every drilled or through-cut part; level or face it when depths
  matter.

## 2. Dust and chips

| Material | Collector | Air blast | Note |
|---|---|---|---|
| Wood, MDF | on | no | empty the bin before cutting metal |
| Acrylic, plastics | on | yes | chips must leave the slot or they re-weld |
| Aluminium, brass | 80-100 % | yes | heavy chips; a drop of oil in deep slots; never into a bin of wood dust |
| FR4, RO4000 | on, or clean up after | **never** | glass and ceramic dust: wipe down wet, do not blow or brush |
| PTFE laminates | on | no | static swarf; wash hands; never burn it |

## 3. Small-spindle rules

- About half of a 150 W spindle's power reaches the cutter. Small depth at a healthy chip
  load, not deep slow cuts.
- Slow feeds rub, heat the tool and break small cutters. If the spindle slows audibly,
  take less depth, not less feed.
- Climb milling for roughing in metal and wood; a finish pass at full depth with a small
  radial step.
- Keep the stick-out as short as the cut allows.

## 4. Materials

Numbers for a 3.175 mm single-flute end mill: RPM, feed / plunge (mm/min), depth per pass
(mm).

| Material | Tool | Numbers | Hold-down | How to cut it |
|---|---|---|---|---|
| Aluminium 6061 | spiral O "metal" | slot 12000, 500 / 120, 0.25; adaptive 12000, 800, 3.0 deep x 0.3 wide | vise; plate on L bracket + side clamp | adaptive clearing, helix in at 2 deg, leave 0.2, finish full depth 0.1-0.2 radial; climb; air on |
| Brass | spiral O "metal" | 12000, 350 / 80, 0.15 | vise; plate on L bracket + side clamp | free-machining brass (CW614N, C360); plain brass 30-50 % less; dry; finish 0.05-0.08 |
| Acrylic | spiral O bright | 10000, 1200 / 350, 1.5 | double-sided tape, or vacuum bed for engraving | cast sheet; high feed, low RPM; leave the film on; finish 0.2 radial at full depth; bore holes with an end mill rather than drilling |
| Plastics | spiral O bright | 11000, 1200 / 400, 1.5 | top clamps or tape | POM, HDPE, PA as listed; ABS and polycarbonate at half the depth |
| Hardwood | spiral O bright | 12000, 1200 / 350, 1.5 | top clamps or tape | rough climb, finish 0.2-0.3; ball nose for relief |
| Softwood, MDF | spiral O bright | 12000, 1200 / 400, 3.0 | top clamps or tape | a climb finish pass if the top edge fuzzes |

| You see | Do |
|---|---|
| Aluminium welded to the flute | more feed or less depth; air; a drop of oil; new tool |
| Acrylic strings, melted edge | more feed or lower RPM; never slower |
| Squeal or chatter | less depth first, then lower RPM; shorter stick-out |
| Burnt wood | more feed |
| Spindle slows audibly | less depth |
| Small tool snapped | plunge too fast or stock not level: ramp in, level, halve the plunge |

Not worth trying on a 150 W machine: steel; 5052 and other soft, gummy aluminium without
lubricant; deep slots with tools under 1.5 mm; 6 mm tools at full width in metal.

## 5. Tools and collets

| Tool | Use | Note |
|---|---|---|
| V-bit, 0.1 mm tip, 10 or 30 deg | PCB isolation, fine engraving | 10 deg keeps its width with depth, weakest tip; 30 deg sturdier. Change at the first ragged edge |
| Single-flute engraving bit, 30 deg x 0.3 mm | wide isolation, text in copper, plastic engraving | about 0.33 mm kerf at 0.05 mm deep |
| Corn bit 0.6-2 mm | FR4 pockets, cutouts, outlines | clogs in PTFE |
| Flat micro end mill 0.2-0.4 mm | RF gaps, PTFE isolation | width independent of depth |
| Carbide micro-drills 0.1-1.0 mm | small holes | snap on side load |
| TiN-coated drills | holes from 0.2 mm up | more forgiving than plain carbide |
| Spring-loaded mask removal tool | clearing UV mask off pads | never side load |
| Thread mill | threads in plastic or aluminium | |

- **Collet size limits the shank.** HSS twist drills with a shank equal to the drill size
  fit only a matching collet; use them in a drill press.
- **Adapter sleeves add run-out.** Use them for 3.175 mm end mills in wood and plastic;
  put V-bits, drills and anything under 2 mm straight into a 3.175 mm collet.
- **Depth rings** on small bits repeat the stick-out to about 0.01-0.025 mm, which keeps
  tool changes fast.
- **A tool library generated from one table** (one preset per material, RPM and feed
  capped at the machine's limits) keeps the numbers in one place; edit the table, rebuild,
  import again.
