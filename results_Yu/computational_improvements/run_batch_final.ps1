# Ablation, multi-seed validation and scenario scalability for the final
# configuration (E3_consensus). Runs sequentially so timings are clean.
#   powershell -File run_batch_final.ps1
Set-Location $PSScriptRoot
$py = "..\..\.venv\Scripts\python.exe"
$ws = @("--warm-start", "consensus-mean", "--ws-subset-time", "300", "--ws-subset-gap", "0.01",
        "--ws-recourse-time", "120", "--ws-recourse-gap", "0.002", "--ws-parallel")
$f2 = @("--relax-implied-integers", "--passenger-flow")

function Invoke-Run($name, [string[]]$extra) {
    $log = ($name -replace "/", "_") + "_console.log"
    & $py -u run_full.py --name $name @extra *> $log
}

# Ablation: is the reformulation still needed once the start is good?
Invoke-Run "ablation/E3c_F0_original" $ws
Invoke-Run "ablation/E3c_F1_implied" (@("--relax-implied-integers") + $ws)

# Multi-seed validation (same configuration, no per-seed tuning)
foreach ($seed in 60..64) {
    Invoke-Run "validation/seed$seed" (@("--seed", "$seed") + $f2 + $ws)
}

# Scenario scalability on the seed-60 raw set
foreach ($k in 10, 15, 20, 30) {
    Invoke-Run "scalability/S$k" (@("--retained", "$k") + $f2 + $ws)
}
Invoke-Run "scalability/S50" (@("--retained", "50", "--no-reduction") + $f2 + $ws)
