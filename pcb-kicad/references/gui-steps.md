# GUI steps (only with the user's permission)

House rule: background work, because the user needs the screen. Use the KiCad GUI only
when the user asks for it or grants it for a named step. Otherwise write down the exact
clicks and let the user do them.

## Foreground guard (Windows)

The guard exists because coordinate clicks once landed in a messenger window.

- Before every click, check that the foreground window **and** the window under the click
  point both belong to `kicad.exe`; refuse otherwise.
- Take screenshots only of a window verified to be in the foreground.
- Close a dialog with a `WM_CLOSE` message, not with keystrokes.
- If an action lands in another application, do not try to "fix" it there. Stop and tell
  the user what happened.
- Do not use a "send keys" helper just to check that KiCad is idle; list processes or
  windows instead.
- wx text fields expose no UIA ValuePattern: click into the field, Ctrl+A, then type. Clicks
  must be DPI-aware (physical pixels).

## Steps that need the GUI in KiCad 10 with Konnect 0.13

| Step | Recipe |
|---|---|
| F8 Update PCB from Schematic (custom-shape pads, footprint swaps) | untick the options that would rewrite placed parts unless that is the intent; "Save..." the report to scratch and read the full plan; Update PCB; close the dialog; save through Konnect; check the diff (often units-only). "Update footprint fields" pushes Datasheet / Price fields onto the board |
| Annotate | per sheet: current sheet, keep existing, first free number after the chosen base |
| Rule areas | Konnect cannot create them. Draw helper shapes through Konnect on `User.N` layers (one group per user layer), then "Create Rule Area from Selection" per layer; the dialog resets to defaults each time. Or replace keep-outs by custom rules |
| DNP, Exclude from BOM | tick in Eeschema symbol properties |
| Stackup dielectric table | Board Setup, physical stackup page (not exposed to Konnect or Python) |
| Board outline line style | the Edge.Cuts shape properties (fill off, line width) were set in the GUI once |
| Custom rules with syntax check | Board Setup > Custom Rules, then save (writes `<name>.kicad_dru`) |
| Interactive push-and-shove routing | the user's job for leftovers the batch router cannot close |
| Zone refill when an IPC fill times out | the user fills all zones in the PCB editor, then saves; fallback only |

Launch KiCad minimized when only IPC is needed. Prefer refilling zones with
`kicad-cli pcb drc --refill-zones --save-board` on a copy over a GUI refill: fills in a
running pcbnew are where KiCad 10.0.6 crashed.
