"""
Run algorithm A2/A3 (parallel consensus optimization with scenario-based
optimality certification; optional scenario bundles) on a full-scale instance
with N unreduced scenarios -- the first N scenarios of the seed's ensemble,
each with probability 1/N.  No extensive-form model is built.

The 3,600 s budget is end-to-end: scenario generation, model construction,
all scenario solves, consensus, repair, recourse, bounds and the audit.

    python run_a2.py --name A2/S50 --scenarios 50
    python run_a2.py --name A3/S200_b2 --scenarios 200 --bundle-size 2

Outputs in <name>/:
  result.json        everything (configuration, timings, per-scenario solves,
                     bounds, policies, audit, certificate history)
  certificate.json   LB, UB, gaps and the numbers needed to recompute them
  solution.npz       column vectors of the certified solution, per scenario
  console log        via the caller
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


def parse(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--name", required=True)
    p.add_argument("--seed", type=int, default=60)
    p.add_argument("--scenarios", type=int, required=True)
    p.add_argument("--workers", type=int, default=16)
    p.add_argument("--policy-scenarios", type=int, default=32,
                   help="wait-and-see policies are computed for the first K scenarios (0 = all)")
    p.add_argument("--t-ws", type=float, default=200.0)
    p.add_argument("--gap-ws", type=float, default=0.01)
    p.add_argument("--t-rec", type=float, default=60.0)
    p.add_argument("--gap-rec", type=float, default=0.002)
    p.add_argument("--t-refine", type=float, default=40.0, help="0 disables the zeta refinement")
    p.add_argument("--refine-steps", type=int, default=1)
    p.add_argument("--t-bound", type=float, default=90.0)
    p.add_argument("--gap-bound", type=float, default=0.002)
    p.add_argument("--tail-mass", type=float, default=0.3)
    p.add_argument("--bundle-size", type=int, default=1)
    p.add_argument("--bundle-rule", default="dissimilar", choices=["random", "similar", "dissimilar"])
    p.add_argument("--t-bundle", type=float, default=300.0)
    p.add_argument("--budget", type=float, default=3600.0)
    p.add_argument("--target-gap", type=float, default=0.05)
    p.add_argument("--force", action="store_true")
    return p.parse_args(argv)


def jsonable(obj):
    if isinstance(obj, dict):
        return {str(k): jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [jsonable(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, (np.floating, np.integer)):
        return obj.item()
    if isinstance(obj, float) and (obj != obj or obj in (float("inf"), float("-inf"))):
        return str(obj)
    return obj


def main(argv=None):
    args = parse(argv)
    out = HERE / args.name
    if (out / "result.json").exists() and not args.force:
        raise SystemExit("%s exists; use --force to overwrite" % out)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()

    import ci_lib as L
    from consensus_algorithm import run_a2

    with contextlib.redirect_stdout(io.StringIO()):
        inst = L.build_instance(seed=args.seed, raw_count=args.scenarios, retained=args.scenarios,
                                no_reduction=True)
    mi = inst["model_input"]
    t_inst = time.perf_counter() - t0
    probs = [float(s["probability"]) for s in mi["scenarios"].values()]
    scenario_info = {
        "seed": args.seed, "scenarios": len(probs), "unreduced": True,
        "probability_min": min(probs), "probability_max": max(probs), "probability_sum": sum(probs),
        "fingerprint": L.scenario_fingerprint(inst["raw"]),
        "ids": [int(s.id) for s in inst["raw"]],
        "generation_seconds": inst["timings"].get("scenario_generation_seconds"),
        "instance_seconds": t_inst,
    }
    print("[A2] instance: %d scenarios (unreduced, p = %.4g each), built in %.1f s"
          % (len(probs), probs[0], t_inst), flush=True)

    cfg = dict(workers=args.workers, policy_scenarios=args.policy_scenarios or None, t_ws=args.t_ws,
               gap_ws=args.gap_ws, t_rec=args.t_rec, gap_rec=args.gap_rec, t_refine=args.t_refine,
               refine_steps=args.refine_steps, t_bound=args.t_bound, gap_bound=args.gap_bound,
               tail_mass=args.tail_mass, bundle_size=args.bundle_size, bundle_rule=args.bundle_rule,
               t_bundle=args.t_bundle, budget=args.budget, target_gap=args.target_gap, reserve=30.0, t0=t0)
    record = run_a2(mi, cfg, log=lambda m: print(m, flush=True))
    end_to_end = time.perf_counter() - t0

    values = record.pop("best_values", {})
    record.pop("named_solution", None)
    np.savez_compressed(out / "solution.npz", **{str(s): np.asarray(v) for s, v in values.items()})
    cert = record["certificate"]
    record["instance"] = scenario_info
    record["argv"] = sys.argv
    record["timings"]["end_to_end_seconds"] = end_to_end
    record["target_met"] = bool(cert["rel_gap"] is not None and cert["rel_gap"] <= args.target_gap
                                and end_to_end <= args.budget and record.get("audit", {}).get("feasible"))
    record["extensive_form_built"] = False
    (out / "result.json").write_text(json.dumps(jsonable(record), indent=1))
    (out / "certificate.json").write_text(json.dumps(jsonable({
        "lb": cert["lb"], "ub": cert["ub"], "abs_gap": cert["abs_gap"], "rel_gap": cert["rel_gap"],
        "lb_source": cert["lb_source"], "ub_source": cert["ub_source"],
        "audit_feasible": record.get("audit", {}).get("feasible"),
        "end_to_end_seconds": end_to_end, "target_met": record["target_met"],
        "probabilities": record.get("probabilities"),
        "upper_by_lambda": record.get("upper_by_lambda"),
        "lambda_effective": record.get("lambda_effective"),
        "bundles": record.get("bundles"),
        "best_solution": record.get("best_solution"),
        "theta_alpha": {"theta": float(mi["parameters"]["cvar"]["weight"]),
                        "alpha": float(mi["parameters"]["cvar"]["alpha"])},
        "loss_max": record.get("loss_max"),
    }), indent=1))
    print("[A2] done in %.0f s: LB %.1f  UB %.1f  gap %s  target met: %s"
          % (end_to_end, cert["lb"], cert["ub"], cert["rel_gap"], record["target_met"]), flush=True)


if __name__ == "__main__":
    main()
