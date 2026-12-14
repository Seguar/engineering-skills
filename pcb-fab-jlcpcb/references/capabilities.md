# JLCPCB PCB capabilities (saved page)

From a saved copy of `jlcpcb.com/capabilities/pcb-capabilities/`. Re-read the page at
order time; limits change.

| Item | Limit |
|---|---|
| Impedance control | 4-32 layers; tolerance +-10 % (+-5 % on special request) |
| Track / space, 1 oz | 1-2 layer 0.10 / 0.10 mm; multilayer 0.09 / 0.09 ("3 mil acceptable in BGA fan-outs") |
| Track / space, 2 oz | 2 layer 0.16 / 0.16; multilayer 0.15 / 0.15 |
| Track width tolerance | +-20 % |
| Via hole / diameter | min 0.15 / 0.25 (0.1 / 0.2 only for boards <= 1 mm, ENIG / OSP); diameter >= hole + 0.1 (0.15 preferred); preferred min hole 0.2 |
| Via price note | "0.1mm or 0.15mm hole size with any size via diameter, and 0.2mm or 0.25mm hole size with via diameter less than 0.45mm, will cost more" |
| PTH annular ring, multilayer 1 oz | recommended 0.20, absolute min 0.15 (2 layer 1 oz: 0.25 / 0.18) |
| NPTH pad ring | >= 0.45 recommended |
| Drill | 0.15-6.3 mm; PTH tolerance +0.13 / -0.08; NPTH min 0.50; hole position +-0.075; "recommended PTH size >= 0.5mm" |
| Slots | plated min width 0.5 (2 layer) / 0.35 (multilayer), length >= 2 x width; non-plated min 1.0, drawn on Edge.Cuts or a mechanical layer |
| Hole to hole | via 0.2; pad 0.45 |
| Clearances | via hole to track 0.2; PTH to track 0.28 (0.35 recommended); NPTH to track 0.2; pad to track 0.1; SMD pad to pad (different nets) 0.15; inner via hole to copper 0.2; inner PTH hole to copper 0.3 |
| Solder mask | 1:1 expansion possible; >= 0.09 from a mask opening to a neighbouring trace; bridge 0.10 (1 oz, green / red / yellow / blue / purple), 0.13 (black / white), 0.20 (2 oz); mask er 3.8; ink >= 10 um |
| Plugged (mask-filled) vias | no mask opening either side, >= 0.35 from other openings, diameter <= 0.5 |
| Silkscreen | line >= 0.15; text height >= 1.0 mm; width:height 1:6; pad to silk 0.15 |
| Outline | copper to routed edge >= 0.2, to V-cut edge >= 0.4; routed tolerance +-0.2 (+-0.1 precision); V-cut tolerance +-0.4 |
| Panels | V-cut panel 70 x 70 to 475 x 475; mouse-bite spacing 1.6 or 2 mm; breakaway tab >= 4 mm (5 with mouse bites) |
| Castellated holes | diameter >= 0.5; hole to edge >= 1; hole to hole >= 0.5; board >= 10 x 10 mm and >= 0.6 mm thick |
| Plated edges | ENIG only (no HASL), >= 3 breaks |
| Board thickness (FR4) | 0.4 / 0.6 / 0.8 / 1.0 / 1.2 / 1.6 / 2.0 mm; tolerance +-10 % (>= 1.0 mm); 0.8 mm finishes 0.7-0.9 mm; a stack template states its own finished value, e.g. 0.80 +-0.10 |
| Copper | outer 1 or 2 oz on multilayer; inner 0.5 oz default (1 or 2 oz options) |
| BGA | 0.2-0.25 mm pads need ENIG; BGA pad to trace >= 0.1 (0.09 multilayer) |
| Via in pad | "Vias can be placed within BGA pads using filled and plated-over vias" |
| Via in pad (POFV guide) | mechanical drill min 0.15 (laser 0.1, HDI only); "Minimum pad size = Drill diameter + 0.15mm"; filled and capped "compatible with via diameters from 0.15 to 0.55 mm"; on 6+ layers JLC picks resin plugged + plated capped with ENIG by itself |

A board value between the absolute minimum and the recommended value is a decision for
the user (price, yield), not a silent pass.
