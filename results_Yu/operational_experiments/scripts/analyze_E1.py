"""
E1 -- value of stochastic preparation (policy benchmarks).

    python analyze_E1.py <seed> <eval-name> [<ws-eval-name>]
e.g.  python analyze_E1.py 60 seed60_screen100
      python analyze_E1.py 60 seed60_confirm500 seed60_ws500

All policies are evaluated on IDENTICAL scenarios (same eval folder), so every
comparison is paired.  Value measures (signs NOT forced):
    VSS  = Z_TS-RN - Z_EV        (risk-neutral criterion)
    VOP  = Z_TS-RN - Z_BO        (risk-neutral criterion)
    EVPI = Z_WS    - Z_TS-RN     (risk-neutral criterion)
and the same comparisons under the common risk-adjusted criterion
(alpha 0.9, theta 22, omega (2,1)) with TS-CVaR in place of TS-RN.
Z values are optimized fixed-policy values known only within [LB, UB]
(recourse incumbents / dual bounds); the difference of two such values lies in
[LB_A - UB_B, UB_A - LB_B].  Percentages use the stated denominator
(the LB of the reference policy, i.e. its best certified feasible value).
For WS the "incumbent sum" is a feasible (lower) value, NOT an upper bound;
the WS upper bound is the sum of per-scenario MILP dual bounds.  The WS lower value
uses per scenario max(WS incumbent, best recourse value of any evaluated policy),
which is feasible for the wait-and-see problem.
"""

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analysis_lib as A  # noqa: E402
import opx_lib as X  # noqa: E402

OPX = X.OPX
POLICIES = ["EV", "BO", "TS-RN", "TS-CVaR"]
ROWS = [("first stage", None),
        ("initial fleet x0", "E_x0"), ("planned departures sum n", "E_planned_departures"),
        ("reserved charger-periods sum b", "E_reserved_charger_periods"),
        ("recourse", None),
        ("departures", "E_departures"), ("added flights", "E_added"), ("cancelled flights", "E_cancelled"),
        ("emergency charger-periods", "E_emergency_charger_periods"), ("charging sessions", "E_charges"),
        ("charged energy (kWh)", "E_charged_energy_kwh"),
        ("service", None),
        ("booked service rate", "booked_service_rate"), ("on-demand service rate", "ondemand_service_rate"),
        ("E unserved booked", "expected_unserved_booked"), ("E unserved on-demand", "expected_unserved_ondemand"),
        ("P(any booked failure)", "p_any_failure_booked"), ("P(any on-demand failure)", "p_any_failure_ondemand"),
        ("mean wait booked (periods)", "mean_wait_booked_periods"),
        ("mean wait on-demand (periods)", "mean_wait_ondemand_periods"),
        ("tail (loss = 2 U_B + U_O)", None),
        ("VaR 0.90", "var_0.9"), ("CVaR 0.90", "cvar_0.9"), ("CVaR 0.95", "cvar_0.95"),
        ("q95 unserved total", "unserved_total_q95"),
        ("objective decomposition (expected)", None),
        ("revenue booked", "E_revenue_booked"), ("revenue on-demand", "E_revenue_ondemand"),
        ("charging cost", "E_charging_cost"), ("operating cost", "E_operating_cost"),
        ("emergency charging cost", "E_emergency_cost"), ("added-flight cost", "E_added_cost"),
        ("cancellation cost", "E_cancelled_cost"), ("penalty booked", "E_penalty_booked"),
        ("penalty on-demand", "E_penalty_ondemand"), ("fleet cost", "E_fleet_cost"),
        ("reservation cost", "E_reservation_cost"), ("commitment cost", "E_commitment_cost"),
        ("net profit (reconciled)", "E_net_profit")]


def interval(a, b):
    """bounds of Z_A - Z_B from (LB, UB) pairs"""
    return [a[0] - b[1], a[1] - b[0]]


def measure(name, perA, perB, bA, bB, key, theta, denom, denom_label):
    out = {"measure": name, "criterion": "risk-neutral" if theta == 0 else "risk-adjusted (0.9, 22, (2,1))",
           "point_lb_based": bA[0] - bB[0], "opt_interval": interval(bA, bB),
           "denominator": denom, "denominator_label": denom_label}
    out["pct_point"] = 100 * out["point_lb_based"] / abs(denom)
    out["pct_interval"] = [100 * v / abs(denom) for v in out["opt_interval"]]
    if perA is not None and perB is not None:
        p = A.paired(perA, perB, key, bA, bB, theta=theta)
        out.update({k: p[k] for k in ("diff", "boot_ci", "combined", "decision", "robust_sign",
                                      "profit_diff", "profit_diff_boot", "cvar_diff", "cvar_diff_boot")})
    return out


def ws_values(ws_per, pers, ids):
    """per-scenario WS lower values = max(WS incumbent, best policy recourse); upper = WS bound"""
    inc = np.array(ws_per["rn"]["profit_minus_c1"], float)
    upper = np.array([ws_per["upper"][str(s)]["0.0"] for s in ids], float)  # bound at lambda = 0
    best = inc.copy()
    for per in pers.values():
        assert per["ids"] == ids
        best = np.maximum(best, np.array(per["rn"]["profit_minus_c1"], float))
    p = np.array(ws_per["p"], float)
    return {"incumbent_sum": float(p @ inc), "combined_lower": float(p @ best), "bound_sum": float(p @ upper),
            "scenarios_improved_by_policy_recourse": int((best > inc + 1e-6).sum()),
            "upper_below_lower_violations": int((upper < best - 1e-4).sum())}, best


def main(seed, ev_name, ws_name=None):
    folder = "E1_policy_benchmarks/eval/" + ev_name
    summ, per = {}, {}
    for pol in POLICIES:
        f = OPX / folder / pol / "summary.json"
        if f.exists():
            summ[pol], per[pol] = A.load(folder, pol)
    ids = next(iter(per.values()))["ids"]
    meta = X.read_json(OPX / folder / "meta.json")
    rn = {k: A.eval_bounds(v, "rn") for k, v in summ.items()}
    ra = {k: A.eval_bounds(v, "ra") for k, v in summ.items()}
    res = {"seed": seed, "evaluation": ev_name, "scenarios": len(ids),
           "coupling": "identical scenarios for all policies (paired)", "fingerprint": meta.get("fingerprint"),
           "bounds_rn": rn, "bounds_ra": ra, "metrics": {k: v["metrics"]["rn"] for k, v in summ.items()},
           "metrics_ra_choice": {k: v["metrics"]["ra"] for k, v in summ.items()}, "measures": []}
    for pol in summ:
        tr = OPX / ("E1_policy_benchmarks/train/seed%d" % seed) / pol
        if (tr / "certificate.json").exists():
            c = json.loads((tr / "certificate.json").read_text())
            res.setdefault("training_certificates", {})[pol] = {k: c.get(k) for k in ("lb", "ub", "rel_gap", "status")
                                                                 if k in c} or c
        if (tr / "ev_solution.json").exists():
            e = json.loads((tr / "ev_solution.json").read_text())
            res.setdefault("training_certificates", {})[pol] = {k: e.get(k) for k in ("status", "objective",
                                                                                     "bound", "gap")}
    den_rn = rn["TS-RN"][0] if "TS-RN" in rn else None
    den_ra = ra["TS-CVaR"][0] if "TS-CVaR" in ra else None
    M = res["measures"]
    if "EV" in summ and den_rn:
        M.append(measure("VSS", per["TS-RN"], per["EV"], rn["TS-RN"], rn["EV"], "rn", 0.0, den_rn, "LB of Z_TS-RN"))
        M.append(measure("VSS (risk-adjusted, TS-CVaR vs EV)", per["TS-CVaR"], per["EV"], ra["TS-CVaR"], ra["EV"],
                         "ra", 22.0, den_ra, "LB of Z_TS-CVaR (risk-adjusted)"))
    if "BO" in summ and den_rn:
        M.append(measure("VOP", per["TS-RN"], per["BO"], rn["TS-RN"], rn["BO"], "rn", 0.0, den_rn, "LB of Z_TS-RN"))
        M.append(measure("VOP (risk-adjusted, TS-CVaR vs BO)", per["TS-CVaR"], per["BO"], ra["TS-CVaR"], ra["BO"],
                         "ra", 22.0, den_ra, "LB of Z_TS-CVaR (risk-adjusted)"))
    if "TS-CVaR" in summ and "TS-RN" in summ:
        M.append(measure("TS-CVaR - TS-RN (risk-neutral criterion)", per["TS-CVaR"], per["TS-RN"], rn["TS-CVaR"],
                         rn["TS-RN"], "rn", 0.0, den_rn, "LB of Z_TS-RN"))
        M.append(measure("TS-CVaR - TS-RN (risk-adjusted criterion)", per["TS-CVaR"], per["TS-RN"], ra["TS-CVaR"],
                         ra["TS-RN"], "ra", 22.0, den_ra, "LB of Z_TS-CVaR (risk-adjusted)"))
    if ws_name:
        wf = "E1_policy_benchmarks/eval/" + ws_name
        ws_s, ws_p = A.load(wf, "WS")
        assert ws_p["ids"] == ids, "WS evaluation not on the same scenarios"
        wv, _ = ws_values(ws_p, per, ids)
        res["WS"] = wv
        bws = (wv["combined_lower"], wv["bound_sum"])
        m = measure("EVPI", None, None, bws, rn["TS-RN"], "rn", 0.0, den_rn, "LB of Z_TS-RN")
        m["note"] = ("WS interval uses [combined lower value, bound sum]; the WS incumbent sum (%.1f) is a feasible "
                     "value, not an upper bound" % wv["incumbent_sum"])
        M.append(m)
    tag = "seed%d_%s" % (seed, ev_name)
    X.write_json(OPX / "E1_policy_benchmarks" / ("analysis_%s.json" % tag), res)
    (OPX / "tables").mkdir(exist_ok=True)
    (OPX / "tables" / ("E1_%s.md" % tag)).write_text(markdown(res), encoding="utf-8")
    print(markdown(res))


def fmt(v, d=1):
    if v is None:
        return "N/A"
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(fmt(x, d) for x in v) + "]"
    if abs(v) < 1 and v != 0:
        return "%.4f" % v
    return "{:,.{d}f}".format(v, d=d)


def markdown(r):
    pols = [p for p in POLICIES if p in r["metrics"]]
    L = ["# E1 policy benchmarks: seed %d, %s (%d scenarios, %s)" % (r["seed"], r["evaluation"], r["scenarios"],
                                                                     r["coupling"]), ""]
    L.append("| quantity | " + " | ".join(pols) + " |")
    L.append("|---|" + "---|" * len(pols))
    L.append("| RN value [LB, UB] | " + " | ".join(fmt(r["bounds_rn"][p]) for p in pols) + " |")
    L.append("| RA value (0.9, 22, (2,1)) [LB, UB] | " + " | ".join(fmt(r["bounds_ra"][p]) for p in pols) + " |")
    for label, key in ROWS:
        if key is None:
            L.append("| *%s* |" % label + " |" * len(pols))
        else:
            L.append("| %s | " % label + " | ".join(fmt(r["metrics"][p].get(key), 2) for p in pols) + " |")
    L += ["", "Metrics are those of the best risk-neutral recourse found per scenario (LB choice).", "",
          "## Value measures (paired, identical scenarios)", "",
          "| measure | criterion | LB-based point | optimization interval | % of denominator | denominator "
          "| paired bootstrap of LB choices | gap-widened interval (heuristic) | sign |",
          "|---|---|---|---|---|---|---|---|---|"]
    for m in r["measures"]:
        L.append("| %s | %s | %s | %s | %s %s | %s (%s) | %s | %s | %s |" % (
            m["measure"], m["criterion"], fmt(m["point_lb_based"]), fmt(m["opt_interval"]), "%.2f" % m["pct_point"],
            "[%.2f, %.2f]" % tuple(m["pct_interval"]), fmt(m["denominator"]), m["denominator_label"], fmt(m.get("boot_ci")),
            fmt(m.get("combined")), m.get("robust_sign", "A>B" if m["opt_interval"][0] > 0 else
                                          ("A<B" if m["opt_interval"][1] < 0 else "undetermined"))))
    if "WS" in r:
        w = r["WS"]
        L += ["", "WS: incumbent sum %s (feasible value, not a bound); combined lower value %s (%d scenarios "
                  "improved by policy recourse); bound sum (valid upper bound) %s." % (
                      fmt(w["incumbent_sum"]), fmt(w["combined_lower"]), w["scenarios_improved_by_policy_recourse"],
                      fmt(w["bound_sum"]))]
    L += ["", "The gap-widened interval is the paired bootstrap interval widened by the residual optimization gaps; "
              "it is a heuristic, not a rigorous 95% interval."]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main(int(sys.argv[1]), sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
