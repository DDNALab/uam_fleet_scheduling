"""How much could time-capped recourse solves understate an out-of-sample value?

Uses the per-scenario solver details of oos_diag/LD_S200/out_of_sample.json.
Each scenario's recourse MILP reports its objective (feasible) and its dual
bound.  The out-of-sample objective (expected profit minus the CVaR term) is
evaluated from the feasible solutions; the bound side gives how much better
each scenario's recourse could be at most.
"""
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
o = json.loads((HERE / "LD_S200" / "out_of_sample.json").read_text())
per = o["recourse_per_scenario"]
gaps = np.array([v["gap"] for v in per.values()], dtype=float)
obj = np.array([v["objective"] for v in per.values()], dtype=float)
bnd = np.array([v["bound"] if v["bound"] is not None else np.nan for v in per.values()], dtype=float)
status = [v["status"] for v in per.values()]
n = len(gaps)
report = {
    "scenarios": n,
    "out_of_sample_objective": o["out_of_sample_objective"],
    "time_limited": sum(1 for s in status if s != "Optimal"),
    "gap_le_0.2pct": int((gaps <= 0.002 + 1e-9).sum()),
    "gap_gt_1pct": int((gaps > 0.01).sum()),
    "gap_gt_10pct": int((gaps > 0.10).sum()),
    "gap_quantiles": {q: float(np.quantile(gaps, q)) for q in (0.5, 0.9, 0.99, 1.0)},
    "mean_abs_objective": float(np.mean(np.abs(obj))),
    "mean_recourse_bound_minus_objective": float(np.nanmean(np.abs(bnd - obj))),
    "objective_of_max_gap_scenario": float(obj[np.argmax(gaps)]),
    "bound_of_max_gap_scenario": float(bnd[np.argmax(gaps)]),
}
(HERE / "LD_S200_gap_analysis.json").write_text(json.dumps(report, indent=1))
print(json.dumps(report, indent=1))
