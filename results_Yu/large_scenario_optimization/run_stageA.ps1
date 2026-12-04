# Stage A: scalability of the existing approach A1 (consensus warm start +
# extensive-form MILP), original formulation F0, unreduced nested scenario sets
# of the seed-60 ensemble (S50 = first 50, S100 = first 100 of the same draw).
# Settings are those of the validated A1 configuration (12 one-thread workers,
# wait-and-see 300 s / 1%, recourse 120 s / 0.2%). If the budget is spent before
# the extensive-form solve, HiGHS still gets 1,800 s outside the budget so that
# the root LP time and bound of the extensive form are documented.
#   powershell -File run_stageA.ps1
Set-Location (Join-Path $PSScriptRoot "..\computational_improvements")
$py = "..\..\.venv\Scripts\python.exe"
$ws = @("--warm-start", "consensus-mean", "--ws-subset-time", "300", "--ws-subset-gap", "0.01",
        "--ws-recourse-time", "120", "--ws-recourse-gap", "0.002", "--ws-parallel")
$log = "..\large_scenario_optimization\A1"
New-Item -ItemType Directory -Force $log | Out-Null

foreach ($k in 50, 100) {
    & $py -u run_full.py --name "../large_scenario_optimization/A1/S$k" --raw $k --retained $k `
        --no-reduction --min-solve 1800 @ws *> "$log\S${k}_console.log"
}
