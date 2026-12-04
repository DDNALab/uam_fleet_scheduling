"""
Probe: do longer start-free recourse solves close the out-of-sample gaps?
Solves selected out-of-sample scenarios (seed 60, oos seed 1000060) of the
LD/S200 plan with lambda = theta (the evaluate_oos.py objective) for a fixed
time with a full HiGHS log.

    python oos_diag/probe_oos_scenarios.py 600 249 36 156 427 ...
"""

import contextlib
import io
import json
import sys
from multiprocessing import get_context
from pathlib import Path

HERE = Path(__file__).resolve().parent
LSO = HERE.parent
ROOT = LSO.parent.parent


def job(args):
    idx, seconds = args
    sys.path.insert(0, str(ROOT / "src"))
    sys.path.insert(0, str(ROOT / "results_Yu" / "computational_improvements"))
    import ci_lib as L
    from scenario_generator import generate_scenarios
    from scenario_decomposition import ScenarioModel
    with contextlib.redirect_stdout(io.StringIO()):
        base = L.build_instance(seed=60, raw_count=1, retained=1, no_reduction=True)
        oos = generate_scenarios(base["baseline"], n_scenarios=500, seed=1_000_060, parameters=base["parameters"])
        inst = L.build_instance(seed=60, raw_count=1, retained=1, no_reduction=True, raw_set=[oos[idx]])
        mi = inst["model_input"]
        sid = list(mi["scenarios"])[0]
        m = ScenarioModel(mi, sid)
    policy = json.loads((LSO / "LD" / "S200" / "result.json").read_text())["best_policy"]
    import os
    effort = os.environ.get("PROBE_HEURISTIC_EFFORT")
    tag = ""
    if effort:
        m.h.setOptionValue("mip_heuristic_effort", float(effort))
        tag = "_heur%s" % effort
    r = m.solve("recourse", policy=policy, time_limit=seconds, gap=1e-4,
                log_path=HERE / ("probe_s%d%s.log" % (idx, tag)))
    return idx, {k: r.get(k) for k in ("status", "objective", "bound", "gap", "loss", "nodes", "seconds")}


if __name__ == "__main__":
    seconds = float(sys.argv[1])
    idxs = [int(a) for a in sys.argv[2:]]
    with get_context("spawn").Pool(len(idxs)) as pool:
        res = dict(pool.map(job, [(i, seconds) for i in idxs]))
    (HERE / "probe_summary.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))
