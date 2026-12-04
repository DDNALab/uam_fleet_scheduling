"""
Out-of-sample evaluation of a fixed first-stage policy.

The policy (x0, n, b, booking protection) of a completed run is evaluated on
500 scenarios drawn independently of the optimization scenarios: same baseline
demand and bookings (seed of the instance), but a separate random stream
(``--oos-seed``).  With the first stage fixed, every scenario's recourse is
solved on its own (parallel) and the objective uses the empirical CVaR of the
500 losses with equal probabilities.  No 500-scenario MILP is built.

The reported value is a feasible (lower-bound) estimate of the policy's
out-of-sample objective: recourse problems stop at their time/gap limits.

    python evaluate_oos.py --run A2/S200 [--scenarios 500 --oos-seed 1000060]
"""

import argparse
import contextlib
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


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--run", required=True, help="run folder with result.json (best_policy)")
    p.add_argument("--scenarios", type=int, default=500)
    p.add_argument("--oos-seed", type=int, default=None)
    p.add_argument("--workers", type=int, default=16)
    p.add_argument("--t-rec", type=float, default=60.0)
    p.add_argument("--gap-rec", type=float, default=0.002)
    p.add_argument("--policy-file", default=None,
                   help="plan JSON inside --run instead of result.json's best_policy (needs --seed)")
    p.add_argument("--seed", type=int, default=60)
    p.add_argument("--in-sample", type=float, default=None, help="in-sample objective to report with --policy-file")
    args = p.parse_args(argv)

    import ci_lib as L
    from scenario_generator import generate_scenarios
    from consensus_algorithm import evaluate_policy

    run = HERE / args.run
    if args.policy_file:
        # e.g. an A1 run, which stores its plan as warm_start_policy.json
        policy = json.loads((run / args.policy_file).read_text())
        seed = args.seed
        in_sample = args.in_sample
    else:
        result = json.loads((run / "result.json").read_text())
        policy = result["best_policy"]
        seed = int(result["instance"]["seed"])
        in_sample = result["certificate"]["lb"]
    oos_seed = args.oos_seed if args.oos_seed is not None else 1_000_000 + seed

    t0 = time.perf_counter()
    with contextlib.redirect_stdout(io.StringIO()):
        base = L.build_instance(seed=seed, raw_count=1, retained=1, no_reduction=True)
        oos = generate_scenarios(base["baseline"], n_scenarios=args.scenarios, seed=oos_seed,
                                 parameters=base["parameters"])
        inst = L.build_instance(seed=seed, raw_count=args.scenarios, retained=args.scenarios,
                                no_reduction=True, raw_set=oos)
    mi = inst["model_input"]
    ids = list(mi["scenarios"])
    probs = {s: float(mi["scenarios"][s]["probability"]) for s in ids}
    params = mi["parameters"]
    alpha, theta = float(params["cvar"]["alpha"]), float(params["cvar"]["weight"])

    from scenario_decomposition import ScenarioPool
    pool = ScenarioPool(mi, ids, args.workers)
    try:
        lb, parts, rec = evaluate_policy(pool, ids, probs, policy, alpha, theta, args.t_rec, args.gap_rec)
    finally:
        memory = pool.close()
    losses = np.array([rec[s]["loss"] for s in ids])
    profits = np.array([rec[s]["profit_minus_c1"] for s in ids])
    out = {
        "run": args.run, "seed": seed, "oos_seed": oos_seed, "scenarios": len(ids),
        "policy_file": args.policy_file,
        "in_sample_objective": in_sample,
        "out_of_sample_objective": lb, **parts,
        "profit_mean": float(profits.mean()), "profit_std": float(profits.std(ddof=1)),
        "objective_standard_error_of_mean_profit": float(profits.std(ddof=1) / np.sqrt(len(ids))),
        "loss_mean": float(losses.mean()), "loss_p90": float(np.quantile(losses, 0.9)),
        "recourse_max_gap": float(max(rec[s]["gap"] for s in ids)),
        "recourse_per_scenario": {str(s): {k: rec[s].get(k) for k in
                                           ("status", "gap", "objective", "bound", "seconds", "loss",
                                            "profit_minus_c1")} for s in ids},
        "fingerprint": L.scenario_fingerprint(oos), "seconds": time.perf_counter() - t0,
        "worker_memory": memory,
    }
    (run / "out_of_sample.json").write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps({k: out[k] for k in ("in_sample_objective", "out_of_sample_objective", "var", "cvar",
                                          "profit_mean", "objective_standard_error_of_mean_profit",
                                          "seconds")}, indent=1))


if __name__ == "__main__":
    main()
