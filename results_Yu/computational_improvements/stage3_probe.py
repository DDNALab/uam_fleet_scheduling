"""
Stage 3 probe: how quickly can a usable first-stage policy be produced for
the T3 instance (seed 60, 50 raw -> 10), and how good is the resulting
complete start for the 10-scenario target model?

Policy sources compared (all F2 = relaxed implied integers + passenger flow):
  P1  most probable target scenario alone (probability 1)
  P4  run_full.choose_subset(…, 4) with renormalized probabilities, cold
For each policy, every target scenario's recourse is solved with the
policy fixed, the start is assembled with the empirical VaR/CVaR under the
target probabilities, and audited against the target model.

    python stage3_probe.py
"""

import contextlib
import io
import sys
import time

import ci_lib as L
import warm_start as W
import run_full as R

OUT = L.HERE / "stage3_probe"
OPTIONS = {"relax_implied_integers": True, "passenger_flow": True}
THREADS = 16
RECOURSE_TIME = 30
RECOURSE_GAP = 0.01


def quiet(function, *args, **kwargs):
    with contextlib.redirect_stdout(io.StringIO()):
        return function(*args, **kwargs)


def policy_run(tag, model_input, sub_ids, limit, gap, target_data, target_model, report):
    t0 = time.perf_counter()
    sub = W.subset_input(model_input, sub_ids, renormalize=True)
    data, model, timing = L.build_model(sub, OPTIONS)
    result = quiet(L.solve, model, limit, gap, THREADS, log_path=OUT / ("%s.log" % tag))
    entry = {
        "scenarios": [str(s) for s in sub_ids],
        "construction_seconds": timing["construction_seconds"],
        "solve": {k: result.get(k) for k in ("status", "objective", "bound", "gap", "wall_seconds")},
        "milestones": __import__("stage0_diagnose").log_milestones(OUT / ("%s.log" % tag)),
    }
    print(tag, entry["solve"], flush=True)
    if not result.get("has_solution"):
        report[tag] = entry
        return
    policy = W.first_stage_policy(data)
    variables = target_data["variables"]
    entry["policy"] = {
        "x0": policy[variables["x0"].name],
        "planned_departures": sum(policy[v.name] for v in variables["n"].values()),
        "reserved_charger_periods": sum(policy[v.name] for v in variables["b"].values()),
    }
    entry["first_stage_seconds"] = time.perf_counter() - t0

    t1 = time.perf_counter()
    values, recourse = {}, {}
    for sid in model_input["scenarios"]:
        v, info = quiet(W.solve_recourse, model_input, sid, policy, OPTIONS,
                        RECOURSE_TIME, RECOURSE_GAP, THREADS)
        values[sid] = v
        recourse[str(sid)] = {k: info[k] for k in ("status", "objective", "bound", "gap", "seconds", "loss")}
        print("  recourse", sid, recourse[str(sid)], flush=True)
    entry["recourse"] = recourse
    entry["recourse_seconds"] = time.perf_counter() - t1
    start, cvar = W.assemble_start(target_data, policy, values)
    audit = W.audit_start(target_model, start)
    entry["assembled_cvar"] = cvar
    entry["audit"] = {k: audit[k] for k in audit if not k.endswith("examples")}
    entry["start_objective"] = audit["objective"]
    entry["total_seconds"] = time.perf_counter() - t0
    print(tag, "start objective", audit["objective"], "feasible", audit["feasible"],
          "total s", round(entry["total_seconds"], 1), flush=True)
    report[tag] = entry
    L.write_json(OUT / "probe_report.json", report)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    inst = quiet(L.build_instance, seed=60, raw_count=50, retained=10)
    mi = inst["model_input"]
    target_data, target_model, _ = L.build_model(mi, OPTIONS)
    report = {"options": OPTIONS, "recourse_time": RECOURSE_TIME, "recourse_gap": RECOURSE_GAP,
              "target_ids": [str(s) for s in mi["scenarios"]]}

    by_prob = sorted(mi["scenarios"], key=lambda s: (-float(mi["scenarios"][s]["probability"]), s))
    which = sys.argv[1:] or ["P1", "P4"]
    if "P1" in which:
        policy_run("P1", mi, by_prob[:1], 300, 0.01, target_data, target_model, report)
    if "P4" in which:
        policy_run("P4", mi, R.choose_subset(mi, 4), 600, 0.02, target_data, target_model, report)
    L.write_json(OUT / "probe_report.json", report)


if __name__ == "__main__":
    main()
