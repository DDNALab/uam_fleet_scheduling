# Final validation batch (run in this order; each step saves its output and is skipped when done):
#  1. a third selective re-optimization round for the seed-60 paired OOS comparison (all three policies);
#  2. training seed 61: A2-LD at 50 scenarios, then the paired OOS comparison S50/S100/S200;
#  3. early-termination benchmark on the five 200-scenario instances (seeds 60-64).
$py = "..\..\.venv\Scripts\python.exe"

# 1. seed 60, third re-optimization round (passes 1-4 are reloaded)
& $py -u evaluate_oos_paired.py --out oos_paired/seed60 --seed 60 --reopt-rounds 3 `
    --runs LD_final/seed60_S50 LD_final/seed60_S100 LD/S200 --labels S50 S100 S200 *> oos_paired\seed60_round3_console.log
& $py oos_paired_stats.py oos_paired/seed60 *> oos_paired\seed60_stats.log

# 2. seed 61
if (-not (Test-Path "LD_final\seed61_S50\certificate.json")) {
    & $py -u run_ld.py --name LD_final/seed61_S50 --seed 61 --scenarios 50 --no-consensus-candidate *> LD_final\seed61_S50_console.log
}
New-Item -ItemType Directory -Force oos_paired\seed61 | Out-Null
& $py -u evaluate_oos_paired.py --out oos_paired/seed61 --seed 61 --reopt-rounds 3 `
    --runs LD_final/seed61_S50 LD_final/seed61_S100 LD_final/seed61_S200 --labels S50 S100 S200 *> oos_paired\seed61_console.log
& $py oos_paired_stats.py oos_paired/seed61 *> oos_paired\seed61_stats.log

# 3. early termination on the 200-scenario instances
New-Item -ItemType Directory -Force LD_early | Out-Null
foreach ($s in 60, 61, 62, 63, 64) {
    if (Test-Path "LD_early\seed${s}_S200\certificate.json") { continue }
    & $py -u run_ld.py --name LD_early/seed${s}_S200 --seed $s --scenarios 200 --no-consensus-candidate --early-stop *> "LD_early\seed${s}_S200_console.log"
}
