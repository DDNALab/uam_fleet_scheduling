"""
Run A2-LD (LP-guided Lagrangian scenario decomposition with optimality
certification, src/lagrangian_decomposition.py) on a full-scale instance with
N unreduced scenarios (the first N of the seed's ensemble, p = 1/N each).
No extensive-form model is built.  The budget is end-to-end.

    python run_ld.py --name LD/S50 --scenarios 50

Outputs in <name>/: result.json, certificate.json, solution.npz.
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

from run_a2 import jsonable  # noqa: E402


def parse(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--name", required=True)
    p.add_argument("--seed", type=int, default=60)
    p.add_argument("--scenarios", type=int, required=True)
    p.add_argument("--workers", type=int, default=16)
    p.add_argument("--t-rec", type=float, default=60.0)
    p.add_argument("--gap-rec", type=float, default=0.002)
    p.add_argument("--t-refine", type=float, default=40.0, help="0 disables the zeta refinement")
    p.add_argument("--refine-steps", type=int, default=1)
    p.add_argument("--t-lag", type=float, default=90.0)
    p.add_argument("--gap-lag", type=float, default=0.002)
    p.add_argument("--ls-radius", type=float, default=0.05, help="trust-region radius (fraction); 0 = none")
    p.add_argument("--ls-tol", type=float, default=3e-3, help="relative L-shaped gap (bound vs best LP value)")
    p.add_argument("--ls-max-iter", type=int, default=300)
    p.add_argument("--ls-time", type=float, default=600.0)
    p.add_argument("--ls-full-every", type=int, default=5)
    p.add_argument("--ls-prune-every", type=int, default=10, help="0 disables cut pruning")
    p.add_argument("--budget", type=float, default=3600.0)
    p.add_argument("--target-gap", type=float, default=0.05)
    p.add_argument("--no-consensus-candidate", action="store_true",
                   help="skip evaluating the mean of the Lagrangian subproblem plans as a candidate")
    p.add_argument("--early-stop", action="store_true",
                   help="audit and stop as soon as the certified gap meets --target-gap")
    p.add_argument("--lp-lagrangian", action="store_true",
                   help="also evaluate the Lagrangian bound with LP subproblems (validation)")
    p.add_argument("--force", action="store_true")
    return p.parse_args(argv)


def save_certificate_data(out, cdata):
    """certificate_data.npz: multipliers, probabilities, subproblem bounds and the
    audited per-scenario objective terms, so that LB and UB can be recomputed
    without the solver (see reconstruct_certificate.py)."""
    if not cdata:
        return
    arrays, scalars = {}, {}
    for k, v in cdata.items():
        if isinstance(v, np.ndarray):
            arrays[k] = v
        elif isinstance(v, list):
            arrays[k] = np.array(v)
        else:
            scalars[k] = v
    np.savez_compressed(out / "certificate_data.npz", **arrays)
    (out / "certificate_data.json").write_text(json.dumps(jsonable(scalars), indent=1))


def main(argv=None):
    args = parse(argv)
    out = HERE / args.name
    if (out / "result.json").exists() and not args.force:
        raise SystemExit("%s exists; use --force to overwrite" % out)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()

    import ci_lib as L
    from lagrangian_decomposition import run_a2ld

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
    print("[LD] instance: %d scenarios (unreduced, p = %.4g each), built in %.1f s"
          % (len(probs), probs[0], t_inst), flush=True)

    cfg = dict(workers=args.workers, t_rec=args.t_rec, gap_rec=args.gap_rec, t_refine=args.t_refine,
               refine_steps=args.refine_steps, t_lag=args.t_lag, gap_lag=args.gap_lag,
               ls_radius=args.ls_radius, ls_tol=args.ls_tol, ls_max_iter=args.ls_max_iter, ls_time=args.ls_time,
               ls_full_every=args.ls_full_every, ls_prune_every=args.ls_prune_every,
               budget=args.budget, target_gap=args.target_gap, reserve=30.0, t0=t0,
               consensus_candidate=not args.no_consensus_candidate, early_stop=args.early_stop,
               lp_lagrangian=args.lp_lagrangian)
    record = run_a2ld(mi, cfg, log=lambda m: print(m, flush=True))
    end_to_end = time.perf_counter() - t0

    values = record.pop("best_values", {})
    np.savez_compressed(out / "solution.npz", **{str(s): np.asarray(v) for s, v in values.items()})
    save_certificate_data(out, record.pop("certificate_data", None))
    cert = record["certificate"]
    record["instance"] = scenario_info
    record["argv"] = sys.argv
    record["timings"]["end_to_end_seconds"] = end_to_end
    record["target_met"] = bool(cert["status"] == "valid" and cert["rel_gap"] is not None
                                and cert["rel_gap"] <= args.target_gap
                                and end_to_end <= args.budget and record.get("audit", {}).get("feasible"))
    record["extensive_form_built"] = False
    (out / "result.json").write_text(json.dumps(jsonable(record), indent=1))
    (out / "certificate.json").write_text(json.dumps(jsonable({
        "lb": cert["lb"], "ub": cert["ub"], "abs_gap": cert["abs_gap"], "rel_gap": cert["rel_gap"],
        "lb_source": cert["lb_source"], "ub_source": cert["ub_source"], "status": cert["status"],
        "early_stop": record.get("early_stop"),
        "audit_feasible": record.get("audit", {}).get("feasible"),
        "end_to_end_seconds": end_to_end, "target_met": record["target_met"],
        "ub_lshaped_lp": record.get("lshaped", {}).get("bound"),
        "ub_lagrangian": record.get("ub_lagrangian"),
        "best_policy_source": record.get("best_policy_source"),
        "best_solution": {k: v for k, v in record.get("best_solution", {}).items() if k != "scenario"},
        "theta_alpha": {"theta": float(mi["parameters"]["cvar"]["weight"]),
                        "alpha": float(mi["parameters"]["cvar"]["alpha"])},
        "loss_max": record.get("loss_max"),
    }), indent=1))
    print("[LD] done in %.0f s: LB %.1f  UB %.1f  gap %s  target met: %s"
          % (end_to_end, cert["lb"], cert["ub"], cert["rel_gap"], record["target_met"]), flush=True)


if __name__ == "__main__":
    main()
