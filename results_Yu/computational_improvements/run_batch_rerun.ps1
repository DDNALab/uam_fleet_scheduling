# Rerun of the two batch runs whose solve succeeded but whose post-processing crashed
# (log_milestones could not negate a missing root bound; fixed in stage0_diagnose.py).
# The crashed outputs are kept under superseded_parser_crash/.
#   powershell -File run_batch_rerun.ps1
Set-Location $PSScriptRoot
$py = "..\..\.venv\Scripts\python.exe"
$ws = @("--warm-start", "consensus-mean", "--ws-subset-time", "300", "--ws-subset-gap", "0.01",
        "--ws-recourse-time", "120", "--ws-recourse-gap", "0.002", "--ws-parallel")
$f2 = @("--relax-implied-integers", "--passenger-flow")

$keep = "superseded_parser_crash"
foreach ($pair in @(@("ablation", "E3c_F1_implied"), @("validation", "seed60"))) {
    $dest = Join-Path $keep $pair[0]
    New-Item -ItemType Directory -Force $dest | Out-Null
    $src = Join-Path $pair[0] $pair[1]
    if (Test-Path $src) { Move-Item $src $dest }
    $log = "$($pair[0])_$($pair[1])_console.log"
    if (Test-Path $log) { Move-Item $log $keep }
}

function Invoke-Run($name, [string[]]$extra) {
    $log = ($name -replace "/", "_") + "_console.log"
    & $py -u run_full.py --name $name @extra *> $log
}

Invoke-Run "ablation/E3c_F1_implied" (@("--relax-implied-integers") + $ws)
Invoke-Run "validation/seed60" (@("--seed", "60") + $f2 + $ws)
