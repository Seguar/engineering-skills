# Testing a simulation

Read this when you write `validate_<x>.m`, unit tests, or invariants in a model. A
simulation that runs to the end and writes plausible numbers can still be wrong; the
checks below are the ones that caught real errors or would have.

## 1. The validation catalogue

`validate_<x>.m` returns a struct of boolean flags plus the numbers behind them. Every
flag is explicit, including the ones that say what is not established.

| Check | How | Catches |
|---|---|---|
| Deterministic replay | Run one case twice with the same `rng(seed,'twister')`; `isequaln(a,b)` | Hidden global state, unseeded draws, order-dependent code |
| Zero-input control | Feed zeros (no signal, no stimulus, no noise source); the output must be exactly 0 | Leaking state, offsets, a stale buffer |
| Linear scaling law | Double the input of a linear stage; output must double to about `1e-8` relative | Wrong gain, clipping or a non-linearity where none belongs |
| Closed-form comparison | A case with a known answer (a tone through an FIR filter vs `freqz`, AWGN BER vs the theory curve, Parseval for an FFT); tolerance `1e-10` for exact maths, about `1e-3` for numerics | Wrong scaling, off-by-one, wrong units |
| Negative control | A deliberately overloaded or broken case that MUST fail the criterion | A criterion that cannot fail; a test that checks nothing |
| Monte-Carlo rate | Measured rate `p_hat` from `N` trials vs requested `p`: `abs(p_hat - p) <= 5*sqrt(p*(1-p)/N)` | Biased random generators, wrong thresholds |
| Separation / resolution | Two tones close together (a textbook spectral-resolution case) must be reported as two | Over-smoothing, wrong windowing |
| Scope flag | `physicalValidation = false` (or similar) set by hand | Readers mistaking software checks for hardware proof |

Write the criteria into the plan before the run. A failing check is reported as a
failure, with its numbers; it is not re-run with other seeds until it passes.

## 2. Invariants inside the model

Put `assert` on conditions that must hold at every step, so the run stops at the first
violation instead of saving a wrong result:

```matlab
assert(isequal(seqOut, 0:numel(seqOut)-1), 'Ordering or duplication violation');
assert(~isempty(peaks), 'Empty result in reference fixture');
assert(all(isfinite(y)), 'Non-finite samples after stage %s', stageName);
```

When such an invariant fires inside a batch, the run fails loudly with a non-zero exit,
which is the point. A run that saves an empty or partial result "successfully" is worse
than a crash.

## 3. Unit tests with runtests

For model functions, use function-based or class-based tests in `matlab/tests/` and run
them headless (MATLAB unit-test framework; the snippet is untested):

```matlab
% matlab/tests/test_fir_gain.m
function tests = test_fir_gain
tests = functiontests(localfunctions);
end

function testDcGain(tc)
b = fir1(32, 0.25);                          % Signal Processing Toolbox
tc.verifyEqual(sum(b), 1, 'AbsTol', 1e-12);  % fir1 normalises to unit DC gain
end

function testParseval(tc)
rng(1, 'twister'); x = randn(256, 1);
tc.verifyEqual(sum(abs(fft(x)).^2)/256, sum(x.^2), 'RelTol', 1e-12);
end
```

```
matlab -wait -batch "addpath('<root>/matlab'); r = runtests('<root>/matlab/tests'); disp(table(r)); assertSuccess(r);"
```

`assertSuccess` (R2020a+) throws "At least one test failed in the test session." when a
test failed, so the `-batch` exit code becomes non-zero and a script sees the failure.

## 4. Lint

`checkcode(file, '-id')` returns the Code Analyzer messages with ids. Use it as the
pre-flight gate (`headless-runs.md`, section 3). `MSNU` means a `%#ok` pragma whose
warning is gone; it is harmless.

## 5. Independent audit (Python)

The audit is the check of the checks. Rules:

- Standard library only (`pathlib`, `hashlib`, `json`, `math`, `sys`), so it runs
  anywhere Python 3 runs, with no MATLAB.
- Input: the result folder as `sys.argv[1]`. Read-only on it, except for writing its own
  `independent_<x>_validation.json`.
- First verify the freeze hashes (`scripts/freeze_hashes.py check`), and that baseline
  source files are unchanged against an earlier result folder if the plan says so.
- Recompute every pass/fail from the raw saved data (CSV / JSON), compare with the flags
  MATLAB stored, and fail on any mismatch.
- Normalise MATLAB JSON shapes with `scripts/matjson.py` (`arr`, `matrix`).
- Print a short summary JSON; exit non-zero on failure.
