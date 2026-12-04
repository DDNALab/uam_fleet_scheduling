"""
Paired statistics for evaluate_oos_paired.py output.

Per policy A (equal scenario probabilities pi_s = 1/N) the risk-adjusted
objective is written in Rockafellar-Uryasev form at A's empirical VaR:

    phi_s^A = (P_s - C1) - theta * VaR_A - theta/(1-alpha) * (L_s - VaR_A)^+,
    objective_A = mean_s phi_s^A        (exactly the empirical objective).

phi^A is the influence-function representation of the CVaR estimator (the
estimated VaR has no first-order effect), so the paired differences
D_s = phi_s^A - phi_s^B give a CLT (t) interval for the objective difference.
A paired bootstrap (scenarios resampled jointly, VaR/CVaR recomputed for each
policy in every replicate) gives percentile intervals for the objective and
for every component: expected profit, booked/on-demand service rates,
expected service loss, VaR, CVaR.

Residual optimization uncertainty: the evaluated objectives are LOWER bounds
(feasible recourse).  The true sample values satisfy LB_A <= V_A <= UB_A, so
the true sample difference lies in [LB_A - UB_B, UB_A - LB_B].  The combined
interval widens the sampling interval by the optimization gaps:
    [ci_lo - (UB_B - LB_B),  ci_hi + (UB_A - LB_A)].

Decision (margin delta, relative to the objective):
    significant       combined interval excludes 0
    practically different   combined interval outside [-delta, delta]
    practically equivalent  combined interval inside [-delta, delta]
    otherwise inconclusive  (non-significance is NOT read as equivalence)

    python oos_paired_stats.py oos_paired/seed60 [--margins 0.005 0.01]
"""

import argparse
import itertools
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def var_cvar_sorted(L, alpha):
    """Equal-probability empirical VaR/CVaR along the last axis."""
    n = L.shape[-1]
    k = int(np.ceil(alpha * n - 1e-9)) - 1
    var = np.sort(L, axis=-1)[..., k]
    cvar = var + np.maximum(L - var[..., None], 0.0).mean(axis=-1) / (1.0 - alpha)
    return var, cvar


def metrics(d, idx, alpha, theta):
    sel = (lambda a: a[idx]) if idx is not None else (lambda a: a)
    P, L = sel(d["profit_minus_c1"]), sel(d["loss"])
    var, cvar = var_cvar_sorted(L, alpha)
    return {"objective": P.mean(-1) - theta * cvar, "expected_profit_minus_c1": P.mean(-1),
            "expected_loss": L.mean(-1), "var": var, "cvar": cvar,
            "booked_service_rate": 1 - sel(d["unserved_booked"]).sum(-1) / sel(d["booked_total"]).sum(-1),
            "ondemand_service_rate": 1 - sel(d["unserved_ondemand"]).sum(-1) / sel(d["ondemand_total"]).sum(-1)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--labels", nargs="*", default=None)
    ap.add_argument("--boot", type=int, default=5000)
    ap.add_argument("--margins", nargs="*", type=float, default=[0.005, 0.01])
    args = ap.parse_args(argv)
    folder = HERE / args.folder
    meta = json.loads((folder / "meta.json").read_text())
    alpha, theta = meta["alpha"], meta["theta"]
    labels = args.labels or meta["args"]["labels"]
    data, summ = {}, {}
    for lab in labels:
        ps = json.loads((folder / lab / "per_scenario.json").read_text())
        data[lab] = {k: np.array(ps[k], dtype=float) for k in ("profit_minus_c1", "loss", "unserved_booked",
                                                                "unserved_ondemand", "booked_total", "ondemand_total")}
        summ[lab] = json.loads((folder / lab / "summary.json").read_text())
        assert ps["ids"] == json.loads((folder / labels[0] / "per_scenario.json").read_text())["ids"]
    n = len(data[labels[0]]["loss"])
    lam_max = theta / (1 - alpha)
    rng = np.random.default_rng(0)
    boot_idx = rng.integers(0, n, size=(args.boot, n))
    try:
        from scipy import stats as sst
        tq = float(sst.t.ppf(0.975, n - 1))
    except ImportError:  # normal quantile (n = 500: t and z agree to 3 digits)
        tq = 1.959963984540054

    out = {"meta": meta, "policies": {}, "pairs": {}}
    for lab in labels:
        point = {k: float(v) for k, v in metrics(data[lab], None, alpha, theta).items()}
        boot = metrics(data[lab], boot_idx, alpha, theta)
        ci = {k: [float(np.quantile(v, 0.025)), float(np.quantile(v, 0.975))] for k, v in boot.items()}
        s = summ[lab]
        out["policies"][lab] = {"point": point, "bootstrap_ci95": ci, "lb": s["lb"], "ub": s["ub"],
                                "optimization_gap_abs": s["abs_gap"], "optimization_gap_rel": s["rel_gap"],
                                "in_sample_lb": s["in_sample_lb"], "in_sample_ub": s["in_sample_ub"],
                                "check_point_equals_lb": abs(point["objective"] - s["lb"]) < 1e-6 * abs(s["lb"])}

    for a, b in itertools.combinations(labels, 2):
        da, db = data[a], data[b]
        pa, pb = out["policies"][a]["point"], out["policies"][b]["point"]
        phi = {}
        for lab, d, pt in ((a, da, pa), (b, db, pb)):
            phi[lab] = d["profit_minus_c1"] - theta * pt["var"] - lam_max * np.maximum(d["loss"] - pt["var"], 0.0)
        D = phi[a] - phi[b]
        diff = float(D.mean())
        se = float(D.std(ddof=1) / np.sqrt(n))
        t_ci = [diff - tq * se, diff + tq * se]
        bA, bB = metrics(da, boot_idx, alpha, theta), metrics(db, boot_idx, alpha, theta)
        boot_ci = {k: [float(np.quantile(bA[k] - bB[k], 0.025)), float(np.quantile(bA[k] - bB[k], 0.975))]
                   for k in bA}
        point_diff = {k: pa[k] - pb[k] for k in pa}
        gA, gB = summ[a]["abs_gap"], summ[b]["abs_gap"]
        lo = min(t_ci[0], boot_ci["objective"][0]) - gB
        hi = max(t_ci[1], boot_ci["objective"][1]) + gA
        scale = 0.5 * (abs(summ[a]["lb"]) + abs(summ[b]["lb"]))
        decisions = {}
        for m in args.margins:
            delta = m * scale
            if lo > delta or hi < -delta:
                dec = "practically different"
            elif -delta <= lo and hi <= delta:
                dec = "practically equivalent"
            else:
                dec = "inconclusive"
            decisions["%g" % m] = {"delta": delta, "decision": dec}
        out["pairs"]["%s - %s" % (a, b)] = {
            "objective_difference": diff, "check_equals_point_difference": abs(diff - point_diff["objective"]) < 1e-6 * scale,
            "paired_se": se, "t_ci95": t_ci, "bootstrap_ci95": boot_ci, "point_difference": point_diff,
            "optimization_interval_of_sample_difference": [summ[a]["lb"] - summ[b]["ub"], summ[a]["ub"] - summ[b]["lb"]],
            "combined_interval": [lo, hi],
            "statistically_significant_lb_estimates": bool(t_ci[0] > 0 or t_ci[1] < 0),
            "significant_after_optimization_uncertainty": bool(lo > 0 or hi < 0),
            "decisions": decisions,
            "share_scenarios_A_better": float(np.mean(D > 0)),
            "correlation_of_phi": float(np.corrcoef(phi[a], phi[b])[0, 1])}
    (folder / "paired_stats.json").write_text(json.dumps(out, indent=1))
    rows = []
    for lab, v in out["policies"].items():
        p, c = v["point"], v["bootstrap_ci95"]
        rows.append("%-6s obj %.1f [%.1f, %.1f]  LB %.1f UB %.1f (opt gap %.1f = %.2f%%)  profit %.1f  booked %.4f  "
                    "on-demand %.4f  E[loss] %.2f  VaR %.1f  CVaR %.2f"
                    % (lab, p["objective"], c["objective"][0], c["objective"][1], v["lb"], v["ub"],
                       v["optimization_gap_abs"], 100 * (v["optimization_gap_rel"] or float("nan")),
                       p["expected_profit_minus_c1"],
                       p["booked_service_rate"], p["ondemand_service_rate"], p["expected_loss"], p["var"], p["cvar"]))
    for k, v in out["pairs"].items():
        rows.append("%-12s diff %.1f  t-CI [%.1f, %.1f]  boot [%.1f, %.1f]  opt-interval [%.1f, %.1f]  combined "
                    "[%.1f, %.1f]  %s"
                    % (k, v["objective_difference"], *v["t_ci95"], *v["bootstrap_ci95"]["objective"],
                       *v["optimization_interval_of_sample_difference"], *v["combined_interval"],
                       {m: d["decision"] for m, d in v["decisions"].items()}))
    (folder / "paired_stats.txt").write_text("\n".join(rows) + "\n")
    print("\n".join(rows))


if __name__ == "__main__":
    main()
