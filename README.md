# Engineering skills

Skills for engineering work with Claude Code, and with other agents that read `SKILL.md`
folders (Codex, for example): KiCad boards, fab orders, signal integrity, CST, ADS,
MATLAB, Vivado and PYNQ builds, RFSoC bring-up and DFE blocks, 3D models, desktop CNC
milling, 3D printing, and the house rules for running a project with agents.

They hold method, tool behaviour, and traps with their cures. They name no project, board,
customer, machine or person. They grew out of real project work: tool versions and
traps are as they were seen then, so check a version-specific fix against your own tools
before you rely on it. The facts of one project (folders, remotes, decisions,
permissions) go into that project's own skill, inside the project's repo; the template is
in `engineering-project/references/project-map-template.md`.

## Skills

| Skill | What it covers |
|---|---|
| [`engineering-project`](engineering-project/SKILL.md) | Start here. House rules with their reasons, orienting in a project, which skill for which task, multi-session work, delegation to other agents, the five-part report with every result next to its expected value, memory practice, the project-map template and a setup checklist. |
| [`find-or-make-skill`](find-or-make-skill/SKILL.md) | Finding an installed skill (finder script), installing and updating these skills, and writing or changing one: layers, layout, a description that triggers, house style, checks and the pull request. |
| [`pcb-kicad`](pcb-kicad/SKILL.md) | Changing and verifying any KiCad 10 schematic or board without losing work: Konnect live batches first, headless pcbnew under conditions, kicad-cli DRC / ERC against a baseline, rules, zones, routing, Freerouting, traps. |
| [`pcb-fab`](pcb-fab/SKILL.md) | The fabrication and assembly package at any fab: clean copy, Gerbers and drill, DRC classes, stackup and impedance, rails and fiducials, CPL and BOM, prices without API keys, datasheets, the pre-fab check, the bodge log. |
| [`pcb-fab-jlcpcb`](pcb-fab-jlcpcb/SKILL.md) | JLCPCB specifics, next to `pcb-fab`: file formats, Economic vs Standard PCBA, rotations, capabilities, the order form, the impedance calculator, LCSC part numbers, fees. |
| [`pcb-si`](pcb-si/SKILL.md) | Signal-integrity simulation of board structures: blocks, geometry from KiCad, CST set-up by script, the openEMS cross-check, S-parameters, TDR and eye, acceptance and the SI report. |
| [`cst-studio`](cst-studio/SKILL.md) | Operating CST Studio Suite from scripts on the workstation and a simulation server: models by script, runs and queues, monitoring, stopping, exports, clean pictures, licence and connection errors. |
| [`keysight-ads`](keysight-ads/SKILL.md) | Headless Keysight ADS from netlists on a simulation server: environment, running and judging a run, netlist syntax, vendor SPICE models, the smoke-test ladder, data into Python, cross-checks. |
| [`matlab-engineering`](matlab-engineering/SKILL.md) | Headless MATLAB: batch runs, long runs on a server, project layout, reproducible and resumable runs, data exchange with Python, figures, tests, code style. |
| [`vivado-pynq`](vivado-pynq/SKILL.md) | Vivado / Vitis batch work and PYNQ v4 Docker builds on a Linux build machine: finding the tools, licences, board ports, EDF, logs and build evidence. |
| [`pynq-image`](pynq-image/SKILL.md) | PYNQ SD images: compatibility, board ports, device tree and FPGA manager, ARM chroots, UART bring-up, physical validation, sizing, flashing, release gates, microSD faults. |
| [`rfsoc-bringup`](rfsoc-bringup/SKILL.md) | RFSoC RF data converter bring-up under PYNQ: rails, DAC current mode, clock tree, safe overlay bring-up, Nyquist zones, tones, sweeps, loopback, MTS, timing across loads, traps. |
| [`rfsoc-dfe`](rfsoc-dfe/SKILL.md) | RFSoC DFE hard blocks: IP and licences, drivers and bindings, the DMA test harness, frozen acceptance against reference models, DPD and CFR, CDC review, traps. |
| [`engineering-3d`](engineering-3d/SKILL.md) | 3D models of a design: frames, scene generators, collision and clearance checks, board 3D from KiCad, views on a hammerola CAD hub, and headless Blender assets. |
| [`cnc-milling`](cnc-milling/SKILL.md) | Desktop CNC milling and engraving: can this board be milled, KiCad to closed regions and one pocket, levelling and Z probe, depth from copper weight, test coupons, feeds and speeds, workholding and dust, double-sided, Rogers, Makera Studio / firmware / Fusion post traps. |
| [`3d-printing`](3d-printing/SKILL.md) | Printing a finished part on Bambu Lab printers over the LAN: headless OrcaSlicer CLI with resolved presets, filament from the AMS tray, plate, supports, brim, multi-hotend mapping, FTPS upload, start and status through Home Assistant, traps. |

Third-party companions, installed from their own sources and never copied here: the
Konnect MCP server for KiCad with its `konnect` and `kicad-*` skills, and the `hammerola`
skill of the CAD hub.

## Install

Personal install, for every project (Linux or macOS):

```bash
git clone <this repo's URL> ~/src/engineering-skills
cd ~/src/engineering-skills
mkdir -p ~/.claude/skills
for d in */; do
  d=${d%/}; [ -f "$d/SKILL.md" ] || continue
  if [ -e ~/.claude/skills/"$d" ]; then echo "skip $d (exists)"; else ln -s "$PWD/$d" ~/.claude/skills/"$d"; fi
done
```

Windows (PowerShell; copies, because symbolic links need Developer Mode):

```powershell
git clone <this repo's URL> $HOME\src\engineering-skills
cd $HOME\src\engineering-skills
New-Item -ItemType Directory -Force $HOME\.claude\skills | Out-Null
Get-ChildItem -Directory | Where-Object { Test-Path "$($_.FullName)\SKILL.md" } | ForEach-Object {
  $t = "$HOME\.claude\skills\$($_.Name)"
  if (Test-Path $t) { "skip $($_.Name) (exists)" } else { Copy-Item -Recurse $_.FullName $t }
}
```

- One project only: copy the folders into `<project>/.claude/skills/` instead.
- Codex reads `~/.codex/skills/`.
- Update with `git pull`. Linked installs follow it; copied installs need a fresh copy.
- Start a new session after installing: a running one keeps the skill list it started with.

## What your setup needs

The skills name machines by role, never by host name. Record your own values once, in
your personal `CLAUDE.md` or in the project map:

| Role | Meaning | In commands |
|---|---|---|
| the workstation | your own PC, where GUI tools run | - |
| the simulation server | a Windows machine with GPUs and the licensed tools (CST, ADS, MATLAB), over SSH | SSH alias `sim-server` |
| the build machine | a Linux host or VM with Vivado / Vitis and Docker | SSH alias `build-host` |
| the licence server | the FlexLM server of the licensed tools | `<port>@<licence-server>` |
| the board | the board under test, over SSH or Jupyter | SSH alias `board` |
| the CAD hub | a hammerola hub | `<hub-url>`, `<project-id>` |
| the work root | the folder that holds your project repos | `<work>` |

The full checklist, a check for each item and the traps of each machine kind:
`engineering-project/references/environment.md`.

## Contributing

Read `find-or-make-skill` first. In short:

1. Work on a branch of your clone. Edit the clone, never an installed copy.
2. Keep to method, tool behaviour and traps. No project, customer, board, machine or
   person names; no host names, IP addresses or user profile paths; no secrets; nothing
   confidential or embargoed. A lesson from one board stays, phrased without the board.
3. Run both checks; each must end with 0 errors:
   ```bash
   python3 tools/validate_skill.py --all
   python3 tools/leak_scan.py --all
   ```
   The leak scan reads your own `tools/denylist.local.json` (git-ignored; start from
   `tools/denylist.example.json`) with the terms that must never appear: your projects,
   customers, boards, machines and people. Never commit or share it. A hit that is fine
   gets an allow entry with its reason in `tools/leak_config.json`.
4. Update the table above, then open a pull request.

## Layout

```
<skill>/SKILL.md                 frontmatter (name, description) and the body
<skill>/references/*.md          depth, read when SKILL.md says so
<skill>/scripts/, assets/        helpers and templates the skill names
tools/validate_skill.py          layout and frontmatter checks
tools/leak_scan.py               secrets, personal data, machine addresses, your deny-list
tools/leak_config.json           allow entries with reasons
tools/denylist.example.json      format of your local deny-list
```

## Licence

MIT, see [`LICENSE`](LICENSE). The skills describe third-party tools (KiCad, CST, ADS,
MATLAB, Vivado, PYNQ, OrcaSlicer, Makera Studio and others); their names belong to their
owners, and nothing here is endorsed by them. Fixes and traps are as seen on the versions
named; check them on yours before you rely on one, especially on hardware.
