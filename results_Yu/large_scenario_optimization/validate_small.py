"""
Stage H (small instances): check LB <= Z* <= UB for algorithm A2.

For every case the extensive-form MILP of a small pilot-preset instance is
solved to proven optimality (Z*).  A2 is then run on the same instance and its
feasible objective (LB), independent-scenario bound (UB_WS) and CVaR-dual
bound (UB_LAG) are compared with Z*.  Additional checks:

* the union of the one-scenario models' rows equals the extensive form's rows;
* the LP supergradient property  V(x + d) <= V(x) + g.d  on random integer moves;
* the assembled A2 solution is feasible in the ORIGINAL extensive form and its
  objective there equals the reported LB.

    python validate_small.py            (writes validation/small_cases.csv/json)
"""

import contextlib
import csv
import io
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "results_Yu" / "computational_improvements"))

import ci_lib as L  # noqa: E402
from consensus_algorithm import run_a2  # noqa: E402
from scenario_decomposition import ScenarioModel  # noqa: E402

OUT = HERE / "validation"

# (case, seed, raw, retained, no_reduction, overrides)
CASES = [
    ("C01_base_3unequal", 11, 8, 3, False, {}),
    ("C02_5unequal", 12, 12, 5, False, {}),
    ("C03_6equal_unreduced", 13, 6, 6, True, {}),
    ("C04_scarce_chargers", 14, 10, 4, False, {"charging_facilities": 2}),
    ("C05_scarce_fleet", 15, 10, 4, False, {"max_initial_fleet": 2}),
    ("C06_high_demand", 16, 10, 4, False, {"total_passengers": 160}),
    ("C07_risk_neutral", 17, 10, 4, False, {"cvar": {"weight": 0.0}}),
    ("C08_alpha080_w50", 18, 10, 4, False, {"cvar": {"alpha": 0.80, "weight": 50.0}}),
    ("C09_alpha095_w100", 19, 10, 5, False, {"cvar": {"alpha": 0.95, "weight": 100.0}}),
    ("C10_booking60", 21, 10, 4, False, {"booking_share": 0.6, "total_passengers": 140}),
    ("C11_scarce_all", 22, 8, 4, False, {"max_initial_fleet": 2, "charging_facilities": 2,
                                          "max_departures": 2}),
    ("C12_8equal_unreduced", 23, 8, 8, True, {"total_passengers": 150}),
]


def quiet(function, *args, **kwargs):
    with contextlib.redirect_stdout(io.StringIO()):
        return function(*args, **kwargs)


def supergradient_check(model_input, policy, var, rng, trials=6):
    """V(x+d) <= V(x) + g.d for the LP value of scenario 0's fixed-policy recourse."""
    sid = next(iter(model_input["scenarios"]))
    m = quiet(ScenarioModel, model_input, sid)
    base = m.solve("lp_duals", policy=policy, zeta=var, time_limit=60)
    g = np.array(base["supergradient"])
    worst = -np.inf
    n_names = [i for i, nm in enumerate(m.first_stage) if nm.startswith("PlannedDepartures")]
    done = 0
    for _ in range(40):
        j = int(rng.choice(n_names))
        d = int(rng.choice([-1, 1]))
        moved = dict(policy)
        name = m.first_stage[j]
        if moved[name] + d < 0:
            continue
        moved[name] = moved[name] + d
        r = m.solve("lp_duals", policy=moved, zeta=var, time_limit=60)
        if r["status"] != "Optimal":
            continue  # move made the LP infeasible (V = -inf, inequality holds)
        worst = max(worst, r["objective"] - (base["objective"] + g[j] * d))
        done += 1
        if done >= trials:
            break
    return {"trials": done, "max_violation": float(worst) if done else None}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(0)
    rows, details = [], {}
    only = set(sys.argv[1:])
    for case, seed, raw, k, no_red, overrides in CASES:
        if only and case not in only:
            continue
        inst = quiet(L.build_instance, seed=seed, raw_count=raw, retained=k, no_reduction=no_red,
                     preset="pilot", overrides=overrides)
        mi = inst["model_input"]
        probs = [float(s["probability"]) for s in mi["scenarios"].values()]

        data, model, _ = L.build_model(mi)
        t0 = time.perf_counter()
        res = quiet(L.solve, model, 1800, 0.0, 2)
        ef_seconds = time.perf_counter() - t0
        zstar, zbound = res["objective"], res["bound"]
        optimal = res.get("proven_optimal")
        ef_rows = set(model.constraints.keys())

        # row-set identity: union of one-scenario models == extensive form
        union = set()
        for sid in mi["scenarios"]:
            sm = quiet(ScenarioModel, mi, sid)
            union.update(sm.row_names)
        rows_equal = union == ef_rows

        cfg = dict(workers=2, policy_scenarios=None, t_ws=120, gap_ws=1e-6, t_rec=120, gap_rec=1e-6,
                   t_refine=120, refine_steps=3, t_bound=120, gap_bound=1e-6, tail_mass=0.5,
                   budget=3600, target_gap=0.0, reserve=0, full_audit=True)
        t0 = time.perf_counter()
        rec = quiet(run_a2, mi, cfg)
        a2_seconds = time.perf_counter() - t0
        cert = rec["certificate"]
        lb, ub = cert["lb"], cert["ub"]
        ub_ws = rec.get("ub_independent")
        ub_lag = rec.get("ub_cvar_dual")

        verify = quiet(L.verify_against_original, mi, rec["named_solution"])
        sg = supergradient_check(mi, rec["best_policy"], rec["best_solution"]["var"], rng)

        tol = 1e-6 * max(1.0, abs(zstar))
        row = {
            "case": case, "scenarios": len(probs), "min_prob": min(probs), "max_prob": max(probs),
            "ef_status": res["status"], "ef_proven_optimal": optimal, "ef_seconds": round(ef_seconds, 1),
            "z_star": zstar, "ef_bound": zbound,
            "lb_a2": lb, "ub_independent": ub_ws, "ub_cvar_dual": ub_lag, "ub_best": ub,
            "lb_le_zstar": lb <= zstar + tol,
            "zstar_le_ub_independent": ub_ws is None or zstar <= ub_ws + tol,
            "zstar_le_ub_cvar_dual": ub_lag is None or zstar <= ub_lag + tol,
            "zstar_le_ub_best": zstar <= ub + tol,
            "a2_rel_gap": cert["rel_gap"], "true_gap_lb": (zstar - lb) / abs(zstar) if zstar else None,
            "ub_ws_excess": (ub_ws - zstar) / abs(zstar) if ub_ws is not None and zstar else None,
            "ub_cvar_dual_excess": (ub_lag - zstar) / abs(zstar) if ub_lag is not None and zstar else None,
            "a2_seconds": round(a2_seconds, 1),
            # zeta/rho are re-set to the empirical VaR/excess, exactly as A2 assembles them
            "feasible_in_original": verify["reconciled_feasible"],
            "objective_in_original": verify["objective_cvar_reconciled"],
            "objective_matches_lb": abs(verify["objective_cvar_reconciled"] - lb) <= tol,
            "audit_scenario_models_feasible": rec["audit"]["feasible"],
            "rows_union_equals_extensive_form": rows_equal,
            "supergradient_trials": sg["trials"], "supergradient_max_violation": sg["max_violation"],
        }
        rows.append(row)
        details[case] = {"row": row, "certificate": cert, "zeta_refinement": rec["zeta_refinement"], "initial_consensus": rec["initial_consensus"],
                         "upper_by_lambda": rec["upper_by_lambda"],
                         "repair": rec["repair"], "overrides": overrides, "seed": seed}
        print(json.dumps({k: row[k] for k in ("case", "z_star", "lb_a2", "ub_independent", "ub_cvar_dual",
                                               "lb_le_zstar", "zstar_le_ub_best", "feasible_in_original",
                                               "objective_matches_lb", "rows_union_equals_extensive_form",
                                               "supergradient_max_violation")}, default=str), flush=True)

    with open(OUT / "small_cases.csv", "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    L.write_json(OUT / "small_cases.json", details)
    checks = ["lb_le_zstar", "zstar_le_ub_independent", "zstar_le_ub_cvar_dual", "zstar_le_ub_best",
              "feasible_in_original", "objective_matches_lb", "audit_scenario_models_feasible",
              "rows_union_equals_extensive_form"]
    failures = [(r["case"], c) for r in rows for c in checks if not r[c]]
    print("cases", len(rows), "failures", failures)


if __name__ == "__main__":
    main()



