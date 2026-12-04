# Multi-seed check of the simplest exact configuration: original formulation F0
# (no reformulation flags) + the same consensus warm start, seeds 61-64.
# Seed 60 is ablation/E3c_F0_original.
#   powershell -File run_batch_f0_seeds.ps1
Set-Location $PSScriptRoot
$py = "..\..\.venv\Scripts\python.exe"
$ws = @("--warm-start", "consensus-mean", "--ws-subset-time", "300", "--ws-subset-gap", "0.01",
        "--ws-recourse-time", "120", "--ws-recourse-gap", "0.002", "--ws-parallel")

function Invoke-Run($name, [string[]]$extra) {
    $log = ($name -replace "/", "_") + "_console.log"
    & $py -u run_full.py --name $name @extra *> $log
}

foreach ($seed in 61..64) {
    Invoke-Run "validation_F0/seed$seed" (@("--seed", "$seed") + $ws)
}
