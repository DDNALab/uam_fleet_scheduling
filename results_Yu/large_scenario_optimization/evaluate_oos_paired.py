"""
Paired out-of-sample comparison of fixed first-stage policies with valid
fixed-policy lower AND upper bounds.

For a fixed first stage x, the out-of-sample value on the N scenarios is

    V(x) = max_{y, zeta}  sum_s pi_s (P_s - C1) - theta * [zeta + sum_s pi_s (L_s - zeta)^+ / (1 - alpha)].

Lower bound (feasible): any recourse solution per scenario; zeta is then set
to the empirical VaR (Rockafellar-Uryasev).  Candidates per scenario come from
several solves; they are combined by COMMON-VaR COORDINATION: with zeta = VaR
fixed, every scenario keeps the candidate maximizing P_s - lam_max (L_s - zeta)^+,
then zeta is reset to the new VaR (monotone, repeated to a fixed point).

Upper bound (CVaR dual): theta * CVaR(L) = max { sum_s pi_s lam_s L_s :
0 <= lam_s <= lam_max = theta/(1-alpha), sum_s pi_s lam_s = theta }, hence

    V(x) <= sum_s pi_s U_s(lam_s)   for any such lam,

where U_s(lam) is the HiGHS DUAL bound of  max P_s - C1 - lam L_s  (no MIP
start).  The EXACT penalized value max_y {P_s - C1 - lam L_s} is convex in lam
(a maximum of affine functions), so it is bounded by convex combinations of the
dual bounds solved at other lam values (the bounds themselves need not be convex);
the best combination is an LP (scenario_decomposition.cvar_dual_bound).
Gap decomposition (see mathematical_propositions.md section 8f):
UB - LB = sum pi [U_s(lam_s) - (P_s - C1 - lam_s L_s)] + (theta CVaR - sum pi lam_s L_s),
with a nonnegative last term, so the residual sum is a lower bound on UB - LB.

Passes per policy (all saved as soon as they finish; finished passes are reloaded):
  1. lam = 0 for every scenario                                 (bounds + candidates)
  2. lam = lam_max for the --tail-candidates scenarios with the largest losses
  3. risk-aware refinement: recourse with zeta fixed at the coordinated VaR
     for the --tail-candidates scenarios with the largest coordinated losses
  4. selective re-optimization (--reopt-rounds x --reopt-count scenarios with
     the largest absolute residual U_s(lam_s) - best candidate value, --t-reopt s)

The same N independent scenarios (seed --seed, stream 1,000,000 + seed) are
used for every policy, so all comparisons are paired.

    python evaluate_oos_paired.py --out oos_paired/seed60 \
        --runs LD_final/seed60_S50 LD_final/seed60_S100 LD/S200 --labels S50 S100 S200
Then:  python oos_paired_stats.py oos_paired/seed60
"""

import argparse
import contextlib
import io
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "results_Yu" / "computational_improvements"))

KEEP = ("status", "objective", "bound", "gap", "seconds", "profit_minus_c1", "loss", "unserved_booked",
        "unserved_ondemand", "booked_total", "ondemand_total", "has_solution", "error")


def parse(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--runs", nargs="+", required=True)
    p.add_argument("--labels", nargs="+", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--seed", type=int, default=60, help="seed of the instance (baseline demand)")
    p.add_argument("--scenarios", type=int, default=500)
    p.add_argument("--workers", type=int, default=20)
    p.add_argument("--t-solve", type=float, default=150.0)
    p.add_argument("--gap", type=float, default=0.001)
    p.add_argument("--heuristic-effort", type=float, default=0.3,
                   help="HiGHS mip_heuristic_effort for every solve (default 0.05 finds good incumbents late)")
    p.add_argument("--tail-candidates", type=int, default=100)
    p.add_argument("--t-reopt", type=float, default=600.0)
    p.add_argument("--reopt-count", type=int, default=40)
    p.add_argument("--reopt-rounds", type=int, default=2)
    return p.parse_args(argv)


def solve_pass(pool, policy, specs, t, gap, effort):
    """specs: {sid: dict(lam=...) or dict(zeta=...)}; no MIP starts anywhere."""
    tasks = [(s, dict(mode="recourse", policy=policy, time_limit=t, gap=gap, heuristic_effort=effort, **spec))
             for s, spec in specs.items()]
    res = pool.run(tasks)
    return {str(s): dict({k: res[s].get(k) for k in KEEP}, **specs[s]) for s in specs}


def empirical_var_cvar(loss, p, alpha):
    order = np.argsort(loss, kind="stable")
    cum = np.cumsum(p[order])
    k = int(np.searchsorted(cum, alpha - 1e-12))
    var = float(loss[order[min(k, len(loss) - 1)]])
    return var, var + float(p @ np.maximum(loss - var, 0.0)) / (1.0 - alpha)


class PolicyState:
    def __init__(self, ids, probs, alpha, theta):
        self.ids = [str(s) for s in ids]
        self.p = np.array([probs[s] for s in ids])
        self.alpha, self.theta = alpha, theta
        self.lam_max = theta / (1.0 - alpha)
        self.cands = {s: [] for s in self.ids}     # feasible recourse solutions
        self.upper = {s: {} for s in self.ids}     # lam -> best (smallest) valid dual bound
        self.issues = []

    def add(self, results, source):
        for s, r in results.items():
            if r.get("has_solution") and r.get("profit_minus_c1") is not None:
                self.cands[s].append({k: r[k] for k in ("profit_minus_c1", "loss", "unserved_booked",
                                                        "unserved_ondemand", "booked_total", "ondemand_total")}
                                     | {"source": source})
            lam, b, o = r.get("lam"), r.get("bound"), r.get("objective")
            if lam is None:
                continue          # zeta-fixed solves: primal candidates only
            if b is None or not math.isfinite(b) or r.get("error"):
                self.issues.append((s, source, "no finite bound"))
                continue
            if o is not None and b < o - 1e-6 * max(1.0, abs(o)):
                self.issues.append((s, source, "bound below incumbent"))
                continue
            lam = float(lam)
            self.upper[s][lam] = min(self.upper[s].get(lam, math.inf), float(b))

    def coordinate(self):
        """Common-VaR coordination of the candidates (monotone fixed point)."""
        P = {s: np.array([c["profit_minus_c1"] for c in self.cands[s]]) for s in self.ids}
        Lo = {s: np.array([c["loss"] for c in self.cands[s]]) for s in self.ids}
        choice = {s: int(np.argmax(P[s] - self.theta * Lo[s])) for s in self.ids}
        best_obj, best_choice, history = -math.inf, None, []
        for _ in range(100):
            loss = np.array([Lo[s][choice[s]] for s in self.ids])
            prof = np.array([P[s][choice[s]] for s in self.ids])
            var, cvar = empirical_var_cvar(loss, self.p, self.alpha)
            obj = float(self.p @ prof) - self.theta * cvar
            history.append(obj)
            if obj > best_obj + 1e-9:
                best_obj, best_choice = obj, dict(choice)
            else:
                break
            choice = {s: int(np.argmax(P[s] - self.lam_max * np.maximum(Lo[s] - var, 0.0))) for s in self.ids}
        self.choice = best_choice
        return best_obj, history

    def chosen(self):
        return [self.cands[s][self.choice[s]] for s in self.ids]

    def metrics(self):
        ch = self.chosen()
        prof = np.array([c["profit_minus_c1"] for c in ch])
        loss = np.array([c["loss"] for c in ch])
        ub = np.array([c["unserved_booked"] for c in ch])
        uo = np.array([c["unserved_ondemand"] for c in ch])
        bt = np.array([c["booked_total"] for c in ch])
        ot = np.array([c["ondemand_total"] for c in ch])
        var, cvar = empirical_var_cvar(loss, self.p, self.alpha)
        p = self.p
        return {"objective": float(p @ prof) - self.theta * cvar, "expected_profit_minus_c1": float(p @ prof),
                "var": var, "cvar": cvar, "theta_cvar": self.theta * cvar, "expected_loss": float(p @ loss),
                "booked_service_rate": 1.0 - float(p @ ub) / float(p @ bt),
                "ondemand_service_rate": 1.0 - float(p @ uo) / float(p @ ot),
                "expected_unserved_booked": float(p @ ub), "expected_unserved_ondemand": float(p @ uo)}

    def upper_bound(self, loss_max):
        from scenario_decomposition import cvar_dual_bound
        if any(not self.upper[s] for s in self.ids):
            return None, None
        # sum_s pi_s lam_s = theta needs enough lam > 0 solves (not yet after the lam = 0 pass)
        if float(sum(self.p[i] * max(self.upper[s]) for i, s in enumerate(self.ids))) < self.theta - 1e-9:
            return None, None
        ub, lam_eff = cvar_dual_bound({s: self.upper[s] for s in self.ids}, dict(zip(self.ids, self.p)),
                                      self.theta, self.lam_max, loss_max)
        return ub, lam_eff

    def residuals(self, lam_eff):
        """Absolute residual at the dominant solved lam of each scenario."""
        out = {}
        for s in self.ids:
            lams = sorted(self.upper[s])
            lam = min(lams, key=lambda l: abs(l - lam_eff[s]))
            best = max(c["profit_minus_c1"] - lam * c["loss"] for c in self.cands[s]) if self.cands[s] else -math.inf
            out[s] = (self.upper[s][lam] - best, lam)
        return out

    def per_scenario(self):
        """Per-scenario arrays of the chosen solution (for paired statistics)."""
        ch = self.chosen()
        return {k: [c[k] for c in ch] for k in ("profit_minus_c1", "loss", "unserved_booked", "unserved_ondemand",
                                                 "booked_total", "ondemand_total")}


def main(argv=None):
    args = parse(argv)
    out = HERE / args.out
    out.mkdir(parents=True, exist_ok=True)
    import ci_lib as L
    from scenario_generator import generate_scenarios
    from scenario_decomposition import ScenarioPool

    oos_seed = 1_000_000 + args.seed
    with contextlib.redirect_stdout(io.StringIO()):
        base = L.build_instance(seed=args.seed, raw_count=1, retained=1, no_reduction=True)
        oos = generate_scenarios(base["baseline"], n_scenarios=args.scenarios, seed=oos_seed,
                                 parameters=base["parameters"])
        inst = L.build_instance(seed=args.seed, raw_count=args.scenarios, retained=args.scenarios,
                                no_reduction=True, raw_set=oos)
    mi = inst["model_input"]
    ids = list(mi["scenarios"])
    sid_of = {str(s): s for s in ids}
    probs = {s: float(mi["scenarios"][s]["probability"]) for s in ids}
    alpha, theta = float(mi["parameters"]["cvar"]["alpha"]), float(mi["parameters"]["cvar"]["weight"])
    meta = {"seed": args.seed, "oos_seed": oos_seed, "scenarios": len(ids), "alpha": alpha, "theta": theta,
            "fingerprint": L.scenario_fingerprint(oos), "args": vars(args)}
    (out / "meta.json").write_text(json.dumps(meta, indent=1))
    print("[OOS] %d scenarios (oos seed %d), fingerprint %s" % (len(ids), oos_seed, meta["fingerprint"]), flush=True)

    pool = ScenarioPool(mi, ids, args.workers)
    loss_max = max(pool.loss_max.values())
    try:
        for run, label in zip(args.runs, args.labels):
            folder = out / label
            folder.mkdir(exist_ok=True)
            result = json.loads((HERE / run / "result.json").read_text())
            policy = result["best_policy"]
            st = PolicyState(ids, probs, alpha, theta)
            log = []

            def step(name, make_specs, t):
                f = folder / ("pass_%s.json" % name)
                if f.exists():
                    res = json.loads(f.read_text())
                else:
                    specs = make_specs()
                    t0 = time.perf_counter()
                    res = solve_pass(pool, policy, {sid_of[s]: v for s, v in specs.items()}, t, args.gap,
                                     args.heuristic_effort)
                    sec = time.perf_counter() - t0
                    f.write_text(json.dumps({"seconds": sec, "results": res}, indent=0))
                    res = {"seconds": sec, "results": res}
                st.add(res["results"], name)
                lb, _ = st.coordinate()
                ub, lam_eff = st.upper_bound(loss_max)
                limited = sum(1 for r in res["results"].values() if r.get("status") != "Optimal")
                entry = {"pass": name, "solves": len(res["results"]), "time_limited": limited,
                         "seconds": res["seconds"], "lb": lb, "ub": ub,
                         "abs_gap": None if ub is None else ub - lb}
                log.append(entry)
                print("[OOS %s] %-14s %3d solves (%3d time-limited) %5.0f s  LB %.1f  UB %s"
                      % (label, name, entry["solves"], limited, res["seconds"], lb,
                         "n/a" if ub is None else "%.1f (gap %.1f)" % (ub, ub - lb)), flush=True)
                return lb, ub, lam_eff

            # 1. lam = 0 everywhere
            step("lam0", lambda: {s: {"lam": 0.0} for s in st.ids}, args.t_solve)
            # 2. lam = lam_max for the largest-loss scenarios
            lam0_loss = {s: min(c["loss"] for c in st.cands[s]) if st.cands[s] else math.inf for s in st.ids}
            tail = sorted(st.ids, key=lambda s: -lam0_loss[s])[:args.tail_candidates]
            step("lammax", lambda: {s: {"lam": st.lam_max} for s in tail}, args.t_solve)
            # 3. risk-aware refinement at the coordinated VaR
            var = st.metrics()["var"]
            loss_now = {s: st.cands[s][st.choice[s]]["loss"] for s in st.ids}
            near = sorted(st.ids, key=lambda s: -loss_now[s])[:args.tail_candidates]
            lb, ub, lam_eff = step("zeta_fixed", lambda: {s: {"zeta": var} for s in near}, args.t_solve)
            # 4. selective re-optimization of the largest absolute residuals
            for k in range(args.reopt_rounds):
                res_s = st.residuals(lam_eff)
                worst = sorted(st.ids, key=lambda s: -res_s[s][0])[:args.reopt_count]
                lb, ub, lam_eff = step("reopt%d" % (k + 1), lambda: {s: {"lam": res_s[s][1]} for s in worst},
                                       args.t_reopt)

            res_s = st.residuals(lam_eff)
            summary = {"run": run, "label": label, "policy_source": result.get("best_policy_source"),
                       "in_sample_lb": result["certificate"]["lb"], "in_sample_ub": result["certificate"]["ub"],
                       "training_scenarios": result.get("instance", {}).get("scenarios"),
                       "lb": lb, "ub": ub, "abs_gap": ub - lb if ub is not None else None,
                       "rel_gap": (ub - lb) / lb if ub is not None and lb > 0 else None,
                       **{"metric_" + k: v for k, v in st.metrics().items()},
                       "passes": log, "bound_issues": st.issues[:50],
                       "tail_lambda_mass": float(sum(st.p[i] for i, s in enumerate(st.ids)
                                                     if lam_eff[s] > 0.5 * st.lam_max)),
                       "residual_quantiles": np.quantile([v[0] for v in res_s.values()],
                                                         [0.5, 0.9, 0.99, 1.0]).tolist(),
                       "chosen_sources": {src: sum(1 for c in st.chosen() if c["source"] == src)
                                          for src in {c["source"] for c in st.chosen()}}}
            (folder / "summary.json").write_text(json.dumps(summary, indent=1, default=float))
            (folder / "per_scenario.json").write_text(json.dumps(
                {"ids": st.ids, "probabilities": st.p.tolist(), **st.per_scenario(),
                 "lam_eff": [lam_eff[s] for s in st.ids],
                 "upper": {s: {str(k): v for k, v in st.upper[s].items()} for s in st.ids},
                 "residual": [res_s[s][0] for s in st.ids]}, indent=0))
            print("[OOS %s] final LB %.1f  UB %.1f  (gap %.1f = %.2f%%)"
                  % (label, lb, ub, ub - lb, 100 * (ub - lb) / lb), flush=True)
    finally:
        pool.close()


if __name__ == "__main__":
    main()
