# Stage B (parallel scaling) and out-of-sample (500 independent scenarios) runs.
# Run after A1/S100 has finished so that timings are not distorted.
# Each step writes its own output as soon as it completes; finished steps are skipped.
$py = "..\..\.venv\Scripts\python.exe"
New-Item -ItemType Directory -Force stageB, oos_logs | Out-Null

function Invoke-Oos($run, $extra, $tag) {
    if (Test-Path "$run\out_of_sample.json") { return }
    & $py -u evaluate_oos.py --run $run --scenarios 500 @extra *> "oos_logs\$tag.log"
}

# 1. Out-of-sample, seed 60: plans optimized on 50, 100, 200 scenarios (A2-LD) and A1's plan at 50.
Invoke-Oos "LD_final/seed60_S50" @() "seed60_S50"
Invoke-Oos "LD_final/seed60_S100" @() "seed60_S100"
Invoke-Oos "LD/S200" @() "seed60_S200"
Invoke-Oos "A1/S50" @("--policy-file", "warm_start_policy.json", "--seed", "60", "--in-sample", "80121.46690118143") "A1_seed60_S50"
# A1 at 100 scenarios ended at its start (no better incumbent, no bound), so its plan is the warm start.
Invoke-Oos "A1/S100" @("--policy-file", "warm_start_policy.json", "--seed", "60", "--in-sample", "83158.65553923295") "A1_seed60_S100"

# 2. Stage B: fixed-plan recourse on the 50 scenarios of seed 60 with 1..24 workers.
if (-not (Test-Path "stageB\S50_scaling.csv")) {
    & $py -u stageB_parallel.py --run LD_final/seed60_S50 --workers-list 1 2 4 8 16 24 *> "stageB\S50_console.log"
}

# 3. Out-of-sample for the 200-scenario plans of seeds 61-64.
foreach ($s in 61, 62, 63, 64) { Invoke-Oos "LD_final/seed$($s)_S200" @() "seed$($s)_S200" }
