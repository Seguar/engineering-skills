# House MATLAB style, and what to fix in new code

Read this before you write or change `.m` code or an App Designer app. New code should
look like the repository it joins, minus the habits that break headless or
cross-machine runs. The patterns come from an instrument-control repository (mechanics
only); a repository with its own style keeps it.

## 1. Repository layout

- App Designer apps at the root. Each `<App>.mlapp` is committed together with
  `<App>_exported.m` next to it. The `.mlapp` is a binary zip; the exported `classdef`
  is the readable, diffable, greppable copy. When you change an app, the user re-exports
  it from App Designer (a GUI step, theirs to do); read and diff the `_exported.m`.
- `Functions/`: one short function per file, called by apps and scripts.
- `Settings/`: instrument setup files and register tables.
- `Signals/`: waveform `.mat` files. Calibration `.mat` files may sit at the root.
- `measurements/<kind>_<yyyy-MM-dd_HH-mm-ss>/`: one folder per measurement.
- Third-party code vendored in its own folder, added with `addpath(genpath(...))` in the
  app's `startupFcn`.
- `.gitignore` holds `*.asv` (editor autosave) and `*.ps`.
- README: one line of purpose, the main app, then "Requirements:" (MATLAB release,
  support packages with links, instrument software version and licence option, physical
  connections).
- Commit messages: short nominal or past-tense phrases ("Burst length setting added to
  GUI", "TCP/IP redesign"). Commit only when the project's rules allow it.

## 2. Code style

| Aspect | House way |
|---|---|
| Function names | lowerCamelCase (`rfsocConnect`, `vsaSetup`, `filtSig`, `sigPrepare`); some snake_case (`dac_prepare`, `link_calc`); algorithm files `<method>_<role>.m` |
| Variables | Short, mixed camelCase and snake_case (`fc`, `fs`) |
| Units | SI inside the code (`fc = 2.4e9`, `fs = 60e6`); converted only at a boundary (UI spinner in MHz `* 1e6`, protocol text `fc/1e6`) |
| Structure | `%%` section headers in scripts and functions; a header comment block on top of a measurement script saying what it does |
| Helpers | One-line anonymous functions (`powCalc = @(x) 10*log10(mean(abs(x).^2))`) |
| Conditions | `if not(isempty(x))`; `switch` on string states |
| Orientation | `if size(x,1) < size(x,2), x = x.'; end` (non-conjugate transpose `.'` for complex data) |
| Validation | Little; no `arguments` blocks, no H1 help lines in own code |

When you add code, follow the naming, the units rule and the `%%` sections. Add an H1
line and an `arguments` block to new functions that others will call; that is an
improvement, not a style break.

## 3. Habits to fix in new code (and why)

| Seen | Problem | Write instead |
|---|---|---|
| `clc; clear; close all; addpath(genpath(pwd))` at the top of scripts | Fine interactively; in a batch it depends on the start folder and adds unrelated folders | `root = fileparts(mfilename('fullpath')); addpath(fullfile(root,'Functions'))` |
| `[pwd '\phase_cal\' num2str(a) '.mat']`, `'.\Signals\'` | Breaks when cwd differs and on a Linux host | `fullfile(root, 'phase_cal', sprintf('%d.mat', a))` |
| `load koef`, `load(file)` relying on variables appearing | Silent overwrites, unclear inputs | `S = load(file, 'Y', 'XDelta'); y = S.Y;` |
| `importdata("x.mat")` | Return type depends on the file | `load` into a struct |
| Absolute user-profile paths, IP addresses in code and comments | Privacy and portability | Settings file or environment variable, read once at start |
| Results saved into the code folder, named by a parameter value | Overwrites, mixes code and data | `results/<run-id>/` (see `project-layout.md`) |

## 4. App Designer pattern (as in the exported files)

- `classdef <App>_exported < matlab.apps.AppBase`; public properties are the components.
- Private properties hold state with SI defaults and
  `absPath = fileparts(mfilename('fullpath'))` for file access.
- Private helper methods do the work (`update<Device>`, `resetApp`, `commandsHandler`,
  `configureTcpClient`); a callback `<Component>ValueChanged(app, event)` converts UI
  units and calls one helper.
- `startupFcn` loads data and adds paths.
- `drawnow` after a button state change; `drawnow limitrate nocallbacks` inside an
  acquisition loop, so the UI stays live without re-entering callbacks.
- `uialert(app.UIFigure, msg, title)` for user-facing errors.
- A Debug tab and a `debug` flag: when set, print per-stage milliseconds every N frames
  (`tic` / `toc` + `fprintf`).

Do not launch the app yourself on the user's machine: it opens a window. Changes you make
in the `_exported.m` must be carried back into the `.mlapp` by the user in App Designer,
or the next export overwrites them; say so in your report.

## 5. Instrument-control patterns

Mechanics seen in the house code; addresses, ports and instrument names belong in the
project's settings, never in a skill or in committed code comments.

TCP to a board or server:

```matlab
try
    t = tcpclient(host, port, "ConnectTimeout", 1);
catch
    t = tcpclient(fallbackHost, port, "ConnectTimeout", 1);   % next address from settings
end
t.ByteOrder = "little-endian"; t.Timeout = 10;
flush(t);
writeline(t, strjoin(cmds, '#'));          % text command protocol, '#'-joined
raw = read(t, 4*nSamples, 'int8');
v   = typecast(int8(raw), 'int16');
iq  = double(v(1:2:end)) + 1j*double(v(2:2:end));   % de-interleave I/Q
```

Keysight 89600 VSA through its .NET API:

```matlab
base = dir('C:\Program Files\Keysight\89600 Software 202*');
dll  = fullfile(base(end).folder, base(end).name, '89600 VSA Software', 'Interfaces', ...
                'Agilent.SA.Vsa.Interfaces.dll');
if ~isfile(dll)   % older installs kept it under Examples\DotNET\Interfaces
    dll = fullfile(base(end).folder, base(end).name, '89600 VSA Software', 'Examples', ...
                   'DotNET', 'Interfaces', 'Agilent.SA.Vsa.Interfaces.dll');
end
NET.addAssembly(dll);
import Agilent.SA.Vsa.*
vsaApp = ApplicationFactory.Create();            % attach to a running VSA
if isempty(vsaApp), vsaApp = ApplicationFactory.Create(true, '', '', -1); end   % start one
```

- `dir(...202*)` then `(end)` picks the newest release folder by name.
- The apps then set `vsaApp.IsVisible = true` and feed data through the VSA's
  user-input data source. Showing the VSA is a GUI action: leave it to the apps.
- VSA SCPI: older code used the legacy `visa('keysight',
  'TCPIP0::localhost::hislip_vsa0::INSTR')` + `fopen` + `fprintf(obj,
  ':MMEMory:LOAD:SETup "<file>"')` + `instrfind` clean-up; the newer app lists resources
  with `visadevlist`. Prefer the newer interface in new code.
- VSA recording `.mat` files hold `Y`, `XDelta`, `XStart`, `XUnit`, `YUnit`,
  `InputCenter`, `InputRange`, `InputRefImped`, `FreqValidMax`, `FreqValidMin`,
  `XDomain`. Read them with `S = load(file)` and use `S.Y`, `S.XDelta`.

ADALM-Pluto (Communications Toolbox support package):

```matlab
tx = sdrtx('Pluto', 'RadioID', ['usb:' num2str(id)]);
transmitRepeat(tx, waveform);
```

Analog Devices' TransceiverToolbox (third-party, `+adi` package) is used for ADI
transceivers; take its API from its own documentation.

Code that drives real instruments or RF outputs: write and check it, then let the
user run it unless the project map says agents may drive the bench. A wrong command
can transmit or damage hardware, and the instruments' GUIs take the screen.
