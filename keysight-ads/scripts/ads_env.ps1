# ads_env.ps1 - environment for headless Keysight ADS (hpeesofsim, ADS Python, spicetoads) on a Windows host.
# Dot-source it in the PowerShell session that runs the simulator:   . .\ads_env.ps1
# ads_remote.sh inlines this file in front of every remote snippet.
#
# ADS_ROOT overrides the install root (default: the ADS 2027 default install path).
# Sets: HPEESOF_DIR, SIMARCH, PATH, PYTHONHOME. Defines: $b (root), $AdsPy (ADS Python),
#       Run-ADS <net> [timeout_s], Invoke-SpiceToAds <in> <out> [dialect] [log].

$b = if ($env:ADS_ROOT) { $env:ADS_ROOT } else { "C:\Program Files\Keysight\ADS2027" }
if (-not (Test-Path "$b\bin\hpeesofsim.exe")) { "ERR: $b\bin\hpeesofsim.exe not found (set ADS_ROOT to the ADS install root)" }

$env:HPEESOF_DIR = $b
$env:SIMARCH     = "win32_64"
# hpeesofsim loads the Python DLL of the bundled interpreter, so tools\python must be on PATH.
$env:PATH        = "$b\bin;$b\lib\win32_64;$b\tools\python;$env:PATH"
$env:PYTHONHOME  = "$b\tools\python"
$AdsPy           = "$b\tools\python\python.exe"

function Run-ADS([string]$net, [int]$tmo = 3600) {
    # Runs hpeesofsim on one netlist in the current folder. Writes <base>.out / <base>.err next to it.
    # The exit code alone is not a verdict: check the log and the end time (see the skill).
    $base = [IO.Path]::GetFileNameWithoutExtension($net)
    $p = Start-Process "$b\bin\hpeesofsim.exe" -ArgumentList $net -NoNewWindow -PassThru `
        -RedirectStandardOutput "$base.out" -RedirectStandardError "$base.err"
    $null = $p.Handle   # keep the process handle so ExitCode is readable after exit
    if (-not $p.WaitForExit($tmo * 1000)) {
        try { $p.Kill() } catch {}
        return "$base TIMEOUT after $tmo s (killed its own hpeesofsim, PID $($p.Id))"
    }
    return "$base exit $($p.ExitCode)"
}

function Invoke-SpiceToAds([string]$in, [string]$out, [string]$dialect = "pspice", [string]$log = "") {
    # Keysight's SPICE -> ADS netlist translator (spicetoads), run as a module of the ADS Python.
    # Dialects: pspice | ltspice. Return codes of the CLI: 0 success, 2 usage error, 3 translation failed.
    $w    = (Get-Location).Path
    $inP  = if ([IO.Path]::IsPathRooted($in))  { $in }  else { Join-Path $w $in }
    $outP = if ([IO.Path]::IsPathRooted($out)) { $out } else { Join-Path $w $out }
    $a = @("-m", "keysight.ads.spice_translator.cli.spicetoads", $inP, $outP, "--dialect", $dialect)
    if ($log) { $a += @("--log", $(if ([IO.Path]::IsPathRooted($log)) { $log } else { Join-Path $w $log })) }
    $old = $env:PYTHONPATH
    $env:PYTHONPATH = "$b\spice_translator"
    try { & $AdsPy @a 2>&1 | Out-String -Width 300 } finally { $env:PYTHONPATH = $old }
    "spicetoads exit $LASTEXITCODE"
}
