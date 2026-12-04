# Final-configuration A2-LD runs (code after the first-stage-row fix,
# averaged-plan candidate skipped). Each run writes its own folder as it finishes.
$py = "..\..\.venv\Scripts\python.exe"
$runs = @(
    @{seed = 60; S = 50}, @{seed = 60; S = 100},
    @{seed = 61; S = 100}, @{seed = 62; S = 100}, @{seed = 63; S = 100}, @{seed = 64; S = 100},
    @{seed = 61; S = 200}, @{seed = 62; S = 200}, @{seed = 63; S = 200}, @{seed = 64; S = 200}
)
New-Item -ItemType Directory -Force LD_final | Out-Null
foreach ($r in $runs) {
    $name = "LD_final/seed$($r.seed)_S$($r.S)"
    if (Test-Path "$name\certificate.json") { continue }
    & $py -u run_ld.py --name $name --seed $r.seed --scenarios $r.S --no-consensus-candidate *> "LD_final\seed$($r.seed)_S$($r.S)_console.log"
}
