"""
A2: parallel consensus optimization with scenario-based optimality certification.

No extensive-form model is built.  The certificate rests only on

* a feasible solution of the ORIGINAL problem (common first stage, a recourse
  solution for every scenario, zeta = its empirical VaR), audited row by row in
  every scenario model, whose objective is the lower bound LB; and
* a valid upper bound UB on the optimum Z* of the original problem.

Primal side
  wait-and-see policies of a subset of scenarios -> probability-weighted mean
  -> minimum-change first-stage repair -> fixed-policy recourse of EVERY
  scenario (parallel) -> zeta refinement: with zeta fixed at the current VaR the
  objective is separable, so each scenario is re-solved for
      max P_s - C1 - theta/(1-alpha) * (L_s - zeta)^+
  (warm-started from its current solution, the better of the two is kept), and
  zeta is reset to the new VaR.  Each step cannot lower the objective.

Dual side (CVaR-dual scenario bound, see scenario_decomposition.cvar_dual_bound)
  theta*CVaR_alpha(L) = max { sum pi_s lam_s L_s : 0 <= lam_s <= theta/(1-alpha),
                              sum pi_s lam_s = theta },
  so for every such lam,  Z* <= sum_s pi_s V_s(lam_s)  with
  V_s(lam) = max { P_s - C1 - lam L_s } over scenario s's own first stage and
  recourse (nonanticipativity relaxed).  HiGHS dual bounds U_s(lam) >= V_s(lam)
  are valid even for time-limited solves.  U_s is computed at lam = 0 for every
  scenario and at lam = theta/(1-alpha) for the scenarios most likely to be in
  the tail; a small LP picks the best convex combination.  The plain
  independent-scenario bound is the special case lam_s = theta for all s.

Optional: Lagrangian multipliers on (x0, n, b, zeta) (``lagrange`` mode), kept
for experimentation; not used by default.
"""

import contextlib
import io
import math
import time

import numpy as np

from scenario_decomposition import (ScenarioPool, cvar_dual_bound, empirical_cvar,
                                    lower_bound)
from warm_start import consensus_policy, repair_first_stage


def _now():
    return time.perf_counter()


class Certificate:
    """Best feasible objective (LB) and best valid upper bound (UB) with a history."""

    def __init__(self, t0):
        self.t0 = t0
        self.lb = -math.inf
        self.ub = math.inf
        self.lb_source = self.ub_source = None
        self.history = []
        self.first_time = {}

    def update(self, lb=None, ub=None, source=""):
        if lb is not None and lb > self.lb:
            self.lb, self.lb_source = lb, source
        if ub is not None and ub < self.ub:
            self.ub, self.ub_source = ub, source
        gap = self.gap()
        t = _now() - self.t0
        self.history.append({"time": t, "lb": self.lb, "ub": self.ub, "rel_gap": gap, "event": source})
        for target in (0.10, 0.05, 0.02):
            if gap is not None and gap <= target and target not in self.first_time:
                self.first_time[target] = t

    def gap(self):
        if not (math.isfinite(self.lb) and math.isfinite(self.ub)) or self.lb <= 0:
            return None  # relative gap undefined; the absolute gap is reported
        return (self.ub - self.lb) / self.lb

    def finalize(self, lb_audited, audit_feasible, tol=1e-6):
        """
        Final certificate (used by A2-LD): the lower bound is the objective
        RECOMPUTED from the audited assembled solution, never a value reported
        by a solver.  Without a feasible audit there is no lower bound.  If the
        bounds cross (LB > UB beyond tolerance) the certificate is rejected:
        status 'inconsistent', no relative gap.
        """
        prior = self.lb_source
        if not audit_feasible or lb_audited is None or not math.isfinite(lb_audited):
            self.lb, self.lb_source, self.status = -math.inf, "no audited feasible solution", "no_feasible_solution"
        else:
            self.lb, self.lb_source = float(lb_audited), "audited assembled solution (%s)" % prior
            scale = max(1.0, abs(self.ub)) if math.isfinite(self.ub) else 1.0
            self.status = "inconsistent" if self.lb > self.ub + tol * scale else "valid"
        self.history.append({"time": _now() - self.t0, "lb": self.lb, "ub": self.ub,
                             "rel_gap": self.gap(), "event": "final audited certificate: " + self.status})
        return self.status

    def gap_checked(self):
        return None if getattr(self, "status", "valid") != "valid" else self.gap()

    def summary(self):
        return {"lb": self.lb, "ub": self.ub, "abs_gap": self.ub - self.lb,
                "status": getattr(self, "status", "not_finalized"),
                "rel_gap": self.gap_checked(), "lb_source": self.lb_source, "ub_source": self.ub_source,
                "time_to_gap": {"%g" % k: v for k, v in self.first_time.items()},
                "history": self.history}


def _quiet(function, *args, **kwargs):
    with contextlib.redirect_stdout(io.StringIO()):
        return function(*args, **kwargs)


def evaluate_policy(pool, ids, probs, policy, alpha, theta, time_limit, gap, effort=None):
    """Fixed-policy recourse of every scenario (parallel) and the assembled objective.
    ``effort``: optional HiGHS mip_heuristic_effort of the recourse solves (primal only)."""
    rec = pool.run([(s, dict(mode="recourse", policy=policy, time_limit=time_limit, gap=gap,
                             return_values=True, heuristic_effort=effort)) for s in ids])
    missing = [s for s in ids if not rec[s].get("has_solution")]
    limit = time_limit
    while missing and limit < 8 * time_limit:
        # The recourse always has a feasible point (cancel everything, serve
        # nobody); "no solution" only means HiGHS' heuristics ran out of time.
        limit *= 2
        rec.update(pool.run([(s, dict(mode="recourse", policy=policy, time_limit=limit, gap=gap,
                                      return_values=True, heuristic_effort=effort)) for s in missing]))
        missing = [s for s in ids if not rec[s].get("has_solution")]
    if missing:
        raise RuntimeError("no recourse solution for scenarios %s" % missing[:10])
    lb, parts = lower_bound([rec[s]["profit_minus_c1"] for s in ids], [rec[s]["loss"] for s in ids],
                            [probs[s] for s in ids], alpha, theta)
    return lb, parts, rec


def refine_zeta(pool, ids, probs, policy, rec, parts, alpha, theta, time_limit, gap, effort=None):
    """
    One block-coordinate step on zeta: with zeta = current VaR fixed, re-solve
    every scenario's recourse for  P_s - C1 - theta/(1-alpha) (L_s - zeta)^+
    (warm start = current solution), keep per scenario the better of old/new
    under that zeta, then reset zeta to the new VaR.  Never decreases the objective.
    """
    zeta = parts["var"]
    lam_max = theta / (1.0 - alpha)
    tasks = []
    for s in ids:
        start = np.array(rec[s]["values"], dtype=float)
        tasks.append((s, dict(mode="recourse", policy=policy, zeta=zeta, time_limit=time_limit,
                              gap=gap, start=start, return_values=True, heuristic_effort=effort)))
    new = pool.run(tasks)
    merged, switched = {}, 0
    for s in ids:
        old_val = rec[s]["profit_minus_c1"] - lam_max * max(rec[s]["loss"] - zeta, 0.0)
        cand = new[s]
        if cand.get("has_solution"):
            new_val = cand["profit_minus_c1"] - lam_max * max(cand["loss"] - zeta, 0.0)
            if new_val > old_val + 1e-9:
                merged[s] = cand
                switched += 1
                continue
        merged[s] = rec[s]
    lb, new_parts = lower_bound([merged[s]["profit_minus_c1"] for s in ids], [merged[s]["loss"] for s in ids],
                                [probs[s] for s in ids], alpha, theta)
    return lb, new_parts, merged, switched


def run_a2(model_input, cfg, log=print):
    """
    cfg: workers, policy_scenarios (None = all), t_ws, gap_ws, t_rec, gap_rec,
         t_refine (0 = no zeta refinement), t_bound, gap_bound, tail_mass,
         bound_all_theta (also lam = theta for all scenarios), budget, target_gap,
         reserve, options, full_audit, t0.
    """
    t0 = cfg.get("t0", _now())
    timings = {}
    record = {"config": {k: v for k, v in cfg.items() if k not in ("t0", "out", "options")}}
    ids = list(model_input["scenarios"])
    probs = {s: float(model_input["scenarios"][s]["probability"]) for s in ids}
    parameters = model_input["parameters"]
    alpha = float(parameters["cvar"]["alpha"])
    theta = float(parameters["cvar"]["weight"])
    lam_max = theta / (1.0 - alpha)
    cert = Certificate(t0)

    t = _now()
    pool = ScenarioPool(model_input, ids, cfg["workers"], cfg.get("options"))
    timings["model_construction_seconds"] = _now() - t
    timings["model_construction_cpu_seconds"] = sum(pool.build_seconds.values())
    loss_max = max(pool.loss_max.values())
    meta = pool.meta(ids[0])
    record["scenario_model_size"] = {"variables": len(meta["names"])}
    log("[A2] %d scenarios, %d workers, models built in %.1f s"
        % (len(ids), cfg["workers"], timings["model_construction_seconds"]))
    best = None
    upper = {s: {} for s in ids}
    try:
        # ---- 1. scenario policies (wait-and-see, lam = theta) ------------------
        k = cfg.get("policy_scenarios")
        subset = ids if not k or k >= len(ids) else ids[:k]
        t = _now()
        ws = pool.run([(s, dict(mode="ws", time_limit=cfg["t_ws"], gap=cfg["gap_ws"])) for s in subset])
        timings["scenario_optimization_seconds"] = _now() - t
        good = [s for s in subset if ws[s].get("has_solution")]
        for s in subset:
            if ws[s].get("bound") is not None and math.isfinite(ws[s]["bound"]):
                upper[s][theta] = ws[s]["bound"]
        record["wait_and_see"] = {str(s): {k2: ws[s].get(k2) for k2 in
                                           ("status", "objective", "bound", "gap", "seconds", "loss", "nodes")}
                                  for s in subset}
        record["wait_and_see_policies"] = {str(s): ws[s]["first_stage"] for s in good}
        if len(subset) == len(ids) and all(theta in upper[s] for s in ids):
            ub_ws = sum(probs[s] * upper[s][theta] for s in ids)
            record["ub_independent"] = ub_ws
            cert.update(ub=ub_ws, source="independent scenario bound")
            log("[A2] independent-scenario bound %.1f" % ub_ws)

        # ---- 2. consensus + repair ------------------------------------------
        t = _now()
        cons = consensus_policy({s: ws[s]["first_stage"] for s in good}, {s: probs[s] for s in good},
                                rule=cfg.get("rule", "mean"))
        timings["consensus_seconds"] = _now() - t
        t = _now()
        policy, repair = _quiet(repair_first_stage, model_input,
                                dict(cons, **{p: 0.0 for p in meta["protection"]}))
        timings["repair_seconds"] = _now() - t
        record.update({"consensus_policy": cons, "policy": policy, "repair": repair})

        # ---- 3. fixed-policy recourse of every scenario ---------------------
        t = _now()
        lb, parts, rec = evaluate_policy(pool, ids, probs, policy, alpha, theta, cfg["t_rec"], cfg["gap_rec"])
        timings["recourse_seconds"] = _now() - t
        record["initial_consensus"] = {"lb": lb, **parts}
        cert.update(lb=lb, source="consensus policy")
        log("[A2] consensus policy objective %.1f (VaR %.1f, CVaR %.2f)" % (lb, parts["var"], parts["cvar"]))
        best = {"policy": policy, "rec": rec, "parts": parts}

        # ---- 4. zeta refinement ---------------------------------------------
        refinements = []
        t = _now()
        for _ in range(cfg.get("refine_steps", 1) if cfg.get("t_refine") else 0):
            lb2, parts2, rec2, switched = refine_zeta(pool, ids, probs, policy, best["rec"], best["parts"],
                                                      alpha, theta, cfg["t_refine"], cfg["gap_rec"])
            refinements.append({"lb": lb2, "var": parts2["var"], "cvar": parts2["cvar"], "switched": switched})
            log("[A2] zeta refinement: %.1f (VaR %.1f, CVaR %.2f, %d scenarios changed)"
                % (lb2, parts2["var"], parts2["cvar"], switched))
            if lb2 > cert.lb:
                best = {"policy": policy, "rec": rec2, "parts": parts2}
            cert.update(lb=lb2, source="zeta refinement")
            if switched == 0:
                break
        timings["zeta_refinement_seconds"] = _now() - t
        record["zeta_refinement"] = refinements

        # ---- 5. CVaR-dual scenario bounds -----------------------------------
        t = _now()
        losses = {s: best["rec"][s]["loss"] for s in ids}
        order = sorted(ids, key=lambda s: -losses[s])
        tail, mass = [], 0.0
        for s in order:
            if mass >= cfg.get("tail_mass", 0.3) - 1e-12:
                break
            tail.append(s)
            mass += probs[s]
        tasks = []
        for s in ids:
            start = np.array(best["rec"][s]["values"], dtype=float)
            tasks.append((s, dict(mode="ws", lam=0.0, time_limit=cfg["t_bound"], gap=cfg["gap_bound"],
                                  start=start)))
        b0 = pool.run(tasks)
        t_mid = _now()
        btail = pool.run([(s, dict(mode="ws", lam=lam_max, time_limit=cfg["t_bound"], gap=cfg["gap_bound"],
                                   start=np.array(best["rec"][s]["values"], dtype=float)))
                          for s in tail])
        timings["bound_lam0_seconds"] = t_mid - t
        timings["bound_tail_seconds"] = _now() - t_mid
        for s in ids:
            if b0[s].get("bound") is not None and math.isfinite(b0[s]["bound"]):
                upper[s][0.0] = b0[s]["bound"]
        for s in tail:
            if btail[s].get("bound") is not None and math.isfinite(btail[s]["bound"]):
                upper[s][lam_max] = btail[s]["bound"]
        usable = all(upper[s] for s in ids)
        if usable:
            ub, lam_eff = cvar_dual_bound(upper, probs, theta, lam_max, loss_max)
            cert.update(ub=ub, source="CVaR-dual scenario bound")
            record["ub_cvar_dual"] = ub
            record["lambda_effective"] = {str(s): v for s, v in lam_eff.items()}
            log("[A2] CVaR-dual scenario bound %.1f  -> gap %s" % (ub, cert.gap()))
        timings["bound_total_seconds"] = _now() - t
        record["bound_solves"] = {
            "lam0": {str(s): {k2: b0[s].get(k2) for k2 in ("status", "objective", "bound", "gap", "seconds", "loss")}
                     for s in ids},
            "lam_tail": {str(s): {k2: btail[s].get(k2) for k2 in ("status", "objective", "bound", "gap", "seconds",
                                                                   "loss")} for s in tail},
            "tail_scenarios": [str(s) for s in tail], "tail_mass": mass}
        record["upper_by_lambda"] = {str(s): {"%g" % lam: u for lam, u in upper[s].items()} for s in ids}

        # ---- 5b. scenario-bundle bounds (optional) ----------------------------
        if cfg.get("bundle_size", 1) > 1 and usable and (cert.gap() is None or cert.gap() > cfg["target_gap"]):
            t = _now()
            plans = {s: b0[s].get("first_stage") for s in ids}
            bundles = make_bundles(ids, probs, plans, cfg["bundle_size"], cfg.get("bundle_rule", "dissimilar"),
                                   seed=cfg.get("bundle_seed", 0))
            names = {s: pool.meta(s)["names"] for s in ids}
            items = []
            for bid, members in enumerate(bundles):
                start = {}
                for s in members:
                    v = best["rec"][s]["values"]
                    start.update({nm: float(v[i]) for i, nm in enumerate(names[s])})
                start.update({nm: float(val) for nm, val in best["policy"].items()})
                items.append((bid, members, {s: probs[s] for s in members}, {s: lam_eff[s] for s in members},
                              start, cfg["t_bundle"], cfg.get("gap_bundle", 1e-4)))
            del names
            res_b = pool.run_bundles(items)
            mass = {bid: sum(probs[s] for s in members) for bid, members in enumerate(bundles)}
            ok = all("bound" in res_b[b] and math.isfinite(res_b[b]["bound"]) for b in res_b)
            if ok:
                residual = abs(sum(probs[s] * lam_eff[s] for s in ids) - theta)
                ub_b = sum(mass[b] * res_b[b]["bound"] for b in res_b) + residual * loss_max
                cert.update(ub=ub_b, source="bundle bound (size %d, %s)" % (cfg["bundle_size"],
                                                                         cfg.get("bundle_rule", "dissimilar")))
                record["ub_bundle"] = ub_b
                log("[A2] bundle bound %.1f -> gap %s" % (ub_b, cert.gap()))
            record["bundles"] = {str(b): {"members": [str(s) for s in bundles[b]], "mass": mass[b],
                                          **{k2: res_b[b].get(k2) for k2 in ("status", "bound", "objective", "gap",
                                                                            "seconds", "build_seconds", "size",
                                                                            "error")}}
                                 for b in res_b}
            timings["bundle_seconds"] = _now() - t

        # ---- 6. audit of the best assembled solution -------------------------
        t = _now()
        var = best["parts"]["var"]
        items = {s: {"x": best["rec"][s]["values"], "policy": best["policy"], "zeta": var,
                     "rho": max(best["rec"][s]["loss"] - var, 0.0)} for s in ids}
        audit = pool.audit_assembled(items)
        timings["audit_seconds"] = _now() - t
        lb_audit, _ = lower_bound([audit[s]["profit_minus_c1"] for s in ids], [audit[s]["loss"] for s in ids],
                                  [probs[s] for s in ids], alpha, theta)
        record["audit"] = {"feasible": all(a["feasible"] for a in audit.values()),
                           "worst_row_violation": max(a["worst_row_violation"] for a in audit.values()),
                           "infeasible_scenarios": [str(s) for s, a in audit.items() if not a["feasible"]][:20],
                           "objective_recomputed": lb_audit,
                           "objective_difference": lb_audit - best_lb(best, probs, alpha, theta)}
        if cfg.get("full_audit"):
            named = {}
            for s in ids:
                names = pool.meta(s)["names"]
                v = np.array(best["rec"][s]["values"], dtype=float)
                named.update({nm: float(v[i]) for i, nm in enumerate(names)})
            for nm, val in best["policy"].items():
                named[nm] = float(val)
            record["named_solution"] = named
        record["best_policy"] = best["policy"]
        record["best_solution"] = {
            **best["parts"],
            "scenario": {str(s): {k2: best["rec"][s].get(k2) for k2 in
                                  ("profit_minus_c1", "loss", "status", "gap", "objective", "bound", "seconds")}
                         for s in ids}}
        record["probabilities"] = {str(s): probs[s] for s in ids}
        record["loss_max"] = loss_max
    finally:
        record["worker_memory"] = pool.close()
        record["pool_startup_seconds"] = pool.startup_seconds
    record["certificate"] = cert.summary()
    record["timings"] = timings
    if best is not None:
        record["best_values"] = {s: best["rec"][s]["values"] for s in ids}
    return record


def make_bundles(ids, probs, plans, size, rule="dissimilar", seed=0):
    """
    Partition the scenarios into groups of ``size`` (every scenario exactly once).

    random     -- seeded shuffle, consecutive chunks;
    similar    -- sort by the first principal component of the scenario plans,
                  consecutive chunks (similar plans together);
    dissimilar -- same ordering, groups take one scenario from each of ``size``
                  equally spaced segments (conflicting plans together).
    """
    ids = list(ids)
    if rule == "random":
        rng = np.random.default_rng(seed)
        order = list(rng.permutation(len(ids)))
        ordered = [ids[i] for i in order]
    else:
        have = [s for s in ids if plans.get(s)]
        names = sorted(plans[have[0]]) if have else []
        X = np.array([[plans[s][nm] for nm in names] if plans.get(s) else [np.nan] * len(names) for s in ids])
        col_mean = np.nanmean(X, axis=0)
        X = np.where(np.isnan(X), col_mean, X) - col_mean
        if X.size and np.abs(X).sum() > 0:
            _, _, vt = np.linalg.svd(X, full_matrices=False)
            score = X @ vt[0]
        else:
            score = np.zeros(len(ids))
        ordered = [ids[i] for i in np.argsort(score)]
    n_groups = math.ceil(len(ordered) / size)
    if rule == "dissimilar":
        groups = [[] for _ in range(n_groups)]
        for i, s in enumerate(ordered):
            groups[i % n_groups].append(s)
    else:
        groups = [ordered[i * size:(i + 1) * size] for i in range(n_groups)]
    return [g for g in groups if g]


def best_lb(best, probs, alpha, theta):
    ids = list(probs)
    lb, _ = lower_bound([best["rec"][s]["profit_minus_c1"] for s in ids], [best["rec"][s]["loss"] for s in ids],
                        [probs[s] for s in ids], alpha, theta)
    return lb
