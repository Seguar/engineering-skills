# Headless runs: workstation and simulation server

Read this before you launch MATLAB anywhere. Placeholders: `<root>` = the project's code
root on the machine that runs MATLAB, `<proj>` = a short project tag, `<stage>` = what
this launch does (`bootstrap`, `reference`, `system`, ...), `<key>` = the key file named
for the simulation server (SSH alias `sim-server`) in `~/.ssh/config`, `<user>` = the
server account that holds the RDP session, `<release>` = the MATLAB release folder.

## 1. Workstation

```
matlab -wait -batch "addpath('<root>/matlab'); run('<root>/matlab/<entry>.m')" -logfile "<root>/logs/<stage>_<stamp>.log"
echo $LASTEXITCODE        # PowerShell; in Git Bash: echo $?
```

- `-wait` (Windows): the MathWorks page "matlab (Windows)" says "To capture the exit
  code, start MATLAB with the `-wait` option"; without it the launcher can return before
  MATLAB ends and the exit code you read is not MATLAB's. Harmless on a run that blocks
  anyway. The server tasks of section 2 passed the exit code without it.

- `-batch "<statement>"`: no desktop, no splash, runs the statement, exits. Exit code 0
  on success, non-zero when an error escapes the statement. Do not combine it with `-r`
  (`-r` is for interactive starts). Settings changes are disabled.
- `-batch` still shows figure windows unless you add `-noFigureWindows` or create
  figures with `'Visible','off'`. On the workstation do one of the two, because a figure
  window steals the screen.
- Code that opens a dialog needing user input throws an error under `-batch`; keep
  `uigetfile`, `inputdlg` and similar out of batch code paths.
- `-sd "<folder>"` sets the start folder; the template code does not depend on it,
  because it derives paths from `mfilename('fullpath')`.
- Quote with care: the whole statement is one argument in double quotes; MATLAB strings
  inside it use single quotes. In PowerShell a single quote inside a single-quoted
  string is doubled (`''`).
- Use forward slashes in MATLAB paths; MATLAB on Windows accepts them and the same
  statement then works on a Linux host.
- Keep workstation runs short (a bootstrap, a smoke test, a small figure). Heavy work
  goes to the simulation server (SKILL.md section 2).

## 2. Simulation server: launch through an interactive scheduled task

Why this way: a process started straight from the SSH shell lives in a non-interactive
session and dies or hangs with the connection; a task with `LogonType Interactive` runs
in the server account's logged-on RDP session, survives SSH, and records the exit code
in `LastTaskResult`.

Steps:

1. Edit the code on the workstation. Copy only the changed files:
   `scp -i <key> -o IdentitiesOnly=yes -o BatchMode=yes <files.m> sim-server:<root>/matlab/`
2. Check the server is free enough: `Get-Process MATLAB*,CST* | Select Id,SessionId,CPU`.
   Another session's run there is not yours to stop.
3. Build the remote PowerShell script, encode it, send it in one SSH call (below).
4. Poll the task and the log (section 4).
5. When the run is complete, copy the small files home with the same `scp` options
   (`scp -r ... sim-server:<root>/results/<run-id> <local-results>/`, or only its JSON,
   CSV, logs and figures when the MAT files are large). Large MAT files may stay on the
   server; say in the results document where they are.

Launch script (PowerShell on the workstation; the recipe that worked):

```powershell
$stamp  = Get-Date -Format yyyyMMdd_HHmmss
$name   = '<proj>_<stage>_' + $stamp
$remote = @'
$ProgressPreference = 'SilentlyContinue'
$exe = 'C:\Program Files\MATLAB\<release>\bin\matlab.exe'
$arg = '-logfile <root>\<stage>_launch___STAMP__.log -batch "addpath(''<root>/matlab''); run(''<root>/matlab/<entry>.m'');"'
$a = New-ScheduledTaskAction -Execute $exe -Argument $arg -WorkingDirectory '<root>'
$p = New-ScheduledTaskPrincipal -UserId '<user>' -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName '__NAME__' -Action $a -Principal $p | Out-Null
Start-ScheduledTask -TaskName '__NAME__'
Start-Sleep -Seconds 5
Disable-ScheduledTask -TaskName '__NAME__' | Out-Null
Get-ScheduledTaskInfo -TaskName '__NAME__' | Select LastTaskResult,LastRunTime
'@
$remote = $remote -replace '__STAMP__', $stamp -replace '__NAME__', $name
$enc = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($remote))
ssh -i "$env:USERPROFILE/.ssh/<key>" -o IdentitiesOnly=yes -o BatchMode=yes sim-server "powershell -NoProfile -EncodedCommand $enc"
Write-Output $name
```

Notes:

- The remote script is a single-quoted here-string (`@' ... '@`), so nothing in it is
  expanded on the workstation; the two tags are filled in by `-replace`. Inside the
  single-quoted `$arg`, a MATLAB single quote is written twice (`''`).
- `-EncodedCommand` takes Base64 of UTF-16LE text. It avoids every quoting layer
  between the workstation shell, SSH, the server's cmd shell and PowerShell.
- `$ProgressPreference = 'SilentlyContinue'` must be the first remote line. Without it
  the output is buried in `#< CLIXML` progress records ("Preparing modules for first
  use.") from the ScheduledTasks module.
- A unique task name per launch (`<proj>_<stage>_<stamp>`) keeps old tasks and their
  results readable; `-Force` is only needed when you reuse a name.
- No trigger is registered: the task runs only when started, and `Disable-ScheduledTask`
  after the start makes a stray re-run impossible.
- Pick the release explicitly in the path (a server can have several releases
  installed). Use the release the project's results were made with.
- Record the release path, the RDP-session account and the server shell in your setup
  notes (SKILL.md section 8).

## 3. Pre-flight lint gate

Put a parse check in front of the entry script in the same `-batch` statement, so a
syntax slip fails in seconds instead of after a long queue:

```matlab
addpath('<root>/matlab');
files = {'run_all','link_config','validate_link'};   % the project's entry, config, checks
for k = 1:numel(files)
    issues = checkcode(which(files{k}), '-id');
    for i = 1:numel(issues)
        fprintf('%s:%d %s %s\n', files{k}, issues(i).line, issues(i).id, issues(i).message);
    end
end
run('<root>/matlab/run_all.m');
```

Earlier scripts also asserted that no issue had the id `'PARSE'`; that id is not
verified. A safer hard gate is to call each function once on a tiny fixture before the
campaign starts (the bootstrap pattern): a syntax error then raises at once and the
batch exits non-zero.

## 4. Monitoring

| Question | Command (PowerShell on the server, via the encoded SSH call) |
|---|---|
| Is the task still running? | `Get-ScheduledTaskInfo -TaskName <t> \| Select LastTaskResult,LastRunTime` |
| Which MATLAB processes live, in which session? | `Get-Process MATLAB* \| Select Id,SessionId,CPU,MainWindowTitle` |
| Progress | `Get-Content <root>\<stage>_launch_<stamp>.log -Tail 60` or the run's `progress.json` |
| Was it a clean end? | `LastTaskResult` 0 and the sentinel `<NAME>_COMPLETE <out>` in the log |

`LastTaskResult` values seen: 267009 (0x41301, task running), 0 (MATLAB exited 0),
1 (an uncaught MATLAB error; `-batch` passes the exit code through the task).

Reading a failed log:

- Error text in a `-logfile` is wrapped in brace + backspace markers (`{\bError ...}\b`).
  Search for `Error` and for your sentinel instead of matching whole lines.
- A stack that ends in `Error in run (line N) evalin('caller', ...)` comes from starting
  the script with `run(...)`; the useful frame is the one above it.
- Your own `catch err, disp(getReport(err,'extended'))` prints the full stack before the
  rethrow, so the log carries it even when the task only shows 1.

## 5. The bootstrap run

Run it once per machine and release before real work. It answers "does this machine
have what the code needs" without a long run.

```matlab
root = fileparts(fileparts(mfilename('fullpath')));
out  = fullfile(root, 'results', ['bootstrap_' char(datetime('now','Format','yyyyMMdd_HHmmss'))]);
mkdir(out); diary(fullfile(out, 'run.log'));
try
    report.release = version('-release');
    report.ver     = ver;                         % toolboxes visible to this run
    need = {'fft','filter','awgn'};               % functions the project calls
    for k = 1:numel(need)
        report.capabilities(k).name  = need{k};
        report.capabilities(k).found = ~isempty(which(need{k}));
    end
    try
        report.gpu = evalc('gpuDevice');
    catch e
        report.gpu = ['none: ' e.message];
    end
    rng(17, 'twister'); x = randn(1024, 1);       % seeded smoke fixture
    X = fft(x); assert(abs(sum(abs(x).^2) - sum(abs(X).^2)/numel(x)) < 1e-9, 'Parseval smoke check failed');
    save(fullfile(out, 'bootstrap.mat'), 'report', 'x', '-v7');
    fid = fopen(fullfile(out, 'environment.json'), 'w'); assert(fid ~= -1, 'Cannot open output JSON');
    fprintf(fid, '%s', jsonencode(report, PrettyPrint=true)); fclose(fid);
    disp(struct2table(report.capabilities));
    fprintf('BOOTSTRAP_OK %s\n', out);
catch err
    disp(getReport(err, 'extended')); diary off; rethrow(err);
end
diary off;
```

The fixture here is a neutral example (Parseval on a seeded FFT); use one that touches
the toolboxes the project needs. `awgn` needs the Communications Toolbox: a `found=false`
row is the answer you were looking for, not an error.

## 6. Inspection desktop on the server (only when the user asks)

`-batch` runs leave nothing on screen. When the user wants to look at results, launch
the same interactive task with `-desktop -r "run('<root>/matlab/open_results.m')"
-logfile <root>\desktop.log` instead of `-batch`. The opener loads the newest complete
result and starts no solve. Tell the user exactly that: "MATLAB is open for inspection;
no simulation is running." Never do this on the workstation while the user works.
