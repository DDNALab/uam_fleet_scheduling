"""
Probe: how hard is one full-scale scenario problem for HiGHS (1 thread)?

Solves scenario problems of the seed-60 ensemble with loss penalty
lambda in {0, theta, theta/(1-alpha)} (and optionally the fixed-policy recourse)
for a fixed time with a full log, so incumbent/bound trajectories can be read.

    python probe_scenario.py <scenario index> <seconds>
"""

import contextlib
import io
import json
import sys
import time
from multiprocessing import get_context
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "results_Yu" / "computational_improvements"))

OUT = HERE / "probes"


def job(args):
    sid_index, lam_name, seconds = args
    sys.path.insert(0, str(ROOT / "src"))
    sys.path.insert(0, str(ROOT / "results_Yu" / "computational_improvements"))
    import ci_lib as L
    from scenario_decomposition import ScenarioModel
    with contextlib.redirect_stdout(io.StringIO()):
        inst = L.build_instance(seed=60, raw_count=50, retained=50, no_reduction=True)
    mi = inst["model_input"]
    sid = list(mi["scenarios"])[sid_index]
    t0 = time.perf_counter()
    with contextlib.redirect_stdout(io.StringIO()):
        m = ScenarioModel(mi, sid)
    build = time.perf_counter() - t0
    theta, alpha = m.theta, m.alpha
    lam = {"lam0": 0.0, "lamtheta": theta, "lamtail": theta / (1 - alpha)}[lam_name]
    log = OUT / ("s%d_%s.log" % (sid_index, lam_name))
    r = m.solve("ws", lam=lam, time_limit=seconds, gap=1e-4, log_path=log)
    r.pop("first_stage", None)
    r.pop("protection", None)
    r.update({"lam": lam, "build_seconds": build, "variables": len(m.names), "rows": len(m.row_names),
              "integers": int(m.integer.sum())})
    return lam_name, r


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    idx = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    seconds = float(sys.argv[2]) if len(sys.argv) > 2 else 600
    jobs = [(idx, name, seconds) for name in ("lam0", "lamtheta", "lamtail")]
    with get_context("spawn").Pool(len(jobs)) as pool:
        results = dict(pool.map(job, jobs))
    (OUT / ("s%d_summary.json" % idx)).write_text(json.dumps(results, indent=2, default=str))
    for k, r in results.items():
        print(k, {x: r.get(x) for x in ("status", "objective", "bound", "gap", "loss", "nodes",
                                         "seconds", "build_seconds", "variables", "integers")})


if __name__ == "__main__":
    main()
