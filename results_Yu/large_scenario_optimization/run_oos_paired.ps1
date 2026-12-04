# Paired out-of-sample comparison of the A2-LD policies trained on 50, 100 and
# 200 scenarios (500 independent scenarios, valid fixed-policy LB and UB).
# Finished passes are reloaded, so the script can be re-run after an interruption.
param([int]$seed = 60)
$py = "..\..\.venv\Scripts\python.exe"
New-Item -ItemType Directory -Force "oos_paired\seed$seed" | Out-Null
if ($seed -eq 60) { $runs = @("LD_final/seed60_S50", "LD_final/seed60_S100", "LD/S200") }
else { $runs = @("LD_final/seed${seed}_S50", "LD_final/seed${seed}_S100", "LD_final/seed${seed}_S200") }
& $py -u evaluate_oos_paired.py --out "oos_paired/seed$seed" --seed $seed --runs @runs --labels S50 S100 S200 *> "oos_paired\seed${seed}_console.log"
& $py oos_paired_stats.py "oos_paired/seed$seed" *> "oos_paired\seed${seed}_stats.log"
