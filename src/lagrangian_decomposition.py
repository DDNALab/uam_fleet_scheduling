"""
A2-LD: LP-guided Lagrangian scenario decomposition with optimality certification.

Builds on A2 (consensus_algorithm.py), which is kept unchanged.  Diagnosis of
A2 at 50 full-scale scenarios: the scenario-MILP bounds (wait-and-see /
CVaR-dual) relax nonanticipativity completely and stay ~3 % above the
extensive-form LP bound.  A2-LD restores nonanticipativity in the bound
through Lagrangian multipliers computed, without the extensive form, from the
LP relaxation:

1. L-shaped (multi-cut Benders) method on the LP relaxation of the ORIGINAL
   problem over the coupling variables z = (x0, n, b, zeta) (booking protection
   enters the master through the first-stage rows).  Each scenario LP is
   solved with z fixed (persistent continuous copy, hot-started).  The master
   value is a valid upper bound on the LP relaxation, hence on Z*, at every
   iteration (cuts are supergradients of concave LP value functions).
2. Lagrangian multipliers mu_s = g_s - sum_r pi_r g_r, where g_s is the
   supergradient of scenario s's LP value at the LP optimum assembled from the
   master's cut duals.  With LP subproblems these multipliers reproduce the LP
   bound exactly; with the MILP subproblems
        max f_s(x_s, zeta_s, y_s) - mu_s . (x_s, zeta_s),  zeta_s in [0, L_max],
   the bound  sum_s pi_s U_s(mu_s)  is valid for ANY zero-mean mu
   (sum_s pi_s mu_s = 0 makes the tilt vanish on nonanticipative solutions)
   and tightens the LP bound by the scenario-level integrality gap the MILP
   solver closes.
3. Candidate first-stage policies (Stage E): the rounded/repaired LP first
   stage and the consensus of the Lagrangian subproblem plans, each evaluated
   by fixed-policy recourse of EVERY scenario, followed by zeta refinement.

Certificate: LB = best audited feasible objective; UB = min(L-shaped LP bound,
Lagrangian MILP bound).  No extensive form is built.
"""

import contextlib
import io
import math
import time

import numpy as np

try:
    import highspy
except ImportError:  # pragma: no cover
    highspy = None

from scenario_decomposition import (ScenarioModel, ScenarioPool, first_stage_block,
                                    lagrangian_bound, lower_bound)
from consensus_algorithm import Certificate, evaluate_policy, refine_zeta, best_lb
from warm_start import consensus_policy, repair_first_stage


def _now():
    return time.perf_counter()


def _quiet(function, *args, **kwargs):
    with contextlib.redirect_stdout(io.StringIO()):
        return function(*args, **kwargs)


def implied_upper_bounds(block):
    """Finite upper bounds for nonnegative block columns from single-sign '<=' rows."""
    ub = block["ub"].copy()
    for r in range(len(block["row_names"])):
        a, b = block["row_starts"][r], block["row_starts"][r + 1]
        cols, vals, hi = block["row_cols"][a:b], block["row_vals"][a:b], block["row_hi"][r]
        if not np.isfinite(hi) or np.any(vals <= 0) or np.any(block["lb"][cols] < 0):
            continue
        ub[cols] = np.minimum(ub[cols], hi / vals)
    return ub


class LShapedMaster:
    """Multi-cut master  max sum_s pi_s eta_s  s.t. first-stage rows, cuts."""

    def __init__(self, block, ids, probs, loss_max, ub_finite):
        self.block = block
        self.ids = list(ids)
        self.P = block["n_point"]
        self.nb = len(block["names"])
        lb = block["lb"].copy()
        ub = ub_finite.copy()
        lb[self.P - 1], ub[self.P - 1] = 0.0, float(loss_max)   # zeta in [0, L_max] (Lemma 1b)
        self.lb, self.ub = lb, ub
        S = len(self.ids)
        h = highspy.Highs()
        h.setOptionValue("output_flag", False)
        # No 'threads' option here: the master lives in the driver process, and HiGHS
        # refuses a thread count different from the process-wide scheduler's.
        inf = highspy.kHighsInf
        h.addVars(self.nb + S, np.append(lb, -inf * np.ones(S)), np.append(ub, inf * np.ones(S)))
        cost = np.zeros(self.nb + S)
        cost[self.nb:] = -np.array([probs[s] for s in self.ids])
        h.changeColsCost(len(cost), np.arange(len(cost), dtype=np.int32), cost)
        nr = len(block["row_names"])
        if nr:
            h.addRows(nr, block["row_lo"], block["row_hi"], len(block["row_cols"]),
                      block["row_starts"][:-1].astype(np.int32), block["row_cols"].astype(np.int32),
                      block["row_vals"])
        self.h = h
        self.n_base_rows = nr
        self.cut_scenario, self.cut_grad, self.cut_iter = [], [], []
        self.iteration = 0

    def feasible_point(self, target=None):
        """A point satisfying the first-stage rows, closest (L1) to ``target`` in the
        coupling columns, from a small auxiliary LP (eta columns are not used)."""
        aux = highspy.Highs()
        aux.setOptionValue("output_flag", False)
        nb, P = self.nb, self.P
        target = np.zeros(P) if target is None else np.asarray(target[:P], dtype=float)
        inf = highspy.kHighsInf
        # columns: z (nb), d+ (P), d- (P);  z_j - d+_j + d-_j = target_j for j < P
        aux.addVars(nb + 2 * P, np.concatenate([self.lb, np.zeros(2 * P)]),
                    np.concatenate([self.ub, inf * np.ones(2 * P)]))
        cost = np.concatenate([np.zeros(nb), np.ones(2 * P)])
        aux.changeColsCost(len(cost), np.arange(len(cost), dtype=np.int32), cost)
        b = self.block
        if len(b["row_names"]):
            aux.addRows(len(b["row_names"]), b["row_lo"], b["row_hi"], len(b["row_cols"]),
                        b["row_starts"][:-1].astype(np.int32), b["row_cols"].astype(np.int32), b["row_vals"])
        for j in range(P):
            aux.addRow(target[j], target[j], 3, np.array([j, nb + j, nb + P + j], dtype=np.int32),
                       np.array([1.0, -1.0, 1.0]))
        aux.run()
        if aux.getModelStatus() != highspy.HighsModelStatus.kOptimal:
            raise RuntimeError("first-stage rows infeasible: %s" % aux.modelStatusToString(aux.getModelStatus()))
        return np.array(aux.getSolution().col_value[:nb])

    def add_cuts(self, point, values, grads):
        """eta_s <= v_s + g_s . (z - z_k)   for every scenario s."""
        P = self.P
        for i, s in enumerate(self.ids):
            g = np.asarray(grads[s], dtype=float)
            nz = np.nonzero(np.abs(g) > 1e-12)[0]
            idx = np.append(nz, self.nb + i).astype(np.int32)
            val = np.append(-g[nz], 1.0)
            rhs = float(values[s] - g @ point[:P])
            self.h.addRow(-highspy.kHighsInf, rhs, len(idx), idx, val)
            self.cut_scenario.append(s)
            self.cut_grad.append(g)
            self.cut_iter.append(self.iteration)
        self.iteration += 1

    def prune(self, row_dual, min_age):
        """Delete cuts that are inactive (zero dual) and older than ``min_age`` iterations.
        Any subset of valid cuts still gives a valid (possibly weaker) master bound;
        the best bound found so far is kept by the caller."""
        duals = np.abs(row_dual[self.n_base_rows:])
        drop = [k for k in range(len(self.cut_scenario))
                if duals[k] <= 1e-12 and self.iteration - self.cut_iter[k] > min_age]
        last = {}
        for k, s in enumerate(self.cut_scenario):
            last[s] = k
        protect = set(last.values())   # always keep each scenario's newest cut
        drop = [k for k in drop if k not in protect]
        if not drop:
            return 0
        rows = np.array([self.n_base_rows + k for k in drop], dtype=np.int32)
        self.h.deleteRows(len(rows), rows)
        dropped = set(drop)
        keep = [k for k in range(len(self.cut_scenario)) if k not in dropped]
        self.cut_scenario = [self.cut_scenario[k] for k in keep]
        self.cut_grad = [self.cut_grad[k] for k in keep]
        self.cut_iter = [self.cut_iter[k] for k in keep]
        return len(drop)

    def solve(self, center=None, radius=None):
        h = self.h
        if center is not None:
            lo = np.maximum(self.lb[:self.P], center[:self.P] - radius)
            hi = np.minimum(self.ub[:self.P], center[:self.P] + radius)
            h.changeColsBounds(self.P, np.arange(self.P, dtype=np.int32), lo, hi)
        h.run()
        status = h.getModelStatus()
        out = {"status": h.modelStatusToString(status)}
        if status == highspy.HighsModelStatus.kOptimal:
            sol = h.getSolution()
            out["value"] = -h.getInfo().objective_function_value
            out["z"] = np.array(sol.col_value[:self.nb])
            out["row_dual"] = np.array(sol.row_dual)
        if center is not None:
            h.changeColsBounds(self.P, np.arange(self.P, dtype=np.int32), self.lb[:self.P], self.ub[:self.P])
        return out

    def aggregated_gradients(self, row_dual, probs):
        """g_s = sum_k w_k g_k / sum_k w_k over scenario s's cuts (w_k = cut dual weight)."""
        duals = np.abs(row_dual[self.n_base_rows:])
        acc = {s: np.zeros(self.P) for s in self.ids}
        wsum = {s: 0.0 for s in self.ids}
        for k, s in enumerate(self.cut_scenario):
            if duals[k] > 0:
                acc[s] += duals[k] * self.cut_grad[k]
                wsum[s] += duals[k]
        out = {}
        for s in self.ids:
            if wsum[s] > 0:
                out[s] = acc[s] / wsum[s]
            else:  # no active cut (degenerate): use the latest cut of s
                k = max(i for i, t in enumerate(self.cut_scenario) if t == s)
                out[s] = self.cut_grad[k]
        return out, {s: wsum[s] / probs[s] for s in self.ids}


def lshaped_lp(pool, ids, probs, block, loss_max, z0, cfg, log, deadline):
    """L-shaped method on the LP relaxation; returns bound, LP point, multipliers, history."""
    ub_finite = implied_upper_bounds(block)
    if not np.all(np.isfinite(ub_finite[:block["n_point"] - 1])):
        raise RuntimeError("unbounded first-stage column in the L-shaped master")
    master = LShapedMaster(block, ids, probs, loss_max, ub_finite)
    P = block["n_point"]
    span = np.maximum(master.ub[:P] - master.lb[:P], 1.0)
    radius_frac = cfg.get("ls_radius", 0.05)
    use_tr = radius_frac is not None and radius_frac > 0
    tol = cfg.get("ls_tol", 1e-4)
    max_iter = cfg.get("ls_max_iter", 300)
    z = master.feasible_point(z0)     # projection of the start onto the first-stage rows
    best_val, best_z, center = -math.inf, None, None
    ub, history, lp_seconds, master_seconds = math.inf, [], 0.0, 0.0
    full_every = cfg.get("ls_full_every", 5)
    prune_every, prune_age, pruned = cfg.get("ls_prune_every", 10), cfg.get("ls_prune_age", 10), 0
    lp_retries = 0
    t_start = _now()
    for it in range(max_iter):
        t = _now()
        # ls_lp_time: scenario-LP time limit (default 60 s, the solve() default used by every
        # earlier run); raised only where a run documents it (E8 5-minute grid)
        res = pool.run([(s, dict(mode="lp_cut", point=z[:P], time_limit=cfg.get("ls_lp_time", 60.0)))
                        for s in ids])
        lp_seconds += _now() - t
        retries = [s for s in ids if res[s].get("retried_after")]
        if retries:
            lp_retries += len(retries)
            log("[LD] L-shaped it %d: %d scenario LP(s) re-solved from scratch after '%s'"
                % (it, len(retries), res[retries[0]]["retried_after"]))
        bad = [s for s in ids if "value" not in res[s]]
        if bad:
            err = RuntimeError("scenario LP failed at L-shaped iteration %d: %s" % (it, res[bad[0]]["status"]))
            err.point, err.center, err.radius_frac = z.copy(), center, radius_frac
            raise err
        vals = {s: res[s]["value"] for s in ids}
        grads = {s: res[s]["gradient"] for s in ids}
        value = sum(probs[s] * vals[s] for s in ids)
        master.add_cuts(z, vals, grads)
        # trust region: serious step if the true value improved enough
        if value > best_val:
            if center is not None and use_tr and value - best_val >= 0.5 * (pred - best_val):
                radius_frac = min(1.0, 2 * radius_frac)
            best_val, best_z, center = value, z.copy(), z.copy()
        elif use_tr:
            radius_frac = max(1e-4, 0.5 * radius_frac)
        # The unrestricted master (valid bound) is needed only for the stopping
        # test and the multipliers: solve it every ``full_every`` iterations.
        stop = False
        if not use_tr or it % full_every == 0 or _now() > deadline or it == max_iter - 1:
            t = _now()
            full = master.solve()
            master_seconds += _now() - t
            if "value" not in full:
                raise RuntimeError("L-shaped master: %s" % full["status"])
            ub = min(ub, full["value"])
            if prune_every and it and it % prune_every == 0:
                pruned += master.prune(full["row_dual"], prune_age)
            stop = (ub - best_val) / max(1.0, abs(best_val)) <= tol
        gap = (ub - best_val) / max(1.0, abs(best_val))
        history.append({"iteration": it, "time": _now() - t_start, "lp_value": value, "best": best_val,
                        "upper": ub, "gap": gap, "radius": radius_frac if use_tr else None,
                        "cuts": len(master.cut_scenario), "pruned": pruned})
        if it % 10 == 0 or stop:
            log("[LD] L-shaped it %d: LP value %.1f  best %.1f  master bound %.1f  gap %.2e  cuts %d"
                "  (scenario LPs %.0f s, master %.0f s)" % (it, value, best_val, ub, gap, len(master.cut_scenario),
                                                            lp_seconds, master_seconds))
        if stop or _now() > deadline:
            break
        if use_tr:
            t = _now()
            step = master.solve(center, radius_frac * span)
            master_seconds += _now() - t
            if "z" not in step:
                raise RuntimeError("L-shaped trust-region master: %s" % step["status"])
            z, pred = step["z"], step["value"]
        else:
            z, pred = full["z"], full["value"]
    # multipliers at the final (unrestricted) master optimum
    final = master.solve()
    if "value" not in final:
        raise RuntimeError("L-shaped final master: %s" % final["status"])
    ub = min(ub, final["value"])
    g, weight = master.aggregated_gradients(final["row_dual"], probs)
    return {"bound": ub, "master_final_value": final["value"], "lp_value": best_val,
            "z_best": best_z, "z_master": final["z"],
            "gradients": g, "dual_weight_ratio": weight, "iterations": len(history),
            "history": history, "lp_seconds": lp_seconds, "master_seconds": master_seconds,
            "seconds": _now() - t_start,
            "cuts": len(master.cut_scenario), "pruned": pruned, "ub_finite": ub_finite,
            "lp_retries": lp_retries}


def policy_from_point(block, z, model_input, protection_names):
    """Round the fractional first stage to a feasible integer policy (minimum-change repair)."""
    P = block["n_point"]
    target = {}
    for i, nm in enumerate(block["names"][:P - 1]):
        v = float(z[i])
        if not nm.startswith("PlannedDepartures"):
            # repair_first_stage keeps x0 and b as given: round them here (within bounds);
            # n (fractional target) is made integer and feasible by the repair MILP.
            v = float(min(max(np.floor(v + 0.5), block["lb"][i]), block["ub"][i]))
        target[nm] = v
    target.update({nm: 0.0 for nm in protection_names})
    return _quiet(repair_first_stage, model_input, target)


def run_a2ld(model_input, cfg, log=print):
    """
    cfg: workers, t_rec, gap_rec, t_refine, refine_steps, t_lag, gap_lag, ls_radius, ls_tol,
         ls_max_iter, ls_time, budget, target_gap, t0, options, start_policy (optional).
    """
    t0 = cfg.get("t0", _now())
    deadline_total = t0 + cfg.get("budget", 3600.0) - cfg.get("reserve", 30.0)
    timings, record = {}, {"config": {k: v for k, v in cfg.items() if k not in ("t0", "options", "start_policy")}}
    ids = list(model_input["scenarios"])
    probs = {s: float(model_input["scenarios"][s]["probability"]) for s in ids}
    parameters = model_input["parameters"]
    alpha = float(parameters["cvar"]["alpha"])
    theta = float(parameters["cvar"]["weight"])
    cert = Certificate(t0)

    t = _now()
    pool = ScenarioPool(model_input, ids, cfg["workers"], cfg.get("options"))
    timings["model_construction_seconds"] = _now() - t
    timings["model_construction_cpu_seconds"] = sum(pool.build_seconds.values())
    loss_max = max(pool.loss_max.values())
    local = _quiet(ScenarioModel, model_input, ids[0], cfg.get("options"))
    block = first_stage_block(local)
    P = block["n_point"]
    first_names = block["names"][:P - 1]
    record["scenario_model_size"] = {"variables": len(local.names), "rows": len(local.row_names),
                                     "integers": int(local.integer.sum()), "nonzeros": int(len(local.row_cols))}
    record["coupling"] = {"variables": P, "first_stage_rows": len(block["row_names"])}
    del local
    log("[LD] %d scenarios, %d workers, models built in %.1f s; %d coupling variables"
        % (len(ids), cfg["workers"], timings["model_construction_seconds"], P))
    best = None
    candidates = []

    def consider(name, policy):
        nonlocal best
        t = _now()
        lb, parts, rec = evaluate_policy(pool, ids, probs, policy, alpha, theta, cfg["t_rec"], cfg["gap_rec"],
                                         effort=cfg.get("heuristic_effort"))
        sec = _now() - t
        entry = {"name": name, "lb": lb, **parts, "seconds": sec}
        log("[LD] candidate %-22s objective %.1f (VaR %.1f, CVaR %.2f) in %.0f s"
            % (name, lb, parts["var"], parts["cvar"], sec))
        if best is None or lb > best_lb(best, probs, alpha, theta):
            best = {"policy": policy, "rec": rec, "parts": parts, "name": name}
        cert.update(lb=lb, source="policy " + name)
        candidates.append(entry)
        return entry

    try:
        # ---- 1. L-shaped on the LP relaxation ------------------------------
        z0 = np.zeros(len(block["names"]))
        if cfg.get("start_policy"):
            sp = cfg["start_policy"]
            for i, nm in enumerate(first_names):
                z0[i] = float(sp.get(nm, 0.0))
        t = _now()
        ls_deadline = min(deadline_total, t + cfg.get("ls_time", 600.0))
        ls = lshaped_lp(pool, ids, probs, block, loss_max, z0, cfg, log, ls_deadline)
        timings["lshaped_seconds"] = _now() - t
        timings["lshaped_lp_solve_seconds"] = ls["lp_seconds"]
        pool.run([(s, dict(mode="release_lp")) for s in ids])
        cert.update(ub=ls["bound"], source="L-shaped LP relaxation bound")
        log("[LD] LP relaxation bound %.1f after %d iterations (%.0f s)"
            % (ls["bound"], ls["iterations"], timings["lshaped_seconds"]))
        record["lshaped"] = {k: ls[k] for k in ("bound", "lp_value", "iterations", "history", "lp_seconds",
                                                "master_seconds", "seconds", "cuts", "pruned")}
        record["lshaped"]["z_best"] = dict(zip(block["names"][:P], ls["z_best"][:P].tolist()))

        # ---- 2. candidate from the LP first stage --------------------------
        z_lp = ls["z_best"]
        t = _now()
        policy_lp, rep = policy_from_point(block, z_lp, model_input, local_protection(block, P))
        timings["repair_seconds"] = _now() - t
        record["repair_lp"] = rep
        consider("LP-rounded", policy_lp)
        timings["recourse_seconds"] = candidates[-1]["seconds"]

        # data needed to reconstruct the certificate independently
        mu, residual = zero_mean(ls["gradients"], probs, ids)
        box = np.append(ls["ub_finite"][:P - 1], loss_max)
        cdata = {"ids": [str(s) for s in ids], "probabilities": np.array([probs[s] for s in ids]),
                 "coupling_names": list(block["names"][:P]), "box": box,
                 "mu": np.array([mu[s] for s in ids]), "zero_mean_residual": residual,
                 "lshaped_bound": ls["bound"], "lshaped_master_final_value": ls["master_final_value"],
                 "lshaped_best_lp_value": ls["lp_value"]}
        record["certificate_data"] = cdata
        record["lshaped"]["master_final_value"] = ls["master_final_value"]

        def audit_and_finalize(stage):
            """Audit the best assembled solution; LB := its recomputed objective."""
            t = _now()
            var = best["parts"]["var"]
            items = {s: {"x": best["rec"][s]["values"], "policy": best["policy"], "zeta": var,
                         "rho": max(best["rec"][s]["loss"] - var, 0.0)} for s in ids}
            audit = pool.audit_assembled(items)
            timings["audit_seconds"] = timings.get("audit_seconds", 0.0) + _now() - t
            profits = [audit[s]["profit_minus_c1"] for s in ids]
            losses = [audit[s]["loss"] for s in ids]
            lb_audit, parts_a = lower_bound(profits, losses, [probs[s] for s in ids], alpha, theta)
            feasible = all(a["feasible"] for a in audit.values())
            record["audit"] = {"stage": stage, "feasible": feasible,
                               "worst_row_violation": max(a["worst_row_violation"] for a in audit.values()),
                               "infeasible_scenarios": [str(s) for s, a in audit.items() if not a["feasible"]][:20],
                               "objective_recomputed": lb_audit, **{"audited_" + k: v for k, v in parts_a.items()},
                               "objective_difference": lb_audit - best_lb(best, probs, alpha, theta)}
            cdata.update({"audited_profit_minus_c1": np.array(profits), "audited_loss": np.array(losses),
                          "audited_objective": lb_audit})
            status = cert.finalize(lb_audit, feasible)
            log("[LD] audit after %s: feasible %s, objective %.1f -> certificate %s, gap %s"
                % (stage, feasible, lb_audit, status, cert.gap_checked()))
            return status

        def early_stop(stage):
            """Optional rule: stop as soon as the AUDITED certificate meets the target gap."""
            if not cfg.get("early_stop"):
                return False
            gap = cert.gap()
            if gap is None or gap > cfg.get("target_gap", 0.05):
                return False
            status = audit_and_finalize(stage)
            gap = cert.gap_checked()
            if status == "valid" and gap is not None and gap <= cfg.get("target_gap", 0.05):
                record["early_stop"] = {"stage": stage, "time": _now() - t0, "gap": gap}
                log("[LD] early termination after %s: audited gap %.4f" % (stage, gap))
                return True
            return False

        stopped = early_stop("LP-rounded candidate")

        # ---- 3. Lagrangian MILP subproblems with LP multipliers ------------
        plans = {}
        if not stopped:
            t = _now()
            # No MIP start: HiGHS 1.16 can return an invalid dual bound with one.
            tasks = [(s, dict(mode="lagrange", mu=mu[s], zeta_bounds=(0.0, loss_max),
                              time_limit=cfg["t_lag"], gap=cfg["gap_lag"])) for s in ids]
            lag = pool.run(tasks)
            timings["lagrangian_seconds"] = _now() - t
            check = check_subproblem_bounds(lag, ids)
            record["lagrangian_subproblem_check"] = check
            if check["valid"]:
                ub_lag, corr = lagrangian_bound(lag, probs, mu, box)
                record["ub_lagrangian"] = ub_lag
                record["lagrangian_residual_correction"] = corr
                cert.update(ub=ub_lag, source="Lagrangian bound (LP multipliers, MILP subproblems)")
                log("[LD] Lagrangian bound %.1f (correction %.2g; %d exact, %d time-limited) -> gap %s"
                    % (ub_lag, corr, check["exact"], check["time_limited"], cert.gap()))
            else:
                log("[LD] Lagrangian bound REJECTED: %s" % check["issues"][:3])
            record["lagrangian_solves"] = {str(s): {k: lag[s].get(k) for k in
                                                    ("status", "objective", "bound", "gap", "seconds", "nodes")}
                                           for s in ids}
            cdata.update({"lagrangian_subproblem_bound": np.array([_num(lag[s].get("bound")) for s in ids]),
                          "lagrangian_subproblem_objective": np.array([_num(lag[s].get("objective")) for s in ids]),
                          "lagrangian_subproblem_status": [str(lag[s].get("status")) for s in ids],
                          "ub_lagrangian": record.get("ub_lagrangian")})
            plans = {s: lag[s]["first_stage"] for s in ids if lag[s].get("first_stage")}

            if cfg.get("lp_lagrangian"):
                # D_LP(mu): same multipliers, integrality relaxed (validation only).
                t = _now()
                lagl = pool.run([(s, dict(mode="lagrange", mu=mu[s], zeta_bounds=(0.0, loss_max),
                                          time_limit=cfg["t_lag"], gap=cfg["gap_lag"], relax=True)) for s in ids])
                okl = all(lagl[s].get("status") == "Optimal" for s in ids)
                d_lp = lagrangian_bound(lagl, probs, mu, box) if okl else (None, None)
                record["lagrangian_lp"] = {"bound": d_lp[0], "correction": d_lp[1], "all_optimal": okl,
                                           "seconds": _now() - t}
                cdata["lagrangian_lp_subproblem_bound"] = np.array([_num(lagl[s].get("bound")) for s in ids])
                cdata["lagrangian_lp_bound"] = d_lp[0]
            stopped = early_stop("Lagrangian bound")

        # ---- 4. candidate: consensus of the Lagrangian subproblem plans ----
        if not stopped and plans and cfg.get("consensus_candidate", True) \
                and _now() < deadline_total - 2 * cfg["t_rec"]:
            cons = consensus_policy(plans, {s: probs[s] for s in plans}, rule="mean")
            policy_c, rep_c = _quiet(repair_first_stage, model_input,
                                     dict(cons, **{p: 0.0 for p in local_protection(block, P)}))
            record["repair_lagrangian_consensus"] = rep_c
            if policy_c != policy_lp:
                consider("Lagrangian-consensus", policy_c)
        record["candidates"] = candidates
        record["policy_disagreement"] = disagreement(plans, first_names) if plans else None

        # ---- 5. zeta refinement of the best candidate -----------------------
        refinements = []
        t = _now()
        for _ in range(cfg.get("refine_steps", 1) if cfg.get("t_refine") and not stopped else 0):
            if _now() > deadline_total - 2 * cfg["t_refine"]:
                break
            lb2, parts2, rec2, switched = refine_zeta(pool, ids, probs, best["policy"], best["rec"], best["parts"],
                                                      alpha, theta, cfg["t_refine"], cfg["gap_rec"],
                                                      effort=cfg.get("heuristic_effort"))
            refinements.append({"lb": lb2, "var": parts2["var"], "cvar": parts2["cvar"], "switched": switched})
            log("[LD] zeta refinement: %.1f (%d scenarios changed)" % (lb2, switched))
            if lb2 > best_lb(best, probs, alpha, theta):
                best = dict(best, rec=rec2, parts=parts2)
            cert.update(lb=lb2, source="zeta refinement")
            if switched == 0:
                break
        timings["zeta_refinement_seconds"] = _now() - t
        record["zeta_refinement"] = refinements

        # ---- 6. audit; the audited objective is the final lower bound ---------
        if not stopped:
            audit_and_finalize("complete algorithm")
        record["best_policy"] = best["policy"]
        record["best_policy_source"] = best["name"]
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


def local_protection(block, P):
    return block["names"][P:]


def _num(v):
    return float(v) if v is not None else math.nan


def check_subproblem_bounds(results, ids, tol=1e-6):
    """
    Safeguard for the Lagrangian bound: every subproblem must return a finite
    dual bound, and that bound (maximization) may not lie below the subproblem's
    own incumbent.  Exact optima (status Optimal) are distinguished from
    time-limited solves, whose dual bound is valid but not tight.
    """
    issues, exact, limited = [], 0, 0
    for s in ids:
        r = results[s]
        b, o = r.get("bound"), r.get("objective")
        if r.get("error") or b is None or not math.isfinite(b):
            issues.append((str(s), "no finite dual bound: %s" % (r.get("error") or r.get("status"))))
            continue
        if o is not None and b < o - tol * max(1.0, abs(o)):
            issues.append((str(s), "dual bound %.6g below incumbent %.6g" % (b, o)))
        if r.get("status") == "Optimal":
            exact += 1
        else:
            limited += 1
    return {"valid": not issues, "issues": issues, "exact": exact, "time_limited": limited}


def zero_mean(gradients, probs, ids):
    g = np.array([gradients[s] for s in ids], dtype=float)
    p = np.array([probs[s] for s in ids], dtype=float)
    mu = g - p @ g
    return {s: mu[i] for i, s in enumerate(ids)}, float(np.abs(p @ mu).max())


def disagreement(plans, names):
    """Spread of scenario-level first-stage plans: per-variable std and share of variables that differ."""
    X = np.array([[plans[s][nm] for nm in names] for s in plans], dtype=float)
    std = X.std(axis=0)
    return {"plans": len(plans), "mean_std": float(std.mean()), "max_std": float(std.max()),
            "share_variables_disagreeing": float(np.mean(X.max(axis=0) != X.min(axis=0))),
            "x0_values": sorted(set(X[:, 0].tolist()))}
