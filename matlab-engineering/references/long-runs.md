# Long runs: checkpoints, progress, resume, parallel

Read this for any run longer than about an hour, and before you put one on the server.

## 1. What the working runs did

- One folder per case (`<variant>_<seed>/`) with its own MAT and CSV: a finished case is
  a checkpoint by construction.
- Every N steps: one `fprintf` progress line (lands in `run.log` and the `-logfile`) and
  an overwrite of a small `progress.json` in the result folder, so a poll from the
  workstation reads one small file instead of a growing log.
- Per-stage `tic` / `toc` stored in a `timing` struct and saved with the case.
- Earlier, immutable result folders reused by loading them by name instead of
  recomputing a long fixture.
- Serial, CPU-only runs; no `parfor` was needed in those runs.

```matlab
if mod(k, 50) == 0 || k == nSteps
    prog = struct('case', caseTag, 'step', k, 'of', nSteps, ...
                  'elapsed_s', toc(t0), 'stamp', char(datetime('now','Format','yyyy-MM-dd HH:mm:ss')));
    fid = fopen(fullfile(out, 'progress.json'), 'w');
    fprintf(fid, '%s', jsonencode(prog)); fclose(fid);
    fprintf('%s step %d/%d %.0f s\n', caseTag, k, nSteps, toc(t0));
end
```

## 2. Resume

A resume never writes into a completed result folder and never mixes code versions.

1. Find the aborted folder (no `validation.json`, no sentinel in `run.log`).
2. Check that its `source/` equals the current `matlab/` (same freeze hashes). If the
   code changed, start a new run instead.
3. Start a new run id and pass the old folder as an input; for each case, if
   `<old>/<case>/case.mat` exists and loads, copy it, else compute it. Record in
   `config.json` which cases were copied from where.
4. Validation and the audit run over the new folder as a whole.

```matlab
function r = runOrReuse(oldOut, caseTag, computeFcn)
f = fullfile(oldOut, caseTag, 'case.mat');
if ~isempty(oldOut) && isfile(f)
    S = load(f, 'r'); r = S.r;
else
    r = computeFcn();
end
end
```

(The resume steps are a recommendation built from the per-case layout; those runs did
not need a resume.)

## 3. Timing honestly

Wall time of a MATLAB simulation measures the implementation on that machine, including
signal synthesis and memory allocation. Report it as "CPU MATLAB simulation benchmark",
never as the speed or capability of the real system.

## 4. Parallel pools (not used in those runs; general MATLAB knowledge)

Check that the Parallel Computing Toolbox is installed and licensed with
`license('test','Distrib_Computing_Toolbox')` inside a run before you rely on it.

```matlab
pool = gcp('nocreate'); if isempty(pool), pool = parpool('Processes', 8); end
sc = parallel.pool.Constant(RandStream('Threefry', 'Seed', cfg.seed));
results = cell(nCases, 1);
parfor k = 1:nCases
    stream = sc.Value;
    stream.Substream = k;                  % one reproducible substream per case
    results{k} = simulate_case(cfg, k, stream);   % the model draws from this stream
end
```

This is the substream pattern of the MathWorks page "Repeat Random Numbers in parfor-Loops"
(`'Processes'` is the local pool name since R2022b, formerly `local`).

Caveats:

- Do not rely on an `rng(seed)` call on the client to make a `parfor` run repeatable.
  Tie the random numbers to the case index (substream as above), so results do not
  depend on the worker count or on which worker ran which case.
- Each worker is a full MATLAB process: memory times the worker count. On a shared
  server leave cores for other jobs (CST, ADS) and ask before taking all of them.
- Text printed inside a `parfor` body arrives out of order; write per-case files and
  keep progress lines on the client side.
- Verify that a parallel run gives the same results as the serial one on two cases
  before the full campaign (the deterministic-replay check of `testing.md`).
