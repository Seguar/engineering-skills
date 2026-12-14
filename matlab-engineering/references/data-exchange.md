# Data exchange and figures

Read this when data crosses from MATLAB to Python (audits, reports, web pages) or
when a figure has to be made.

## 1. Which format for what

| Format | Use | Notes |
|---|---|---|
| MAT `-v7` | Per-case results, each variable below 2^31 bytes (2 GB) | Compressed; Python reads it with `scipy.io.loadmat` |
| MAT `-v7.3` | Large structs (long sample records, big maps) | HDF5-based, 2 GB and more per variable, some overhead for small files; Python reads it with `h5py`, not `loadmat` |
| JSON (`jsonencode`) | Config, summary, validation, progress, everything an audit or a page reads | Text, diffable, read by stdlib Python |
| CSV (`writematrix`) | Numeric tables (time series, sweeps) | No header row; columns and units listed in `INTERFACES.md` |

Rules:

- Save the full named configuration and the MATLAB structures with every run; JSON and
  CSV are the exchange copies, MAT is the complete record.
- SI units in every file unless the field name says otherwise (`_dB`, `_dBm`, `_deg`).
- Never `load(file)` into the workspace in new code; use `S = load(file)` and read
  `S.<name>`, so a file cannot overwrite variables silently.

## 2. JSON shapes from MATLAB

`jsonencode` maps MATLAB arrays to JSON in ways Python must undo:

| MATLAB value | JSON | In Python |
|---|---|---|
| scalar `5` (any 1x1 array) or a 1x1 struct | `5` / `{...}` (not a list) | wrap with `arr(x)` to always get a list |
| 1xN or Nx1 vector | flat list | fine |
| MxN matrix | nested list of rows (`eye(2)` gives `[[1,0],[0,1]]`) | `matrix(x, cols)` also accepts a flat list and reshapes it |
| struct array | list of objects | `arr(x)` handles the 1-element case |
| `NaN`, `Inf` | `null` (default `ConvertInfAndNaN=true`) | treat `None` as NaN deliberately (`num()`) |
| `uint64` above 2^53 | a JSON number that a double reader rounds | also write a decimal string (below) |

`jsondecode` going back turns a list of same-field objects into a struct array and a
list of numbers into a column vector; check orientation after reading.

Large integers (sample indices, counters, IDs): keep them `uint64` in MAT, and in JSON
add a decimal-string twin, because a JSON consumer that parses numbers as doubles loses
precision above 2^53:

```matlab
ev.first        = idx(1);                        % uint64
ev.firstDecimal = char(string(idx(1)));          % exact in any JSON reader
dt = double(idx(2) - idx(1)) / fs_Hz;            % subtract in uint64 first, then convert
```

To test this path, start the index of a test fixture above 2^53
(for example `bitshift(uint64(1), 53) + uint64(1)`, which no double can hold exactly);
a precision error then shows at once.

`scripts/matjson.py` has the Python side: `arr`, `matrix`, `load_json`, and a
`decimal_int` helper that prefers the decimal-string twin.

## 3. CSV conventions

- `writematrix(M, file)` with no header; one `INTERFACES.md` table per file: column,
  quantity, unit.
- Python: `[[float(v) for v in row] for row in csv.reader(f)]` or `numpy.loadtxt(file,
  delimiter=',')`.

## 4. Figures

The reference campaigns were figure-free: MATLAB saved data, and the report figures
were drawn later in Python from the JSON / CSV. Keep that split when a report or web page
needs the figures: one plotting script, re-runnable without MATLAB. Load the `dataviz`
skill before choosing chart types and colours.

When a MATLAB figure is the better tool (a quick look, a toolbox plot), make it
invisible and export it from the batch (`exportgraphics` exists since R2020a; the
snippet is untested):

```matlab
if ~isfolder(fullfile(out, 'figures')), mkdir(fullfile(out, 'figures')); end
f = figure('Visible', 'off');
plot(freq_Hz/1e6, 20*log10(abs(H))); grid on;
xlabel('Frequency (MHz)'); ylabel('|H| (dB)'); title('Example FIR response');
exportgraphics(f, fullfile(out, 'figures', 'fir_response.png'), 'Resolution', 200);
exportgraphics(f, fullfile(out, 'figures', 'fir_response.pdf'), 'ContentType', 'vector');
close(f);
```

- `'Visible','off'` keeps the run windowless, so it is safe on the workstation.
- `exportgraphics` crops tightly to the content. `'ContentType','vector'` works for
  PDF, EPS and EMF, not for PNG; `Resolution` (default 150 dpi) applies to images only.
  PNG for pages, vector PDF for reports.
- Name figures by what they show, save them in the result folder, and explain each one
  in the report (axes, what to look at, what it shows).
