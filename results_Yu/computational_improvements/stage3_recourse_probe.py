"""
Stage 3 probe 2: quality of the assembled start when the fixed-policy
recourse problems are solved in parallel processes with more time each.

Uses the first-stage policy E3 produced (most probable scenario, 300 s).

    python stage3_recourse_probe.py <time_limit> <threads_per_solve> [tag]
"""

import sys
import time

import ci_lib as L
import warm_start as W

OPTIONS = {"relax_implied_integers": True, "passenger_flow": True}


def main():
    limit = float(sys.argv[1])
    threads = int(sys.argv[2])
    tag = sys.argv[3] if len(sys.argv) > 3 else "t%d_th%d" % (limit, threads)
    out = L.HERE / "stage3_probe"
    out.mkdir(exist_ok=True)

    import contextlib, io
    with contextlib.redirect_stdout(io.StringIO()):
        inst = L.build_instance(seed=60, raw_count=50, retained=10)
    mi = inst["model_input"]
    target_data, target_model, _ = L.build_model(mi, OPTIONS)
    policy = L.read_json(L.HERE / "E3" / "warm_start_policy.json")

    t0 = time.perf_counter()
    values, infos = W.solve_recourse_parallel(mi, list(mi["scenarios"]), policy, OPTIONS,
                                              limit, 0.002, threads_per_solve=threads)
    wall = time.perf_counter() - t0
    start, cvar = W.assemble_start(target_data, policy, values)
    audit = W.audit_start(target_model, start)
    report = {
        "time_limit": limit, "threads_per_solve": threads, "gap": 0.002, "wall_seconds": wall,
        "start_objective": audit["objective"], "feasible": audit["feasible"],
        "cvar": cvar,
        "recourse": {str(s): {k: i[k] for k in ("status", "objective", "bound", "gap", "seconds", "loss")}
                     for s, i in infos.items()},
    }
    L.write_json(out / ("recourse_%s.json" % tag), report)
    for s, i in report["recourse"].items():
        print(s, i)
    print(tag, "wall", round(wall, 1), "start objective", audit["objective"], "feasible", audit["feasible"])


if __name__ == "__main__":
    main()
