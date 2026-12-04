"""
Stage B: parallel scaling of the scenario-level work.

For a fixed first-stage policy (the certified policy of a completed A2 run),
the recourse problem of every scenario is solved with W persistent worker
processes (1 HiGHS thread each), for W in --workers-list.  The workload is
identical across W (same models, same limits, deterministic HiGHS), so
speedup = T(1)/T(W) and efficiency = speedup/W measure the parallel layer.

Also recorded: pool start-up (model construction inside the workers), the
sum of per-solve seconds (serial work), and the cost of rebuilding a model
per solve versus keeping it alive (build seconds x number of solves).

    python stageB_parallel.py --run A2/S50 --workers-list 1 2 4 8 16
"""

import argparse
import contextlib
import io
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "results_Yu" / "computational_improvements"))


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--run", required=True)
    p.add_argument("--workers-list", type=int, nargs="+", default=[1, 2, 4, 8, 16])
    p.add_argument("--scenarios", type=int, default=None, help="default: the run's scenario count")
    p.add_argument("--t-rec", type=float, default=60.0)
    p.add_argument("--gap-rec", type=float, default=0.002)
    p.add_argument("--out", default="stageB")
    args = p.parse_args(argv)

    import ci_lib as L
    from scenario_decomposition import ScenarioPool
    from consensus_algorithm import evaluate_policy

    result = json.loads((HERE / args.run / "result.json").read_text())
    policy = result["best_policy"]
    seed = int(result["instance"]["seed"])
    n = args.scenarios or int(result["instance"]["scenarios"])
    with contextlib.redirect_stdout(io.StringIO()):
        inst = L.build_instance(seed=seed, raw_count=n, retained=n, no_reduction=True)
    mi = inst["model_input"]
    ids = list(mi["scenarios"])
    probs = {s: float(mi["scenarios"][s]["probability"]) for s in ids}
    alpha = float(mi["parameters"]["cvar"]["alpha"])
    theta = float(mi["parameters"]["cvar"]["weight"])

    out_dir = HERE / args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for w in sorted(args.workers_list):
        t0 = time.perf_counter()
        pool = ScenarioPool(mi, ids, w)
        startup = time.perf_counter() - t0
        try:
            t1 = time.perf_counter()
            lb, parts, rec = evaluate_policy(pool, ids, probs, policy, alpha, theta, args.t_rec, args.gap_rec)
            wall = time.perf_counter() - t1
        finally:
            memory = pool.close()
        solve_sum = sum(rec[s]["seconds"] for s in ids)
        build_sum = sum(pool.build_seconds.values())
        row = {"scenarios": n, "workers": w, "threads_per_worker": 1, "startup_seconds": startup,
               "build_seconds_sum": build_sum, "recourse_wall_seconds": wall,
               "recourse_solve_seconds_sum": solve_sum,
               "max_solve_seconds": max(rec[s]["seconds"] for s in ids),
               "time_limited_solves": sum(1 for s in ids if rec[s].get("status") != "Optimal"),
               "lb": lb,
               "peak_private_mb_total": sum(m.get("peak_private_mb", 0.0) for m in memory),
               "peak_private_mb_max_worker": max((m.get("peak_private_mb", 0.0) for m in memory), default=None)}
        rows.append(row)
        print(json.dumps(row), flush=True)
        (out_dir / ("S%d_scaling.json" % n)).write_text(json.dumps(rows, indent=1))  # save after each W

    base = next((r for r in rows if r["workers"] == 1), rows[0])
    for r in rows:
        r["speedup"] = base["recourse_wall_seconds"] * base["workers"] / r["recourse_wall_seconds"]
        r["efficiency"] = r["speedup"] / r["workers"]
        r["load_balance_bound"] = r["recourse_solve_seconds_sum"] / (r["workers"] * r["max_solve_seconds"])
    (out_dir / ("S%d_scaling.json" % n)).write_text(json.dumps(rows, indent=1))
    import csv
    with open(out_dir / ("S%d_scaling.csv" % n), "w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(rows[-1].keys()))
        wr.writeheader()
        wr.writerows(rows)


if __name__ == "__main__":
    main()
