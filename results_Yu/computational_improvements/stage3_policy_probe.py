"""
Stage 3 probe 3: consensus first-stage policies from the wait-and-see
solutions of all target scenarios.

1. every target scenario's wait-and-see problem (first stage free,
   probability 1) is solved in its own process (1 thread);
2. candidate policies: probability-weighted median and mean of the scenario
   policies, plus each scenario's own policy for the most probable scenario;
3. each candidate is evaluated with parallel fixed-policy recourse on all
   target scenarios, assembled and audited against the target model.

    python stage3_policy_probe.py [wait_and_see_seconds] [recourse_seconds]
"""

import contextlib
import io
import sys
import time

import ci_lib as L
import warm_start as W

OPTIONS = {"relax_implied_integers": True, "passenger_flow": True}


def evaluate(tag, policy, mi, target_data, target_model, recourse_time, out, report):
    t0 = time.perf_counter()
    values, infos = W.solve_recourse_parallel(mi, list(mi["scenarios"]), policy, OPTIONS,
                                              recourse_time, 0.002, threads_per_solve=1)
    start, cvar = W.assemble_start(target_data, policy, values)
    audit = W.audit_start(target_model, start)
    v = target_data["variables"]
    entry = {
        "policy": {"x0": policy[v["x0"].name],
                   "planned_departures": sum(policy[x.name] for x in v["n"].values()),
                   "reserved_charger_periods": sum(policy[x.name] for x in v["b"].values())},
        "start_objective": audit["objective"], "feasible": audit["feasible"],
        "recourse_bound_expectation": sum(float(mi["scenarios"][s]["probability"]) * infos[s]["bound"]
                                          for s in infos),
        "cvar": cvar, "wall_seconds": time.perf_counter() - t0,
        "recourse": {str(s): {k: i[k] for k in ("status", "objective", "bound", "gap", "loss")}
                     for s, i in infos.items()},
    }
    report["candidates"][tag] = entry
    L.write_json(out / "policy_probe.json", report)
    print(tag, entry["policy"], "start", round(audit["objective"], 1), "feasible", audit["feasible"],
          "E[recourse bound]", round(entry["recourse_bound_expectation"], 1), flush=True)
    return start


def main():
    ws_time = float(sys.argv[1]) if len(sys.argv) > 1 else 300
    recourse_time = float(sys.argv[2]) if len(sys.argv) > 2 else 120
    out = L.HERE / "stage3_probe"
    out.mkdir(exist_ok=True)
    with contextlib.redirect_stdout(io.StringIO()):
        inst = L.build_instance(seed=60, raw_count=50, retained=10)
    mi = inst["model_input"]
    target_data, target_model, _ = L.build_model(mi, OPTIONS)
    probabilities = {s: float(mi["scenarios"][s]["probability"]) for s in mi["scenarios"]}

    t0 = time.perf_counter()
    if len(sys.argv) > 3 and sys.argv[3] == "reuse":
        # Re-use the wait-and-see policies saved by an earlier probe run.
        saved = L.read_json(out / "wait_and_see_policies.json")
        policies = {s: saved[str(s)] for s in mi["scenarios"]}
        infos = {s: {"reused": True} for s in mi["scenarios"]}
    else:
        policies, infos = W.scenario_policies_parallel(mi, list(mi["scenarios"]), OPTIONS, ws_time, 0.01)
    report = {"wait_and_see_seconds": time.perf_counter() - t0, "wait_and_see_limit": ws_time,
              "recourse_limit": recourse_time,
              "wait_and_see": {str(s): i for s, i in infos.items()}, "candidates": {}}
    v = target_data["variables"]
    for s in policies:
        p = policies[s]
        print("WS", s, round(probabilities[s], 3), infos[s], "x0", p[v["x0"].name],
              "n", sum(p[x.name] for x in v["n"].values()), "b", sum(p[x.name] for x in v["b"].values()),
              flush=True)
    L.write_json(out / "wait_and_see_policies.json", {str(s): p for s, p in policies.items()})

    for rule in ("median", "mean"):
        candidate, repair = W.repair_first_stage(mi, W.consensus_policy(policies, probabilities, rule))
        report.setdefault("repair", {})[rule] = repair
        print(rule, "repair", repair, flush=True)
        evaluate(rule, candidate, mi, target_data, target_model, recourse_time, out, report)


if __name__ == "__main__":
    main()
