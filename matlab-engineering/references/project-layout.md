# Project layout for MATLAB simulation work

Read this when you start a project or a new study inside one. The layout is the one
that let a campaign be audited from its saved files alone, without re-running MATLAB.
Names in angle brackets are placeholders.

## 1. Folders

```
<root>/
  README.md                 purpose, the entry command, the MATLAB release, required toolboxes
  INTERFACES.md             every input and output: field names, units, CSV columns, provenance
  <STUDY>_PLAN.md           question, cases, seeds, numbered controls with pass criteria
  <STUDY>_FREEZE.json       sha256 of the plan and every code file, written before the run
  <STUDY>_RESULTS.md        outcome against the frozen criteria (written after the audit)
  audit_<study>.py          independent stdlib-only Python audit
  matlab/
    bootstrap.m             environment inventory + smoke fixture (once per machine)
    <thing>_config.m        config function: variant name in, struct out
    run_all.m               entry script for the baseline campaign
    run_<campaign>.m        one entry script per campaign
    validate_<thing>.m      independent checks, returns a struct of flags
    open_results.m          loads the newest complete result; never starts a solve
    <model functions>.m     one function per file
    tests/                  unit tests for runtests (see testing.md)
  results/
    <prefix>_<yyyyMMdd_HHmmss>/   one folder per run, never overwritten
      source/               copy of matlab/*.m at run start
      <STUDY>_PLAN.md       copy of the plan
      run.log               diary of the run
      config.json
      <variant>_<seed>/     per case: <case>.mat, *.csv, config.json
      progress.json         overwritten while running
      summary.json
      validation.json       written last: the completeness marker
      independent_<x>_validation.json   written by the audit
```

When the same tree lives on the workstation and on the simulation server, keep the
relative layout identical so one `<root>` placeholder works on both. Large MAT files
may stay on the server; copy JSON, CSV, logs and figures home.

## 2. Config function

```matlab
function c = link_config(variant)
%LINK_CONFIG Parameters of the example link budget. Units are in the field names.
if nargin < 1, variant = "baseline"; end
c.variant      = string(variant);
c.fc_Hz        = 2.4e9;          % made-up example numbers
c.bw_Hz        = 20e6;
c.txPower_dBm  = 10;
c.pathLoss_dB  = 90;
c.noiseFig_dB  = 6;
c.seeds        = 1:20;
c.evidence.pathLoss_dB = "assumption: free space at 1 km, no fading";
c.evidence.noiseFig_dB = "assumption: datasheet typical, not measured";
switch c.variant
    case "baseline"
    case "lowPower"
        c.txPower_dBm = 0;
    otherwise
        error('link_config:variant', 'Unknown variant %s', c.variant);
end
end
```

- A function, not a script: no workspace leaks, and the variant is explicit.
- Units in field names stop unit bugs at the point of use and make JSON self-describing.
- An `evidence` (or `<field>Model`) string per assumed number says whether it is an
  assumption, a requirement snapshot or a measurement. The results document repeats it.
- Truth data used to score a model is evaluation-only and never enters the model under
  test.

## 3. Entry-script template

```matlab
%% run_all.m - baseline campaign. Run: matlab -batch "run('<root>/matlab/run_all.m')"
root = fileparts(fileparts(mfilename('fullpath')));
addpath(fullfile(root, 'matlab'));
out = fullfile(root, 'results', ['baseline_' char(datetime('now','Format','yyyyMMdd_HHmmss'))]);
mkdir(out); mkdir(fullfile(out, 'source'));
copyfile(fullfile(root, 'matlab', '*.m'), fullfile(out, 'source'));
copyfile(fullfile(root, 'BASELINE_PLAN.md'), out);
diary(fullfile(out, 'run.log'));
try
    variants = ["baseline", "lowPower"];
    summary = struct([]);
    for v = variants
        c = link_config(v);
        for seed = c.seeds
            rng(seed, 'twister');
            r = simulate_link(c);                          % the model
            assert(all(isfinite(r.snr_dB)), 'Non-finite SNR');
            caseDir = fullfile(out, sprintf('%s_%d', v, seed));
            mkdir(caseDir);
            save(fullfile(caseDir, 'case.mat'), 'c', 'r', 'seed', '-v7');
            writematrix([r.t_s(:) r.snr_dB(:)], fullfile(caseDir, 'snr.csv'));   % no header, see INTERFACES.md
            writeJson(fullfile(caseDir, 'config.json'), c);
            summary = [summary; summarise(v, seed, r)]; %#ok<AGROW>
            fprintf('case %s seed %d done\n', v, seed);
        end
    end
    % determinism: same seed, same answer
    rng(c.seeds(1), 'twister'); a = simulate_link(c);
    rng(c.seeds(1), 'twister'); b = simulate_link(c);
    validation = validate_link(summary);
    validation.deterministicReplay = isequaln(a, b);
    validation.physicalValidation  = false;                % simulation only
    writeJson(fullfile(out, 'summary.json'), summary);
    writeJson(fullfile(out, 'validation.json'), validation);   % last file = marker
    fprintf('BASELINE_COMPLETE %s\n', out);
catch err
    disp(getReport(err, 'extended')); diary off; rethrow(err);
end
diary off;

function s = summarise(v, seed, r)
% Fixed field list in a fixed order: avoids "dissimilar structures" on s(end+1)
s = struct('variant', string(v), 'seed', seed, ...
           'meanSnr_dB', mean(r.snr_dB), 'minSnr_dB', min(r.snr_dB));
end

function writeJson(file, value)
fid = fopen(file, 'w'); assert(fid ~= -1, 'Cannot open %s', file);
fprintf(fid, '%s', jsonencode(value, PrettyPrint=true)); fclose(fid);
end
```

Points that matter:

- `root` from `mfilename('fullpath')`, never from `pwd`: the scheduled task and `run`
  can start in any folder.
- Local functions go at the end of the script file (allowed in scripts since R2016b).
- `validation.json` is written last, so its presence means the run completed.
- Each campaign prints its own sentinel (`<CAMPAIGN>_COMPLETE <out>`); a run with branches
  can also print `<X>_BRANCH_COMPLETE <tag>` per branch.
- To reuse an earlier result (a reference fixture, a long precomputation), load it from
  its result folder by name. That folder is immutable, so the dependency is exact.
- Mark deliberate growth in loops with `%#ok<AGROW>` / `%#ok<SAGROW>` so `checkcode`
  output stays readable.

## 4. Opener for an interactive look

```matlab
%% open_results.m - load the newest COMPLETE result for inspection. Starts no solve.
root = fileparts(fileparts(mfilename('fullpath')));
d = dir(fullfile(root, 'results', '*', 'validation.json'));
assert(~isempty(d), 'No complete result folder found');
[~, k] = max([d.datenum]);
out = d(k).folder;
validation = jsondecode(fileread(fullfile(out, 'validation.json')));
summary    = jsondecode(fileread(fullfile(out, 'summary.json')));
cases = dir(fullfile(out, '*', 'case.mat'));
S = load(fullfile(cases(1).folder, cases(1).name));
disp(out); disp(validation);
fprintf('No solve is running. To rerun: run(''%s'')\n', fullfile(root, 'matlab', 'run_all.m'));
```

## 5. Plan, freeze, results documents

`<STUDY>_PLAN.md`, written before any run:

- The question in one sentence and what a pass would and would NOT establish.
- Cases and seeds. A re-test after a change uses NEW held-out seeds.
- Numbered controls (C1, C2, ...) each with a numeric pass criterion.
- "Freeze before execution. Preserve every baseline source and artifact. No parameter
  changes after first execution. Failures remain failures."
- A "Completion:" paragraph: frozen source / config / fixtures, all N cases run,
  per-case data saved, audit passed, aggregates published, scope matrix updated.

Freeze: `python3 scripts/freeze_hashes.py write <root>/<STUDY>_FREEZE.json <root>/<STUDY>_PLAN.md <root>/matlab/*.m`.
The JSON is a flat map `{file name: sha256}`. Copy it into the result folder after the
run; the audit checks the plan copy in the result root and the code copies in
`<out>/source/` against it.

`<STUDY>_RESULTS.md`, written after the audit, in the house report order (TL;DR, then
Test / How / Results / Conclusions / Ways to resolve; see `engineering-project`):

0. TL;DR: two or three lines with the outcome and its scope.
1. Test: the question, and what this is not (simulation evidence, not hardware).
2. How: run id, host and release, "the frozen plan, pre-execution source hashes and
   independent audit accompany the evidence", the exact MATLAB command and the audit
   command (`python3 audit_<study>.py <result-dir>`), "the saved JSON/MAT permit an
   audit without any simulation rerun", "no seed search or retuning followed the
   outcomes".
3. Results: table "Outcome against frozen criteria" (control | criterion | result |
   pass/fail | what this establishes), then what the independent audit recomputed and
   that it matched.
4. Conclusions: what the evidence supports and what it does not; vacuous metrics named.
5. Ways to resolve: missing measured inputs, failed controls, what the next step would
   need. Proposals only; the user decides on a new campaign.

Keep a completion matrix that separates "executable software evidence" from "physical
capability"; a passing software check never fills the second column.
