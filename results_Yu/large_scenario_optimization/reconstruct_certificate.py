"""
Recompute an A2-LD certificate from its saved data, without any solver.

Reads <run>/certificate.json and <run>/certificate_data.npz/.json (written by
run_ld.py and validate_a2ld_small.py) and recomputes

  LB = sum_s pi_s (P_s - C1) - theta * CVaR_alpha(L)       (audited columns,
       Rockafellar-Uryasev with zeta = empirical VaR)
  UB_lag = sum_s pi_s U_s(mu_s) + sum_j |sum_s pi_s mu_sj| * box_j
  UB = min(UB_L-shaped, UB_lag)

and checks them against the stored certificate (relative tolerance 1e-9) and
LB <= UB.  Runs that predate certificate_data (before this change) are reported
as 'no data'.

    python reconstruct_certificate.py LD_final/seed60_S200 [...]
"""

import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def cvar_objective(profit, loss, p, alpha, theta):
    order = np.argsort(loss, kind="stable")
    cum, var = 0.0, float(loss[order[-1]])
    for i in order:
        cum += p[i]
        if cum >= alpha - 1e-12:
            var = float(loss[i])
            break
    cvar = var + float(p @ np.maximum(loss - var, 0.0)) / (1.0 - alpha)
    return float(p @ profit) - theta * cvar, var, cvar


def reconstruct(folder, rtol=1e-9):
    folder = Path(folder)
    cert = json.loads((folder / "certificate.json").read_text())
    if not (folder / "certificate_data.npz").exists():
        return {"run": str(folder), "matches": None, "note": "no certificate data"}
    d = np.load(folder / "certificate_data.npz", allow_pickle=False)
    s = json.loads((folder / "certificate_data.json").read_text())
    alpha, theta = cert["theta_alpha"]["alpha"], cert["theta_alpha"]["theta"]
    p = d["probabilities"]
    out = {"run": str(folder), "probability_sum": float(p.sum())}
    lb, var, cvar = cvar_objective(d["audited_profit_minus_c1"], d["audited_loss"], p, alpha, theta)
    out.update({"lb": lb, "var": var, "cvar": cvar})
    ubs = [s["lshaped_bound"]]
    if "lagrangian_subproblem_bound" in d.files:
        U = d["lagrangian_subproblem_bound"]
        if np.all(np.isfinite(U)):
            corr = float(np.abs(p @ d["mu"]) @ d["box"])
            out["ub_lagrangian"] = float(p @ U) + corr
            out["ub_lagrangian_correction"] = corr
            ubs.append(out["ub_lagrangian"])
        out["lagrangian_exact_subproblems"] = int(np.sum(d["lagrangian_subproblem_status"] == "Optimal"))
        out["lagrangian_time_limited_subproblems"] = int(len(U) - out["lagrangian_exact_subproblems"])
    out["ub"] = min(ubs)

    def close(a, b):
        return a is not None and b is not None and abs(a - b) <= rtol * max(1.0, abs(b))
    out["lb_matches"] = close(out["lb"], cert["lb"])
    out["ub_matches"] = close(out["ub"], cert["ub"])
    out["ub_lagrangian_matches"] = close(out.get("ub_lagrangian"), cert.get("ub_lagrangian")) \
        if cert.get("ub_lagrangian") is not None else None
    out["lb_le_ub"] = out["lb"] <= out["ub"] + 1e-6 * max(1.0, abs(out["ub"]))
    out["rel_gap"] = (out["ub"] - out["lb"]) / out["lb"] if out["lb"] > 0 else None
    out["matches"] = bool(out["lb_matches"] and out["ub_matches"] and out["lb_le_ub"]
                          and out["ub_lagrangian_matches"] is not False)
    return out


if __name__ == "__main__":
    rows = [reconstruct(HERE / a) for a in sys.argv[1:]]
    print(json.dumps(rows, indent=1))
    bad = [r["run"] for r in rows if r["matches"] is False]
    if bad:
        raise SystemExit("certificate mismatch: %s" % bad)
