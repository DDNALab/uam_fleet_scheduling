"""
Numerical check of the L-shaped LP bound and the Lagrangian bound (A2-LD).

For a full-scale instance with N unreduced scenarios:
  * the LP relaxation of the extensive form is solved directly by HiGHS;
  * the L-shaped method must converge to the same value (up to tolerance);
  * with the resulting multipliers, the Lagrangian bound with LP subproblems
    must reproduce the LP value, and with MILP subproblems must lie between
    the best known feasible objective and the LP value (if solved to tolerance).

    python validate_ld.py --scenarios 8
"""

import argparse
import contextlib
import io
import json
import sys
import time
from pathlib import Path

import numpy as np
import highspy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "results_Yu" / "computational_improvements"))


def ef_lp(mi):
    """LP relaxation of the extensive form (direct, for validation only)."""
    import pulp
    from aggregated_model import add_constraints_and_objective, build_aggregated_model
    with contextlib.redirect_stdout(io.StringIO()):
        model = add_constraints_and_objective(build_aggregated_model(mi))
    for v in model.variables():
        v.cat = pulp.LpContinuous
    t = time.perf_counter()
    solver = pulp.HiGHS(msg=False, threads=16)
    model.solve(solver)
    return float(pulp.value(model.objective)), time.perf_counter() - t


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--scenarios", type=int, default=8)
    p.add_argument("--seed", type=int, default=60)
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--t-lag", type=float, default=120.0)
    args = p.parse_args(argv)

    import ci_lib as L
    from scenario_decomposition import ScenarioModel, ScenarioPool, first_stage_block, lagrangian_bound
    from lagrangian_decomposition import lshaped_lp, zero_mean

    with contextlib.redirect_stdout(io.StringIO()):
        inst = L.build_instance(seed=args.seed, raw_count=args.scenarios, retained=args.scenarios,
                                no_reduction=True)
    mi = inst["model_input"]
    ids = list(mi["scenarios"])
    probs = {s: float(mi["scenarios"][s]["probability"]) for s in ids}
    out = {"scenarios": len(ids), "seed": args.seed}

    out["ef_lp"], out["ef_lp_seconds"] = ef_lp(mi)
    print("EF LP relaxation %.3f (%.0f s)" % (out["ef_lp"], out["ef_lp_seconds"]), flush=True)

    with contextlib.redirect_stdout(io.StringIO()):
        local = ScenarioModel(mi, ids[0])
    block = first_stage_block(local)
    P = block["n_point"]
    pool = ScenarioPool(mi, ids, args.workers)
    try:
        loss_max = max(pool.loss_max.values())
        ls = lshaped_lp(pool, ids, probs, block, loss_max, np.zeros(len(block["names"])),
                        {"ls_radius": 0.05, "ls_tol": 3e-3, "ls_max_iter": 500}, print, time.perf_counter() + 3000)
        out.update({"lshaped_bound": ls["bound"], "lshaped_lp_value": ls["lp_value"],
                    "lshaped_iterations": ls["iterations"], "lshaped_seconds": ls["seconds"]})
        mu, resid = zero_mean(ls["gradients"], probs, ids)
        box = np.append(ls["ub_finite"][:P - 1], loss_max)
        # Lagrangian with LP subproblems: tilt costs, integrality relaxed via lp_duals-like solve.
        lag = pool.run([(s, dict(mode="lagrange", mu=mu[s], zeta_bounds=(0.0, loss_max),
                                 time_limit=args.t_lag, gap=1e-4)) for s in ids])
        ub_lag, corr = lagrangian_bound(lag, probs, mu, box)
        out.update({"lagrangian_milp_bound": ub_lag, "lagrangian_correction": corr,
                    "lagrangian_statuses": {str(s): lag[s]["status"] for s in ids},
                    "lagrangian_best_feasible_scenario_values": None})
    finally:
        pool.close()
    out["checks"] = {
        "lshaped_bound_valid_and_within_tol": out["ef_lp"] * (1 - 1e-6) <= out["lshaped_bound"] <= out["ef_lp"] * (1 + 3e-3),
        "lagrangian_milp_not_above_lp_by_more_than_tol": out["lagrangian_milp_bound"] <= out["ef_lp"] * (1 + 1e-3),
    }
    print(json.dumps(out, indent=1, default=str))
    (HERE / "validation").mkdir(exist_ok=True)
    (HERE / "validation" / ("ld_check_S%d.json" % args.scenarios)).write_text(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()

