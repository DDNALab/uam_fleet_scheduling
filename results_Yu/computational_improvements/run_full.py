"""
Full-scale computational-improvement experiments (E0-E5, multi-seed, S10-S50).

One experiment per call; every result goes to its own folder and an existing
folder is never overwritten unless --force is given.

    python run_full.py --name E1 --relax-implied-integers
    python run_full.py --name E2 --relax-implied-integers --passenger-flow
    python run_full.py --name E3 --relax-implied-integers --passenger-flow \
        --warm-start subset --ws-subset-size 4
    python run_full.py --name validation/seed61 --seed 61 ...best flags...

The 3,600 s budget is END-TO-END: instance construction, model construction,
warm-start generation, the HiGHS solve and the integral recovery all count.
The solver receives whatever is left after the pre-solve stages minus a
reserve for recovery/verification bookkeeping.

All solves use HiGHS (highspy). The scenario set of seed 60 / 50 raw is
loaded from results_Yu/full_scale_tests/T3 and checked against a fresh
regeneration; other seeds are generated and saved with their fingerprints.
"""

import argparse
import contextlib
import io
import json
import shutil
import sys
import time
import traceback
from pathlib import Path

import ci_lib as L
import warm_start as W
from passenger_recovery import recover_integral_solution

#: Named HiGHS option sets (Stage 5). "default" passes nothing extra.
SOLVER_PROFILES = {
    "default": {},
    "heuristic": {"mip_heuristic_effort": 0.3},
    "heuristic_high": {"mip_heuristic_effort": 0.6},
    "no_restart": {"mip_allow_restart": False},
}


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--name", required=True, help="output folder below computational_improvements")
    p.add_argument("--seed", type=int, default=60)
    p.add_argument("--raw", type=int, default=50)
    p.add_argument("--retained", type=int, default=10)
    p.add_argument("--no-reduction", action="store_true")
    p.add_argument("--relax-implied-integers", action="store_true")
    p.add_argument("--passenger-flow", action="store_true")
    p.add_argument("--tight-bounds", action="store_true")
    p.add_argument("--release-inequalities", action="store_true")
    p.add_argument("--warm-start", default="none",
                   help="none | subset | consensus-mean | consensus-median | policy:<solution_dump dir>. "
                        "consensus-*: wait-and-see policy of every target scenario (parallel, "
                        "--ws-subset-time/--ws-subset-gap), combined element-wise, then repaired "
                        "to satisfy the first-stage rows")
    p.add_argument("--ws-subset-size", type=int, default=4)
    p.add_argument("--ws-subset-time", type=float, default=300.0)
    p.add_argument("--ws-subset-gap", type=float, default=0.02)
    p.add_argument("--ws-recourse-time", type=float, default=30.0)
    p.add_argument("--ws-recourse-gap", type=float, default=0.01)
    p.add_argument("--ws-parallel", action="store_true",
                   help="solve the per-scenario recourse problems in parallel processes (1 thread each)")
    p.add_argument("--ws-workers", type=int, default=12,
                   help="maximum parallel processes for per-scenario warm-start solves")
    p.add_argument("--solver-profile", default="default", choices=sorted(SOLVER_PROFILES))
    p.add_argument("--budget", type=float, default=3600.0, help="end-to-end seconds")
    p.add_argument("--gap", type=float, default=0.05)
    p.add_argument("--threads", type=int, default=16)
    p.add_argument("--reserve", type=float, default=30.0,
                   help="seconds kept back from the solver for recovery and bookkeeping")
    p.add_argument("--min-solve", type=float, default=60.0,
                   help="if the budget is exhausted before the solve, still give HiGHS this many "
                        "seconds (outside the budget; the run is then reported as missing the target)")
    p.add_argument("--force", action="store_true")
    return p.parse_args(argv)


def quiet(function, *args, **kwargs):
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        return function(*args, **kwargs)


def options_from(args):
    return {
        "relax_implied_integers": args.relax_implied_integers,
        "passenger_flow": args.passenger_flow,
        "tight_bounds": args.tight_bounds,
        "release_inequalities": args.release_inequalities,
    }


# ============================================================
# Scenarios
# ============================================================

def instance_for(args, out):
    """Build the instance, reusing saved scenario pickles where they exist."""
    reuse = None
    if args.seed == 60 and args.raw == 50:
        reuse = L.FULL / "T3"
    store = L.HERE / "scenarios" / ("seed%d_raw%d" % (args.seed, args.raw))
    raw_set = None
    provenance = {}

    if reuse is not None:
        raw_set = L.load_pickle(reuse / "raw_scenarios.pkl.gz")
        provenance["raw_source"] = str(reuse / "raw_scenarios.pkl.gz")
    elif (store / "raw_scenarios.pkl.gz").exists():
        raw_set = L.load_pickle(store / "raw_scenarios.pkl.gz")
        provenance["raw_source"] = str(store / "raw_scenarios.pkl.gz")

    inst = quiet(L.build_instance, seed=args.seed, raw_count=args.raw, retained=args.retained,
                 no_reduction=args.no_reduction, raw_set=raw_set)

    # Identity check: a fresh regeneration must give the same raw ensemble.
    fresh = quiet(L.build_instance, seed=args.seed, raw_count=args.raw, retained=args.retained,
                  no_reduction=args.no_reduction)
    provenance["raw_sha256"] = L.fs.scenario_fingerprint(inst["raw"])
    provenance["raw_regenerated_identical"] = (
        L.fs.scenario_fingerprint(fresh["raw"]) == provenance["raw_sha256"])
    provenance["retained_identity_vs_regeneration"] = L.scenario_identity(inst["reduced"], fresh["reduced"])

    if reuse is not None and args.retained == 10 and not args.no_reduction:
        saved = L.load_pickle(reuse / "retained_scenarios.pkl.gz")
        provenance["retained_identity_vs_T3"] = L.scenario_identity(inst["reduced"], saved)

    if raw_set is None:
        store.mkdir(parents=True, exist_ok=True)
        L.save_pickle(store / "raw_scenarios.pkl.gz", inst["raw"])
        L.write_json(store / "raw_fingerprint.json", {"sha256": provenance["raw_sha256"],
                                                      "seed": args.seed, "raw": args.raw})
        provenance["raw_source"] = "generated (saved to %s)" % store

    L.save_pickle(out / "retained_scenarios.pkl.gz", inst["reduced"])
    provenance["retained"] = [
        {"id": int(s.id), "probability": float(s.probability), "stratum": getattr(s, "stratum", None),
         "aircraft": len(s.aircraft), "ondemand": int(sum(s.ondemand_demand.values()))}
        for s in inst["reduced"]
    ]
    probabilities = [float(s.probability) for s in inst["reduced"]]
    provenance["max_probability"] = max(probabilities)
    provenance["n_eff"] = 1.0 / sum(p * p for p in probabilities)
    return inst, provenance


# ============================================================
# Warm start
# ============================================================

def choose_subset(model_input, size):
    """
    Representative subset: the (size-1) most probable scenarios plus the
    most adverse remaining one (largest on-demand demand per incoming
    aircraft). Deterministic and data-only.
    """
    scenarios = model_input["scenarios"]
    by_probability = sorted(scenarios, key=lambda s: (-float(scenarios[s]["probability"]), s))
    chosen = by_probability[: max(size - 1, 1)]

    def pressure(s):
        demand = sum(scenarios[s]["ondemand_demand"].values())
        aircraft = max(len(scenarios[s]["aircraft"]), 1)
        return demand / aircraft

    rest = [s for s in scenarios if s not in chosen]
    if size > 1 and rest:
        chosen.append(max(rest, key=pressure))
    return chosen


def build_warm_start(args, model_input, target_data, target_model, options, deadline, out):
    report = {"method": args.warm_start}
    started = time.perf_counter()

    if args.warm_start.startswith("policy:"):
        source = Path(args.warm_start.split(":", 1)[1])
        if not source.is_absolute():
            source = L.ROOT / source
        policy = W.policy_from_dump(source, target_data)
        report["policy_source"] = str(source)
        report["first_stage_seconds"] = time.perf_counter() - started
    elif args.warm_start in ("consensus-mean", "consensus-median"):
        rule = args.warm_start.split("-", 1)[1]
        ids = list(model_input["scenarios"])
        probabilities = {s: float(model_input["scenarios"][s]["probability"]) for s in ids}
        limit = max(10.0, min(args.ws_subset_time, deadline - time.perf_counter()))
        policies, infos = W.scenario_policies_parallel(model_input, ids, options, limit,
                                                       args.ws_subset_gap, threads_per_solve=1,
                                                       workers=min(args.ws_workers, len(ids)))
        report["wait_and_see"] = {str(s): i for s, i in infos.items()}
        report["wait_and_see_seconds"] = time.perf_counter() - started
        policy, repair = W.repair_first_stage(model_input, W.consensus_policy(policies, probabilities, rule))
        report["consensus_rule"] = rule
        report["repair"] = repair
        report["first_stage_seconds"] = time.perf_counter() - started
    elif args.warm_start == "subset":
        subset = choose_subset(model_input, args.ws_subset_size)
        report["subset"] = [str(s) for s in subset]
        sub_input = W.subset_input(model_input, subset, renormalize=True)
        report["subset_probabilities"] = {str(s): sub_input["scenarios"][s]["probability"] for s in subset}
        data, model, timing = L.build_model(sub_input, options)
        limit = max(10.0, min(args.ws_subset_time, deadline - time.perf_counter()))
        result = quiet(L.solve, model, limit, args.ws_subset_gap, args.threads,
                       log_path=out / "warm_start_subset.log")
        if not result.get("has_solution"):
            raise RuntimeError("subset model found no solution in %.0f s" % limit)
        report["subset_solve"] = {k: result.get(k) for k in ("status", "objective", "bound", "gap", "wall_seconds")}
        report["subset_construction_seconds"] = timing["construction_seconds"]
        policy = W.first_stage_policy(data)
        report["first_stage_seconds"] = time.perf_counter() - started
    else:
        raise ValueError("unknown warm start %r" % args.warm_start)

    variables = target_data["variables"]
    report["policy"] = {
        "x0": policy[variables["x0"].name],
        "planned_departures": sum(policy[v.name] for v in variables["n"].values()),
        "reserved_charger_periods": sum(policy[v.name] for v in variables["b"].values()),
    }
    L.write_json(out / "warm_start_policy.json", policy)

    recourse_started = time.perf_counter()
    scenario_values, recourse = {}, {}
    report["recourse_parallel"] = bool(args.ws_parallel)
    if args.ws_parallel:
        scenario_values, infos = W.solve_recourse_parallel(
            model_input, list(model_input["scenarios"]), policy, options,
            args.ws_recourse_time, args.ws_recourse_gap, threads_per_solve=1,
            workers=min(args.ws_workers, len(model_input["scenarios"])))
        recourse = {str(s): i for s, i in infos.items()}
    else:
        for sid in model_input["scenarios"]:
            values, info = quiet(W.solve_recourse, model_input, sid, policy, options,
                                 args.ws_recourse_time, args.ws_recourse_gap, args.threads)
            scenario_values[sid] = values
            recourse[str(sid)] = info
    report["recourse"] = recourse
    report["recourse_seconds"] = time.perf_counter() - recourse_started

    start, cvar = W.assemble_start(target_data, policy, scenario_values)
    report["assembled_cvar"] = cvar
    audit = W.audit_start(target_model, start)
    report["audit_target_model"] = audit
    report["start_objective"] = audit["objective"]
    report["generation_seconds"] = time.perf_counter() - started
    return start, report


# ============================================================
# Main
# ============================================================

def main(argv=None):
    args = parse_args(argv)
    t_begin = time.perf_counter()
    deadline = t_begin + args.budget
    out = L.HERE / args.name

    if (out / "experiment_result.json").exists() and not args.force:
        print("refusing to overwrite %s (use --force)" % out)
        return 2
    if out.exists() and args.force:
        shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)
    L.write_json(out / "experiment_status.json", {"stage": "started", "argv": sys.argv})

    options = options_from(args)
    record = {
        "name": args.name,
        "argv": sys.argv,
        "options": options,
        "warm_start": args.warm_start,
        "solver_profile": args.solver_profile,
        "highs_options": SOLVER_PROFILES[args.solver_profile],
        "budget_seconds": args.budget,
        "gap_target": args.gap,
        "threads": args.threads,
        "instance": {"seed": args.seed, "raw": args.raw, "retained": args.retained,
                     "no_reduction": args.no_reduction},
        "timings": {},
    }
    timings = record["timings"]

    try:
        t0 = time.perf_counter()
        inst, provenance = instance_for(args, out)
        timings["instance_seconds"] = time.perf_counter() - t0
        record["scenarios"] = provenance
        L.write_json(out / "experiment_status.json", {"stage": "instance built"})

        t0 = time.perf_counter()
        data, model, construction = L.build_model(inst["model_input"], options)
        timings["model_construction_seconds"] = time.perf_counter() - t0
        timings.update({"construction_" + k: v for k, v in construction.items()})
        record["size"] = L.model_size(model)
        record["blocks"] = L.block_counts(model)
        L.write_json(out / "experiment_status.json", {"stage": "model built", "size": record["size"]})

        start = None
        if args.warm_start != "none":
            t0 = time.perf_counter()
            start, ws_report = build_warm_start(args, inst["model_input"], data, model, options,
                                                deadline - args.reserve - 60, out)
            timings["warm_start_seconds"] = time.perf_counter() - t0
            record["warm_start_report"] = ws_report
            L.write_json(out / "warm_start_report.json", ws_report)
            if not ws_report["audit_target_model"]["feasible"]:
                print("[warning] warm start failed the audit; it is still passed to HiGHS")
            for v in model.variables():
                v.varValue = None

        remaining = deadline - time.perf_counter() - args.reserve
        record["budget_remaining_before_solve"] = remaining
        if remaining < args.min_solve:
            # Budget already spent before the solve: the run cannot meet the
            # target; optionally solve anyway (outside the budget) to document
            # the extensive form's root LP time and bound.
            print("[info] end-to-end budget exhausted before the solve (%.0f s left); "
                  "solving %.0f s outside the budget" % (remaining, args.min_solve))
            remaining = args.min_solve
        record["solver_time_limit"] = remaining
        L.write_json(out / "experiment_status.json", {"stage": "solving", "time_limit": remaining})

        sampler = L.MemorySampler(interval=5.0).start()
        t0 = time.perf_counter()
        result = L.solve(model, remaining, args.gap, args.threads, log_path=out / "solver.log",
                         start=start, highs_options=SOLVER_PROFILES[args.solver_profile] or None)
        timings["solve_call_seconds"] = time.perf_counter() - t0
        sampler.stop()
        record["memory"] = L.fs.memory_mb()
        record["result"] = {k: result.get(k) for k in
                            ("status", "objective", "bound", "gap", "has_solution", "proven_optimal")}
        record["solver_info"] = result.get("solver_info")
        timings["solver_run_seconds"] = (result.get("solver_info") or {}).get("highs_run_time_seconds")

        parsed = L.parse_log(out / "solver.log")
        L.write_json(out / "solver_log_parsed.json", parsed)
        record["log"] = {k: parsed.get(k) for k in
                         ("original", "presolved", "presolved_types", "root_relaxation",
                          "time_to_first_incumbent_s", "report")}
        from stage0_diagnose import log_milestones
        record["milestones"] = log_milestones(out / "solver.log")
        record["user_solution_rows_in_log"] = sum(
            1 for line in (out / "solver.log").read_text(errors="replace").splitlines()
            if line.startswith(" X ") or line.startswith("X "))

        if result.get("has_solution"):
            t0 = time.perf_counter()
            recovery = recover_integral_solution(data)
            timings["recovery_seconds"] = time.perf_counter() - t0
            record["recovery"] = recovery
            t0 = time.perf_counter()
            audit = quiet(L.verify_against_original, inst["model_input"], L.values_by_name(model))
            timings["verification_seconds"] = time.perf_counter() - t0
            record["verification_original_formulation"] = {k: audit[k] for k in audit if k != "losses"}
            record["scenario_losses"] = audit["losses"]

        timings["end_to_end_seconds"] = (time.perf_counter() - t_begin) - timings.get("verification_seconds", 0.0)
        timings["end_to_end_including_verification_seconds"] = time.perf_counter() - t_begin

        objective, bound = record["result"]["objective"], record["result"]["bound"]
        record["absolute_gap"] = None if objective is None or bound is None else bound - objective
        record["target_met"] = bool(
            record["result"]["gap"] is not None and record["result"]["gap"] <= args.gap + 1e-12
            and record["result"]["status"] not in ("TimeLimit", "NoSolution")
            and timings["end_to_end_seconds"] <= args.budget)
        L.write_json(out / "experiment_result.json", record)
        L.write_json(out / "experiment_status.json", {"stage": "done"})
        print(json.dumps({"name": args.name, "status": record["result"]["status"],
                          "objective": objective, "bound": bound, "gap": record["result"]["gap"],
                          "end_to_end": timings["end_to_end_seconds"],
                          "target_met": record["target_met"]}, default=str))
        return 0

    except Exception as error:
        record["error"] = "%s: %s" % (type(error).__name__, error)
        record["traceback"] = traceback.format_exc()
        L.write_json(out / "failure.json", record)
        L.write_json(out / "experiment_status.json", {"stage": "failed", "error": record["error"]})
        print(record["traceback"])
        return 1


if __name__ == "__main__":
    sys.exit(main())
