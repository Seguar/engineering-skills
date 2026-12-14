# ADS GUI evidence and scripted workspaces

Default: no GUI. Read this only when the user explicitly asks for real ADS screenshots, or
when you need an ADS workspace or schematic built by script.

## Permission and limits

A GUI run on the server needs the user's permission for that server and that task only,
for example to use the desktop session where someone's own ADS is open and capture real
screenshots as evidence. It is never a standing permission. In a new task, ask; the
request must name the machine and the purpose.

Hard limits that held:

- Never close, save, modify or click an ADS instance or workspace you did not start. Build
  a new workspace in a new folder. Stop if anything would touch someone else's instance.
- Look before acting and write it down: `query user` (sessions), the top-level windows of
  the logged-on session, ADS processes. Leave the ADS file-lock daemon (`oaFSLockD`) and the
  licence notifier alone.
- Check the licence count first; if your instance would take the last free seat, stop
  and report.
- Capture only your own windows (window capture or crop), never the whole desktop.
- Vendor models appear only as symbols; no model-card content in any picture.
- Close your own instance (close message to its main window) and delete anything you
  registered (scheduled task) at the end.
- Say which pictures are screenshots and which are plots, everywhere.
- Prove GUI run == headless run: max difference per node on a common grid
  (`data-out.md` section 3).

## Trap: the ADS GUI ignores HOME

Symptom: after a GUI instance started with a private `HOME`, the logged-on account's own
ADS settings had changed. Cause: the GUI takes its home from the registry
(`HKCU\Software\Keysight\ADS\6.50\eeenv\HOME`, 6.50 = ADS 2027), not from `$env:HOME`. It
wrote `%USERPROFILE%\hpeesof\config\de_sim.cfg` (start counters, workspace history,
window geometry), `hpeesofbrowser.cfg`, `dds.cfg`, new `.ini` files, and session files
under `de\sessions\`. Fix: back up `%USERPROFILE%\hpeesof\config` before the first GUI
start and restore it after the last one.

## Starting a GUI instance in the logged-on session (only under the permission)

Plain SSH runs in session 0, where a GUI is invisible and cannot be captured. The method
that worked: a temporary scheduled task with the logged-on account as principal, `LogonType
Interactive` ("run only when user is logged on"), `RunLevel Limited`,
`MultipleInstances IgnoreNew`, an execution time limit, description "temporary; delete
after use". Its action runs `wscript.exe <dir>\run.vbs`, which starts
`powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File <dir>\job.ps1`
with window style 0. Start it with `Start-ScheduledTask`, record the PID of the ADS
process you start, and delete the task at the end. To open a workspace at start-up, a
`de.cfg` entry `USER_AEL=<name>` loads `<name>.ael` from the AEL path, which can call
`de_open_workspace("<dir>/<wrk>");`.

## Building a workspace and schematic by script (headless)

The ADS Python API ran headless in session 0 and needs no screen:

```python
from keysight.ads import de
from keysight.ads.de import db_uu as db

ws = de.create_workspace(r"<dir>\<name>_wrk"); ws.open()
de.create_new_library("<lib>", r"<dir>\<name>_wrk\<lib>")
ws.add_library("<lib>", r"<dir>\<name>_wrk\<lib>", de.LibraryMode.SHARED)
d = db.create_schematic("<lib>:<cell>:schematic")
r = d.add_instance(("ads_rflib", "R", "symbol"), (0, 0), name="R1", angle=-90)
r.parameters["R"].value = "50 Ohm"
d.add_wire([(0, 0), (1, 0)]).add_wire_label("out")
d.save_design()
d.generate_netlist()
```

Library cells used: `ads_sources` (VtPWL, V_DC, I_DC), `ads_rflib` (R, GROUND, Diode),
`ads_tlines` (TLIN4), `ads_simulation` (Tran, Options, NetlistInclude), `ads_datacmps`
(SDD2P). AEL functions are callable as `from keysight.ads import ael; ael.call.<fn>(...)`.

Check each generated schematic netlist against the hand-written netlist it should equal
(same element names, nodes and values) with a small parser: logical lines (join trailing
`\`), skip `#include`, `model`, `Options`, `define`...`end` blocks, element lines match
`^"?[A-Za-z_][\w]*"?:\S`, nodes are the tokens before the first `=`. This check caught a
wiring bug in a scripted schematic.

Set the `Options` component's `EnableSpareRemoval` to `no` in a scripted schematic. The GUI
default (`yes`) removed floating diodes of a vendor amplifier macromodel that the
hand-written netlist kept, and a reverse peak came out 20 mV low.

Data Display pages can be written by script too (`keysight.ads.dds`: `new_dds_file`,
`add_plot`, `add_traces`, `add_marker`, `add_equation`), for GUI evidence only.

## Handing a workspace to the user

When the user asks for the ADS project next to a report, build it by script on the
simulation server: one cell per study, each a `NetlistInclude` of the scored deck with
relative include paths so the folder can move; run every cell once so its dataset is
filled; put a README inside the workspace (how to run each cell, the results to expect);
then zip it and write a `SHA256SUMS` file. Copy both to the workstation, check the sums
there, and tell the user where the README sits (inside the workspace folder, not at the top).
