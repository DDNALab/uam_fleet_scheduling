"""
Scenario decomposition of the aggregated two-stage CVaR model (algorithm A2).

Every scenario s of the original problem has the one-scenario model

    f_s(x, zeta, y_s) = P_s(y_s) - C1(x) - theta * zeta - theta/(1-alpha) * rho_s,
    rho_s >= L_s - zeta,  rho_s >= 0,  first-stage rows on x,  scenario rows on y_s,

and the original objective is  sum_s pi_s f_s(x, zeta, y_s)  with x and zeta
shared by all scenarios.  This module keeps one HiGHS model per scenario in a
persistent worker process and solves it in the modes the algorithm needs:

* ``ws``        -- own copy of x and zeta (wait-and-see / independent relaxation);
* ``recourse``  -- x fixed to a common policy (zeta free or fixed);
* ``lp_duals``  -- LP relaxation with x and zeta fixed, returning the reduced
                   costs of the fixed columns (supergradients of the LP value);
* ``lagrange``  -- own copy of x and zeta with the linear tilt  - mu_s . (x, zeta)
                   and zeta restricted to [0, L_max] (Lagrangian subproblem).

All modes start from the same base model; costs, bounds and integrality are
restored after every solve, so a scenario model is built exactly once.
Sense convention: values returned here are in the MAXIMIZATION sense of the
original model (objective, and upper bound = dual bound of the maximization).
"""

import time

import numpy as np
import pulp

try:
    import highspy
except ImportError:  # pragma: no cover
    highspy = None

from aggregated_model import add_constraints_and_objective, build_aggregated_model


def _subset_single(model_input, sid):
    single = dict(model_input)
    scenario = dict(model_input["scenarios"][sid])
    scenario["probability"] = 1.0
    single["scenarios"] = {sid: scenario}
    return single


def first_stage_names(data):
    variables = data["variables"]
    return ([variables["x0"].name]
            + [v.name for v in variables["n"].values()]
            + [v.name for v in variables["b"].values()])


def protection_names(data):
    return [v.name for v in data["variables"]["protection"].values()]


class ScenarioModel:
    """One scenario's model as a persistent HiGHS instance."""

    def __init__(self, model_input, sid, options=None):
        started = time.perf_counter()
        self.sid = sid
        data = build_aggregated_model(_subset_single(model_input, sid), options=options)
        model = add_constraints_and_objective(data)
        parameters = data["parameters"]
        self.alpha = float(parameters["cvar"]["alpha"])
        self.theta = float(parameters["cvar"]["weight"])
        omega_b = float(parameters["cvar"]["weight_booked"])
        omega_o = float(parameters["cvar"]["weight_ondemand"])
        scen = data["structure"]["scenarios"][sid]
        # Largest possible service loss (every passenger unserved).
        self.loss_max = omega_b * sum(scen["booked"].values()) + omega_o * sum(scen["ondemand"].values())

        variables = model.variables()
        self.names = [v.name for v in variables]
        self.index = {name: i for i, name in enumerate(self.names)}
        n = len(variables)
        inf = highspy.kHighsInf
        self.lb = np.array([-inf if v.lowBound is None else float(v.lowBound) for v in variables])
        self.ub = np.array([inf if v.upBound is None else float(v.upBound) for v in variables])
        self.cost_max = np.zeros(n)
        for v, c in model.objective.items():
            self.cost_max[self.index[v.name]] = float(c)
        self.offset_max = float(model.objective.constant)
        self.integer = np.array([v.cat == pulp.LpInteger for v in variables])

        starts, cols, vals, rlo, rhi, rnames = [0], [], [], [], [], []
        for cname, constraint in model.constraints.items():
            for v, a in constraint.items():
                if a:
                    cols.append(self.index[v.name])
                    vals.append(float(a))
            starts.append(len(cols))
            lo, hi = constraint.getLb(), constraint.getUb()
            rlo.append(-inf if lo is None else float(lo))
            rhi.append(inf if hi is None else float(hi))
            rnames.append(cname)
        self.row_names = rnames
        self.row_lo = np.array(rlo)
        self.row_hi = np.array(rhi)
        self.row_starts = np.array(starts, dtype=np.int64)
        self.row_cols = np.array(cols, dtype=np.int64)
        self.row_vals = np.array(vals)

        self.first_stage = first_stage_names(data)
        self.first_cols = np.array([self.index[nm] for nm in self.first_stage], dtype=np.int64)
        self.protection = protection_names(data)
        self.zeta_col = self.index[data["zeta"].name]
        self.rho_col = self.index[data["variables"]["rho"][sid].name]
        self.loss_col = self.index[data["variables"]["loss"][sid].name]
        # service statistics (reporting only)
        self.unserved_booked_cols = np.array(
            [self.index[v.name] for v in data["variables"]["unserved_booked"][sid].values() if v.name in self.index],
            dtype=np.int64)
        self.unserved_ondemand_cols = np.array(
            [self.index[v.name] for v in data["variables"]["unserved_ondemand"][sid].values() if v.name in self.index],
            dtype=np.int64)
        self.booked_total = float(sum(scen["booked"].values()))
        self.ondemand_total = float(sum(scen["ondemand"].values()))
        self._report_spec = _report_spec(data, sid, self.index)

        h = highspy.Highs()
        h.setOptionValue("output_flag", False)
        h.setOptionValue("threads", 1)
        h.addVars(n, self.lb, self.ub)
        all_cols = np.arange(n, dtype=np.int32)
        h.changeColsCost(n, all_cols, -self.cost_max)
        int_type = np.array([1 if b else 0 for b in self.integer], dtype=np.uint8)
        h.changeColsIntegrality(n, all_cols, int_type)
        h.addRows(len(rlo), self.row_lo, self.row_hi, len(cols),
                  self.row_starts[:-1].astype(np.int32), self.row_cols.astype(np.int32), self.row_vals)
        h.changeObjectiveOffset(-self.offset_max)
        self.h = h
        self.build_seconds = time.perf_counter() - started

    # ------------------------------------------------------------------
    def objective_parts(self, values):
        """(f_s, profit_s - C1, loss_s, zeta, rho) of a column vector (max sense)."""
        f = float(self.cost_max @ values + self.offset_max)
        zeta, rho = float(values[self.zeta_col]), float(values[self.rho_col])
        theta_p = self.theta / (1.0 - self.alpha)
        return f, f + self.theta * zeta + theta_p * rho, float(values[self.loss_col]), zeta, rho

    def assemble(self, x, policy, zeta, rho):
        """Column vector with the common first stage, protection, zeta and rho written in."""
        v = np.array(x, dtype=float)
        for name in self.first_stage + self.protection:
            v[self.index[name]] = float(policy[name])
        v[self.zeta_col] = float(zeta)
        v[self.rho_col] = float(rho)
        return v

    def audit(self, values, tolerance=1e-6):
        """Bounds, integrality and every row of this scenario model at ``values``."""
        values = np.asarray(values, dtype=float)
        bound_viol = int(np.sum(values < self.lb - tolerance) + np.sum(values > self.ub + tolerance))
        frac = np.abs(values - np.round(values))
        int_viol = int(np.sum(frac[self.integer] > tolerance))
        products = self.row_vals * values[self.row_cols]
        activity = np.add.reduceat(products, self.row_starts[:-1]) if len(products) else np.zeros(0)
        empty = self.row_starts[:-1] == self.row_starts[1:]
        activity[empty] = 0.0
        lo_viol = np.maximum(self.row_lo - activity, 0.0)
        hi_viol = np.maximum(activity - self.row_hi, 0.0)
        viol = np.maximum(lo_viol, hi_viol)
        scale = tolerance * np.maximum(1.0, np.maximum(np.abs(np.where(np.isfinite(self.row_lo), self.row_lo, 0)),
                                                       np.abs(np.where(np.isfinite(self.row_hi), self.row_hi, 0))))
        bad = viol > scale
        families = {}
        for i in np.nonzero(bad)[0][:1000]:
            fam = self.row_names[i].split("_")[0]
            families[fam] = families.get(fam, 0) + 1
        return {"bound_violations": bound_viol, "integrality_violations": int_viol,
                "row_violations": int(bad.sum()), "row_violation_families": families,
                "worst_row_violation": float(viol.max()) if len(viol) else 0.0,
                "feasible": bound_viol == 0 and int_viol == 0 and not bad.any()}

    # ------------------------------------------------------------------
    def lp_cut(self, point, time_limit=600.0):
        """
        LP relaxation value of this scenario at a fixed (x, zeta) and its
        supergradient, for the L-shaped (Benders) bound on the LP relaxation:

            V_s(x, zeta) = max { f_s : first-stage columns = x, zeta fixed,
                                       integrality relaxed }   (concave in (x, zeta)).

        ``point`` is an array over (first_cols..., zeta).  A separate continuous
        copy of the model is kept so that consecutive calls hot-start the dual
        simplex from the previous basis (only bounds of fixed columns change).
        Booking protection stays free here: it appears only in first-stage rows,
        which the master problem imposes as well.
        """
        if getattr(self, "h_lp", None) is None:
            h_lp = highspy.Highs()
            h_lp.setOptionValue("output_flag", False)
            h_lp.setOptionValue("threads", 1)
            h_lp.passModel(self.h.getModel())
            n = len(self.names)
            h_lp.changeColsIntegrality(n, np.arange(n, dtype=np.int32), np.zeros(n, dtype=np.uint8))
            # Free the rows that involve only first-stage columns (x, zeta, booking
            # protection).  The L-shaped master imposes them; protection enters no
            # other row, so V_s is unchanged on X^LP.  Keeping them here would make
            # the LP infeasible when the master's point violates such a row within
            # the master's own feasibility tolerance (seen at 200 scenarios).
            fs_cols = set(int(c) for c in self.first_cols) | {int(self.zeta_col)} | \
                {int(self.index[nm]) for nm in self.protection}
            fs_rows = [r for r in range(len(self.row_names))
                       if self.row_starts[r + 1] > self.row_starts[r]
                       and all(int(c) in fs_cols for c in self.row_cols[self.row_starts[r]:self.row_starts[r + 1]])]
            if fs_rows:
                k = len(fs_rows)
                h_lp.changeRowsBounds(k, np.array(fs_rows, dtype=np.int32),
                                      np.full(k, -highspy.kHighsInf), np.full(k, highspy.kHighsInf))
            self.lp_free_rows = len(fs_rows)
            self.h_lp = h_lp
            self.lp_cols = np.append(self.first_cols, self.zeta_col).astype(np.int32)
        h = self.h_lp
        point = np.asarray(point, dtype=float)
        h.setOptionValue("time_limit", float(time_limit))
        h.changeColsBounds(len(point), self.lp_cols, point, point)
        t0 = time.perf_counter()
        h.run()
        retried = False
        if h.getModelStatus() != highspy.HighsModelStatus.kOptimal:
            # The hot-started dual simplex can wrongly report infeasibility after
            # large bound changes; re-solve once from scratch before giving up.
            first_status = h.modelStatusToString(h.getModelStatus())
            h.clearSolver()
            h.run()
            retried = first_status
        seconds = time.perf_counter() - t0
        status = h.modelStatusToString(h.getModelStatus())
        info = h.getInfo()
        out = {"sid": self.sid, "mode": "lp_cut", "status": status, "seconds": seconds,
               "iterations": int(info.simplex_iteration_count), "retried_after": retried}
        if h.getModelStatus() == highspy.HighsModelStatus.kOptimal:
            sol = h.getSolution()
            out["value"] = -info.objective_function_value
            # d(max value)/d(fixed column) = -(reduced cost of the min problem)
            out["gradient"] = (-np.asarray(sol.col_dual)[self.lp_cols]).tolist()
        return out

    def release_lp(self):
        self.h_lp = None
        return {"sid": self.sid, "mode": "release_lp"}

    def report(self, values):
        """Operational decomposition of one scenario solution (reporting only)."""
        return scenario_report(self._report_spec, np.asarray(values, dtype=float))

    def solve(self, mode, policy=None, zeta=None, mu=None, zeta_bounds=None, lam=None,
              time_limit=60.0, gap=1e-4, start=None, return_values=False, log_path=None, point=None,
              relax=False, heuristic_effort=None, detail=False):
        """
        Solve in one of the modes described in the module docstring.

        policy : {name: value} of x0, n, b (fixed in ``recourse``/``lp_duals``).
        zeta   : fixed VaR threshold (``lp_duals``; optional in ``recourse``).
        mu     : array over (first_stage..., zeta) -- Lagrangian tilt (``lagrange``).
        zeta_bounds : (lo, hi) for zeta in ``lagrange``/``ws`` (default free in ws).
        start  : column vector passed to HiGHS as a MIP start (``setSolution``).
        point  : (x..., zeta) for ``lp_cut``.
        """
        if mode == "lp_cut":
            return self.lp_cut(point, time_limit)
        if mode == "release_lp":
            return self.release_lp()
        h = self.h
        n = len(self.names)
        changed_bounds, changed_cost, relaxed = [], False, False
        changed_penalty = False
        if log_path is not None:
            h.setOptionValue("output_flag", True)
            h.setOptionValue("log_to_console", False)
            h.setOptionValue("log_file", str(log_path))
        try:
            if mode in ("recourse", "lp_duals"):
                vals = np.array([float(policy[nm]) for nm in self.first_stage])
                h.changeColsBounds(len(vals), self.first_cols.astype(np.int32), vals, vals)
                changed_bounds.append(self.first_cols)
            if lam is not None:
                # Loss-penalized scenario problem  max P_s - C1 - lam * L_s:
                # zeta fixed at 0 and rho (>= L_s) priced at lam.
                zeta = 0.0
                h.changeColCost(self.rho_col, float(lam))
                h.changeColCost(self.zeta_col, 0.0)
                changed_penalty = True
            if zeta is not None:
                h.changeColBounds(self.zeta_col, float(zeta), float(zeta))
                changed_bounds.append(np.array([self.zeta_col]))
            elif zeta_bounds is not None:
                h.changeColBounds(self.zeta_col, float(zeta_bounds[0]), float(zeta_bounds[1]))
                changed_bounds.append(np.array([self.zeta_col]))
            if mu is not None:
                cols = np.append(self.first_cols, self.zeta_col).astype(np.int32)
                h.changeColsCost(len(cols), cols, -self.cost_max[cols] + np.asarray(mu, dtype=float))
                changed_cost = True
            if mode == "lp_duals" or relax:
                h.changeColsIntegrality(n, np.arange(n, dtype=np.int32), np.zeros(n, dtype=np.uint8))
                relaxed = True

            h.setOptionValue("time_limit", float(time_limit))
            h.setOptionValue("mip_rel_gap", float(gap))
            if heuristic_effort is not None:   # reset to the HiGHS default in 'finally'
                h.setOptionValue("mip_heuristic_effort", float(heuristic_effort))
            # MIP starts only where the dual bound is NOT used for certification.
            # HiGHS 1.16 can map a user solution into the presolved space with a
            # wrong objective ("feasible in the reduced space" with a different
            # value), prune against it and report a truncated -- invalid -- dual
            # bound.  Primal values are always recomputed from the columns and
            # audited, so starts stay allowed for recourse (fixed-policy) solves.
            if start is not None and mode != "recourse":
                start = None
            if start is not None and mode != "lp_duals":
                # Make zeta/rho of the start consistent with this solve's zeta.
                start = np.array(start, dtype=float)
                loss = start[self.loss_col]
                z = float(zeta) if zeta is not None else loss
                start[self.zeta_col] = z
                start[self.rho_col] = max(loss - z, 0.0)
                sol = highspy.HighsSolution()
                sol.col_value = list(start)
                sol.value_valid = True
                h.setSolution(sol)
            t0 = time.perf_counter()
            h.run()
            seconds = time.perf_counter() - t0

            status = h.modelStatusToString(h.getModelStatus())
            info = h.getInfo()
            has_primal = info.primal_solution_status == 2
            out = {"sid": self.sid, "mode": mode, "status": status, "seconds": seconds,
                   "has_solution": bool(has_primal)}
            if relaxed:
                sol = h.getSolution()
                x = np.array(sol.col_value)
                rc = np.array(sol.col_dual)
                cols = np.append(self.first_cols, self.zeta_col)
                out["objective"] = -info.objective_function_value
                out["bound"] = out["objective"] if status == "Optimal" else None
                out["gap"] = 0.0
                # d(max value)/d(fixed value) = -(min-sense reduced cost)
                out["supergradient"] = (-rc[cols]).tolist()
                out["lp_values_first"] = x[cols].tolist()
            else:
                out["objective"] = -info.objective_function_value if has_primal else None
                out["bound"] = -info.mip_dual_bound
                out["gap"] = info.mip_gap
                out["nodes"] = int(info.mip_node_count)
                if has_primal:
                    x = np.array(h.getSolution().col_value)
                    f, profit, loss, zeta_v, rho_v = self.objective_parts(x)
                    out.update({"f": f, "profit_minus_c1": profit, "loss": loss,
                                "zeta": zeta_v, "rho": rho_v,
                                "unserved_booked": float(x[self.unserved_booked_cols].sum()),
                                "unserved_ondemand": float(x[self.unserved_ondemand_cols].sum()),
                                "booked_total": self.booked_total, "ondemand_total": self.ondemand_total,
                                "first_stage": {nm: float(round(x[i])) for nm, i in
                                                zip(self.first_stage, self.first_cols)},
                                "protection": {nm: float(x[self.index[nm]]) for nm in self.protection}})
                    if detail:
                        out["report"] = self.report(x)
                    if return_values:
                        out["values"] = x
            return out
        finally:
            if heuristic_effort is not None:
                h.setOptionValue("mip_heuristic_effort", 0.05)
            if changed_penalty:
                h.changeColCost(self.rho_col, -self.cost_max[self.rho_col])
                h.changeColCost(self.zeta_col, -self.cost_max[self.zeta_col])
            if log_path is not None:
                h.setOptionValue("output_flag", False)
                h.setOptionValue("log_file", "")
            if relaxed:
                h.changeColsIntegrality(n, np.arange(n, dtype=np.int32), self.integer.astype(np.uint8))
            if changed_cost:
                cols = np.append(self.first_cols, self.zeta_col).astype(np.int32)
                h.changeColsCost(len(cols), cols, -self.cost_max[cols])
            for cols in changed_bounds:
                h.changeColsBounds(len(cols), cols.astype(np.int32), self.lb[cols], self.ub[cols])
            h.clearSolver()


def _report_spec(data, sid, index):
    """Column indices and coefficients needed by :func:`scenario_report`."""
    from economics import charging_cost_per_kwh

    v = data["variables"]
    p = data["parameters"]
    periods = [int(t) for t in data["periods"]]
    L = len(periods)
    dests = list(data["destinations"])
    costs = p["costs"]
    fare = p["destination_fares"]
    fcost = p["destination_flight_cost"]
    los = int(p["los_periods"])
    scen = data["structure"]["scenarios"][sid]

    def cols(items):
        return np.array([index[var.name] for var in items], dtype=np.int64)

    def per_period(dct, key=lambda k: k):
        c, t = [], []
        for k, var in dct.items():
            c.append(index[var.name])
            t.append(int(key(k)) - 1)
        return np.array(c, dtype=np.int64), np.array(t, dtype=np.int64)

    spec = {"L": L, "los": los, "dests": dests,
            "x0": index[v["x0"].name],
            "n": per_period(v["n"], key=lambda k: k[1]),
            "b": per_period(v["b"]),
            "A0": index[v["deployed_initial"][sid].name],
            "D": per_period(v["departure_totals"][sid]),
            "C": per_period(v["completions"][sid]),
            "E": per_period(v["emergency_capacity"][sid]),
            "add": per_period(v["added_departures"][sid], key=lambda k: k[1]),
            "can": per_period(v["cancelled_departures"][sid], key=lambda k: k[1]),
            "costs": {k: float(c) for k, c in costs.items()},
            "fleet_cost": float(p["initial_aircraft_cost"]),
            "pen_b": float(p["unserved_booked"]), "pen_o": float(p["unserved_ondemand"])}
    fl = v["flights"][sid]
    spec["flights"] = (cols(fl.values()), np.array([fcost[d] for (d, k) in fl], dtype=float))
    # charging: duration-start occupancy and group energy cost
    ds = v["duration_start"][sid]
    spec["ds"] = (cols(ds.values()), np.array([t for (h, t) in ds], dtype=np.int64),
                  np.array([h for (h, t) in ds], dtype=np.int64))
    gc = v["group_charge"][sid]
    groups = v["groups"][sid]
    spec["gc"] = (cols(gc.values()), np.array([groups[key]["energy"] for (key, t) in gc], dtype=float),
                  np.array([charging_cost_per_kwh(t, p) for (key, t) in gc], dtype=float))
    for cls, var_key in (("B", "booked_passengers"), ("O", "ondemand_passengers")):
        fv = v[var_key][sid]
        keys = list(fv)
        spec["flow" + cls] = (cols(fv.values()), np.array([k[0] for k in keys], dtype=np.int64),
                              np.array([k[2] for k in keys], dtype=np.int64),
                              np.array([fare[k[1]] for k in keys], dtype=float))
    for cls, var_key in (("B", "unserved_booked"), ("O", "unserved_ondemand")):
        uv = v[var_key][sid]
        spec["un" + cls] = (cols(uv.values()), np.array([k[0] for k in uv], dtype=np.int64))
    req_b = np.zeros(L)
    for (r, d), c in scen["booked"].items():
        req_b[int(r) - 1] += c
    req_o = np.zeros(L)
    for (r, d), c in scen["ondemand"].items():
        req_o[int(r) - 1] += c
    arr = np.zeros(L)
    dur_arr = {}
    for g in groups.values():
        arr[int(g["arrival"]) - 1] += g["N"]
        dur_arr[int(g["duration"])] = dur_arr.get(int(g["duration"]), 0) + int(g["N"])
    spec.update(req_b=req_b, req_o=req_o, arrivals=arr, duration_mix=dur_arr,
                energy_arrived=float(sum(g["energy"] * g["N"] for g in groups.values())))
    return spec


def scenario_report(spec, x):
    """
    Operational decomposition of one scenario solution: objective components
    (they reconcile with the scenario objective P_s - C1), per-period profiles
    (departures, charge starts/completions, charger occupancy, emergency units,
    adjustments, arrivals, served and unserved passengers by class) and the
    waiting-time distribution of served passengers in periods (k - r).
    """
    L = spec["L"]

    def prof(key):
        c, t = spec[key]
        out = np.zeros(L)
        np.add.at(out, t, x[c])
        return out

    D, C, E = prof("D"), prof("C"), prof("E")
    add, can = prof("add"), prof("can")
    b, n = prof("b"), prof("n")
    c_ds, t_ds, h_ds = spec["ds"]
    w = x[c_ds]
    starts = np.zeros(L)
    np.add.at(starts, t_ds - 1, w)
    occ = np.zeros(L)
    for val, t, h in zip(w, t_ds, h_ds):
        if val > 1e-9:
            occ[t - 1:t - 1 + h] += val
    c_gc, energy, price = spec["gc"]
    chi = x[c_gc]
    costs = spec["costs"]
    out = {}
    served, wait, rev = {}, {}, {}
    for cls in ("B", "O"):
        c, r, k, fare = spec["flow" + cls]
        y = x[c]
        rev[cls] = float(fare @ y)
        prof_k = np.zeros(L)
        np.add.at(prof_k, k - 1, y)
        served[cls] = prof_k
        hist = np.zeros(spec["los"] + 1)
        np.add.at(hist, np.clip(k - r, 0, spec["los"]), y)
        wait[cls] = hist
        cu, ru = spec["un" + cls]
        un = np.zeros(L)
        np.add.at(un, ru - 1, x[cu])
        out["unserved_" + cls + "_by_request"] = un
    fc, fcost = spec["flights"]
    comp = {
        "revenue_booked": rev["B"], "revenue_ondemand": rev["O"],
        "charging_cost": float(energy @ (chi * price)),
        "operating_cost": float(fcost @ x[fc]),
        "emergency_cost": costs["emergency_capacity"] * float(E.sum()),
        "added_cost": costs["added_departure"] * float(add.sum()),
        "cancelled_cost": costs["cancelled_departure"] * float(can.sum()),
        "penalty_booked": spec["pen_b"] * float(out["unserved_B_by_request"].sum()),
        "penalty_ondemand": spec["pen_o"] * float(out["unserved_O_by_request"].sum()),
        "fleet_cost": spec["fleet_cost"] * float(x[spec["x0"]]),
        "reservation_cost": costs["charging_reservation"] * float(b.sum()),
        "commitment_cost": costs["commitment"] * float(n.sum()),
    }
    comp["net_profit"] = (comp["revenue_booked"] + comp["revenue_ondemand"] - comp["charging_cost"]
                          - comp["operating_cost"] - comp["emergency_cost"] - comp["added_cost"]
                          - comp["cancelled_cost"] - comp["penalty_booked"] - comp["penalty_ondemand"]
                          - comp["fleet_cost"] - comp["reservation_cost"] - comp["commitment_cost"])
    scal = {"x0": float(x[spec["x0"]]), "deployed_initial": float(x[spec["A0"]]),
            "planned_departures": float(n.sum()), "reserved_charger_periods": float(b.sum()),
            "departures": float(D.sum()), "added": float(add.sum()), "cancelled": float(can.sum()),
            "emergency_charger_periods": float(E.sum()), "charges": float(starts.sum()),
            "charged_energy_kwh": float(energy @ chi), "arrivals": float(spec["arrivals"].sum()),
            "booked_requests": float(spec["req_b"].sum()), "ondemand_requests": float(spec["req_o"].sum()),
            "served_booked": float(served["B"].sum()), "served_ondemand": float(served["O"].sum()),
            "unserved_booked": float(out["unserved_B_by_request"].sum()),
            "unserved_ondemand": float(out["unserved_O_by_request"].sum()),
            "duration_mix": {str(h): c for h, c in sorted(spec["duration_mix"].items())}}
    prof_out = {"departures": D, "completions": C, "charge_starts": starts, "occupancy": occ,
                "emergency": E, "reserved": b, "planned": n, "added": add, "cancelled": can,
                "arrivals": spec["arrivals"], "booked_requests": spec["req_b"],
                "ondemand_requests": spec["req_o"], "served_booked": served["B"],
                "served_ondemand": served["O"], "unserved_booked": out["unserved_B_by_request"],
                "unserved_ondemand": out["unserved_O_by_request"]}
    rnd = lambda a: [round(float(v), 4) for v in a]
    return {"components": comp, "scalars": scal,
            "profiles": {k: rnd(v) for k, v in prof_out.items()},
            "wait_booked": rnd(wait["B"]), "wait_ondemand": rnd(wait["O"])}


def first_stage_block(model):
    """
    The first-stage part of a scenario model, for the L-shaped master:
    columns (x0, n, b, zeta, booking protection) and every row that involves
    only those columns.  Returns a dict with names, bounds, integrality, the
    rows in local column indices (CSR), and n_point = number of leading
    columns (x..., zeta) whose values are passed to the scenario LPs.
    """
    point_cols = list(model.first_cols) + [model.zeta_col]
    prot_cols = [model.index[nm] for nm in model.protection]
    cols = point_cols + prot_cols
    local = {c: i for i, c in enumerate(cols)}
    starts, idx, vals, lo, hi, names = [0], [], [], [], [], []
    for r in range(len(model.row_names)):
        a, b = model.row_starts[r], model.row_starts[r + 1]
        rc = model.row_cols[a:b]
        if b > a and all(int(c) in local for c in rc):
            idx.extend(local[int(c)] for c in rc)
            vals.extend(model.row_vals[a:b])
            starts.append(len(idx))
            lo.append(model.row_lo[r])
            hi.append(model.row_hi[r])
            names.append(model.row_names[r])
    return {"names": [model.names[c] for c in cols], "n_point": len(point_cols),
            "lb": model.lb[cols].copy(), "ub": model.ub[cols].copy(), "integer": model.integer[cols].copy(),
            "row_starts": np.array(starts, dtype=np.int64), "row_cols": np.array(idx, dtype=np.int64),
            "row_vals": np.array(vals, dtype=float), "row_lo": np.array(lo), "row_hi": np.array(hi),
            "row_names": names}


class BundleModel:
    """
    Bundle problem for a group b of scenarios with fixed loss penalties lam_s:

        V_b(lam) = max  sum_{s in b} (pi_s / P_b) * (P_s - C1 - lam_s L_s)

    with ONE first stage shared by the bundle (nonanticipativity inside b).
    Built from the original model of the bundle's scenarios (conditional
    probabilities) with zeta fixed at 0 and rho_s priced at (pi_s/P_b) lam_s.
    """

    def __init__(self, model_input, sids, probabilities, lam, options=None):
        started = time.perf_counter()
        sub = dict(model_input)
        total = sum(probabilities[s] for s in sids)
        sub["scenarios"] = {}
        for s in sids:
            scen = dict(model_input["scenarios"][s])
            scen["probability"] = probabilities[s] / total
            sub["scenarios"][s] = scen
        data = build_aggregated_model(sub, options=options)
        model = add_constraints_and_objective(data)
        variables = model.variables()
        self.names = [v.name for v in variables]
        index = {name: i for i, name in enumerate(self.names)}
        self.index = index
        n = len(variables)
        inf = highspy.kHighsInf
        lb = np.array([-inf if v.lowBound is None else float(v.lowBound) for v in variables])
        ub = np.array([inf if v.upBound is None else float(v.upBound) for v in variables])
        cost_max = np.zeros(n)
        for v, c in model.objective.items():
            cost_max[index[v.name]] = float(c)
        zeta_col = index[data["zeta"].name]
        lb[zeta_col] = ub[zeta_col] = 0.0
        cost_max[zeta_col] = 0.0
        for s in sids:
            cost_max[index[data["variables"]["rho"][s].name]] = -(probabilities[s] / total) * float(lam[s])
        self.zeta_col = zeta_col
        self.rho_cols = {s: index[data["variables"]["rho"][s].name] for s in sids}
        self.loss_cols = {s: index[data["variables"]["loss"][s].name] for s in sids}
        self.first_stage = first_stage_names(data)
        self.cost_max = cost_max
        self.offset_max = float(model.objective.constant)
        integer = np.array([v.cat == pulp.LpInteger for v in variables])
        starts, cols, vals, rlo, rhi = [0], [], [], [], []
        for _, constraint in model.constraints.items():
            for v, a in constraint.items():
                if a:
                    cols.append(index[v.name])
                    vals.append(float(a))
            starts.append(len(cols))
            lo, hi = constraint.getLb(), constraint.getUb()
            rlo.append(-inf if lo is None else float(lo))
            rhi.append(inf if hi is None else float(hi))
        h = highspy.Highs()
        h.setOptionValue("output_flag", False)
        h.setOptionValue("threads", 1)
        h.addVars(n, lb, ub)
        all_cols = np.arange(n, dtype=np.int32)
        h.changeColsCost(n, all_cols, -cost_max)
        h.changeColsIntegrality(n, all_cols, integer.astype(np.uint8))
        h.addRows(len(rlo), np.array(rlo), np.array(rhi), len(cols), np.array(starts[:-1], dtype=np.int32),
                  np.array(cols, dtype=np.int32), np.array(vals))
        h.changeObjectiveOffset(-self.offset_max)
        self.h = h
        self.size = {"variables": n, "rows": len(rlo), "integers": int(integer.sum()), "nonzeros": len(cols)}
        self.build_seconds = time.perf_counter() - started

    def solve(self, time_limit, gap, start_named=None):
        h = self.h
        h.setOptionValue("time_limit", float(time_limit))
        h.setOptionValue("mip_rel_gap", float(gap))
        # The bundle bound is used for certification: no MIP start (see the
        # note in ScenarioModel.solve on HiGHS 1.16 start handling).
        start_named = None
        if start_named is not None:
            x = np.zeros(len(self.names))
            missing = 0
            for i, name in enumerate(self.names):
                value = start_named.get(name)
                if value is None:
                    missing += 1
                else:
                    x[i] = value
            x[self.zeta_col] = 0.0
            for s, col in self.rho_cols.items():
                x[col] = max(x[self.loss_cols[s]], 0.0)
            sol = highspy.HighsSolution()
            sol.col_value = list(x)
            sol.value_valid = True
            h.setSolution(sol)
        t0 = time.perf_counter()
        h.run()
        info = h.getInfo()
        has = info.primal_solution_status == 2
        out = {"status": h.modelStatusToString(h.getModelStatus()), "seconds": time.perf_counter() - t0,
               "bound": -info.mip_dual_bound, "objective": -info.objective_function_value if has else None,
               "gap": info.mip_gap, "nodes": int(info.mip_node_count), "has_solution": bool(has),
               "build_seconds": self.build_seconds, "size": self.size}
        if has:
            x = np.array(h.getSolution().col_value)
            out["first_stage"] = {nm: float(round(x[self.index[nm]])) for nm in self.first_stage}
        h.clearSolver()
        return out


# ----------------------------------------------------------------------
# Persistent worker processes
# ----------------------------------------------------------------------

def _memory_peak_mb():
    try:
        import ctypes
        from ctypes import wintypes

        class PMC(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
        counters = PMC()
        counters.cb = ctypes.sizeof(PMC)
        # Explicit 64-bit handle types: the default int restype truncates the
        # pseudo-handle and the call silently fails (all zeros).
        get_process = ctypes.windll.kernel32.GetCurrentProcess
        get_process.restype = wintypes.HANDLE
        get_info = ctypes.windll.psapi.GetProcessMemoryInfo
        get_info.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
        get_info.restype = wintypes.BOOL
        if not get_info(get_process(), ctypes.byref(counters), counters.cb):
            return {}
        return {"peak_working_set_mb": counters.PeakWorkingSetSize / 2 ** 20,
                "peak_private_mb": counters.PeakPagefileUsage / 2 ** 20}
    except Exception:  # pragma: no cover
        return {}


def _worker_main(conn, model_input, sids, options, src_path):
    import contextlib
    import io
    import sys
    if src_path not in sys.path:
        sys.path.insert(0, src_path)
    models, build = {}, {}
    with contextlib.redirect_stdout(io.StringIO()):
        for sid in sids:
            models[sid] = ScenarioModel(model_input, sid, options)
            build[sid] = models[sid].build_seconds
    conn.send(("ready", build, {sid: models[sid].loss_max for sid in sids}))
    while True:
        message = conn.recv()
        kind = message[0]
        if kind == "stop":
            conn.send(("stopped", _memory_peak_mb()))
            break
        if kind == "tasks":
            results = []
            for sid, spec in message[1]:
                try:
                    results.append(models[sid].solve(**spec))
                except Exception as exc:  # report, never hang the driver
                    results.append({"sid": sid, "mode": spec.get("mode"), "error": repr(exc)})
            conn.send(("results", results))
        elif kind == "audit":
            out = {}
            for sid, values in message[1].items():
                out[sid] = models[sid].audit(values)
            conn.send(("audit", out))
        elif kind == "audit_assembled":
            out = {}
            for sid, item in message[1].items():
                m = models[sid]
                v = m.assemble(item["x"], item["policy"], item["zeta"], item["rho"])
                report = m.audit(v)
                f, profit, loss, _, _ = m.objective_parts(v)
                report.update({"profit_minus_c1": profit, "loss": loss})
                out[sid] = report
            conn.send(("audit", out))
        elif kind == "report":
            out = {}
            for sid, values in message[1].items():
                try:
                    out[sid] = models[sid].report(values)
                except Exception as exc:
                    out[sid] = {"error": repr(exc)}
            conn.send(("report", out))
        elif kind == "bundles":
            out = []
            for bid, sids_b, probs_b, lam_b, start_named, time_limit, gap in message[1]:
                try:
                    with contextlib.redirect_stdout(io.StringIO()):
                        bm = BundleModel(model_input, sids_b, probs_b, lam_b, options)
                    r = bm.solve(time_limit, gap, start_named)
                    del bm
                except Exception as exc:
                    r = {"error": repr(exc)}
                r["bundle"] = bid
                out.append(r)
            conn.send(("bundles", out))
        elif kind == "meta":
            sid = message[1]
            m = models[sid]
            conn.send(("meta", {"first_stage": m.first_stage, "protection": m.protection,
                                "names": m.names, "theta": m.theta, "alpha": m.alpha}))


class ScenarioPool:
    """Fixed set of worker processes; scenario s lives in worker (rank of s) mod W."""

    def __init__(self, model_input, scenario_ids, workers, options=None):
        import multiprocessing as mp
        import os
        src_path = os.path.dirname(os.path.abspath(__file__))
        self.ids = list(scenario_ids)
        self.workers = int(workers)
        self.owner = {sid: i % self.workers for i, sid in enumerate(self.ids)}
        ctx = mp.get_context("spawn")
        self.conns, self.procs = [], []
        started = time.perf_counter()
        for w in range(self.workers):
            mine = [sid for sid in self.ids if self.owner[sid] == w]
            parent, child = ctx.Pipe()
            proc = ctx.Process(target=_worker_main, args=(child, model_input, mine, options, src_path),
                               daemon=True)
            proc.start()
            self.conns.append(parent)
            self.procs.append(proc)
        self.build_seconds, self.loss_max = {}, {}
        for conn in self.conns:
            _, build, loss_max = conn.recv()
            self.build_seconds.update(build)
            self.loss_max.update(loss_max)
        self.startup_seconds = time.perf_counter() - started

    def run(self, tasks):
        """tasks: list of (sid, spec). Returns {sid: result}; runs worker queues in parallel."""
        per = [[] for _ in range(self.workers)]
        for sid, spec in tasks:
            per[self.owner[sid]].append((sid, spec))
        active = []
        for w, batch in enumerate(per):
            if batch:
                self.conns[w].send(("tasks", batch))
                active.append(w)
        results = {}
        for w in active:
            _, out = self.conns[w].recv()
            for r in out:
                results[r["sid"]] = r
        return results

    def audit(self, values_by_sid):
        per = [{} for _ in range(self.workers)]
        for sid, values in values_by_sid.items():
            per[self.owner[sid]][sid] = values
        out = {}
        for w, batch in enumerate(per):
            if batch:
                self.conns[w].send(("audit", batch))
        for w, batch in enumerate(per):
            if batch:
                out.update(self.conns[w].recv()[1])
        return out

    def reports(self, values_by_sid):
        """Operational reports (ScenarioModel.report) of given column vectors."""
        per = [{} for _ in range(self.workers)]
        for sid, values in values_by_sid.items():
            per[self.owner[sid]][sid] = values
        for w, batch in enumerate(per):
            if batch:
                self.conns[w].send(("report", batch))
        out = {}
        for w, batch in enumerate(per):
            if batch:
                out.update(self.conns[w].recv()[1])
        return out

    def run_bundles(self, bundles):
        """bundles: list of (bid, sids, probs, lam, start_named, time_limit, gap); spread over workers
        in order (longest first is the caller's choice). Returns {bid: result}."""
        per = [[] for _ in range(self.workers)]
        for i, item in enumerate(bundles):
            per[i % self.workers].append(item)
        for w, batch in enumerate(per):
            if batch:
                self.conns[w].send(("bundles", batch))
        out = {}
        for w, batch in enumerate(per):
            if batch:
                for r in self.conns[w].recv()[1]:
                    out[r["bundle"]] = r
        return out

    def audit_assembled(self, per_scenario):
        per = [{} for _ in range(self.workers)]
        for sid, item in per_scenario.items():
            per[self.owner[sid]][sid] = item
        for w, batch in enumerate(per):
            if batch:
                self.conns[w].send(("audit_assembled", batch))
        out = {}
        for w, batch in enumerate(per):
            if batch:
                out.update(self.conns[w].recv()[1])
        return out

    def meta(self, sid):
        conn = self.conns[self.owner[sid]]
        conn.send(("meta", sid))
        return conn.recv()[1]

    def close(self):
        memory = []
        for conn in self.conns:
            try:
                conn.send(("stop",))
                memory.append(conn.recv()[1])
            except Exception:
                memory.append({})
        for proc in self.procs:
            proc.join(timeout=30)
        return memory


# ----------------------------------------------------------------------
# Bounds and certificates
# ----------------------------------------------------------------------

def empirical_cvar(losses, probabilities, alpha):
    """Rockafellar-Uryasev minimizer over zeta: (VaR, CVaR, excess list)."""
    order = sorted(range(len(losses)), key=lambda i: losses[i])
    cumulative, var = 0.0, losses[order[-1]]
    for i in order:
        cumulative += probabilities[i]
        if cumulative >= alpha - 1e-12:
            var = losses[i]
            break
    excess = [max(l - var, 0.0) for l in losses]
    return var, var + sum(p * e for p, e in zip(probabilities, excess)) / (1.0 - alpha), excess


def lower_bound(profits_minus_c1, losses, probabilities, alpha, theta):
    """
    Objective of the assembled solution:  sum_s pi_s (P_s - C1)  - theta * CVaR
    with zeta set to the empirical VaR (the optimal zeta for these losses).
    C1 is inside every (P_s - C1) term and the probabilities sum to 1, so it is
    counted exactly once.
    """
    var, cvar, excess = empirical_cvar(losses, probabilities, alpha)
    expected = sum(p * v for p, v in zip(probabilities, profits_minus_c1))
    return expected - theta * cvar, {"var": var, "cvar": cvar, "expected_profit_minus_c1": expected,
                                     "expected_loss": sum(p * l for p, l in zip(probabilities, losses))}


def zero_mean_multipliers(supergradients, probabilities):
    """mu_s = g_s - sum_r pi_r g_r, so that sum_s pi_s mu_s = 0 componentwise."""
    ids = list(supergradients)
    g = np.array([supergradients[s] for s in ids], dtype=float)
    p = np.array([probabilities[s] for s in ids], dtype=float)
    mean = p @ g
    mu = g - mean
    return {s: mu[i] for i, s in enumerate(ids)}, float(np.abs(p @ mu).max())


def cvar_dual_bound(upper, probabilities, theta, lam_max, loss_max):
    """
    CVaR-dual scenario bound.

    upper[s] = {lam: U_s(lam)}, a valid upper bound on
        V_s(lam) = max { P_s - C1 - lam * L_s }   (scenario s, own first stage),
    for one or more penalties lam in [0, lam_max], lam_max = theta / (1 - alpha).

    Because theta*CVaR_alpha(L) = max { sum_s pi_s lam_s L_s : 0 <= lam_s <= lam_max,
    sum_s pi_s lam_s = theta }, every such lam gives  Z* <= sum_s pi_s V_s(lam_s), and
    V_s is convex in lam, so V_s(sum_k t_k lam_k) <= sum_k t_k U_s(lam_k).  The bound is

        min  sum_s pi_s sum_k t_sk U_s(lam_k)
        s.t. sum_k t_sk = 1 (each s),  sum_s pi_s sum_k t_sk lam_k = theta,  t >= 0.

    Returns (bound, {s: effective lam_s}).
    """
    ids = list(probabilities)
    cols, cost, lam_of = [], [], []
    for s in ids:
        for lam, u in sorted(upper[s].items()):
            if not (0.0 - 1e-9 <= lam <= lam_max + 1e-9):
                raise ValueError("penalty outside [0, theta/(1-alpha)]")
            cols.append((s, lam))
            cost.append(probabilities[s] * u)
            lam_of.append(lam)
    h = highspy.Highs()
    h.setOptionValue("output_flag", False)
    n = len(cols)
    h.addVars(n, np.zeros(n), np.ones(n))
    h.changeColsCost(n, np.arange(n, dtype=np.int32), np.array(cost))
    # convexity rows
    pos = {}
    for j, (s, _) in enumerate(cols):
        pos.setdefault(s, []).append(j)
    for s in ids:
        idx = np.array(pos[s], dtype=np.int32)
        h.addRow(1.0, 1.0, len(idx), idx, np.ones(len(idx)))
    # sum_s pi_s lam_s = theta
    coef = np.array([probabilities[s] * lam for (s, lam) in cols])
    h.addRow(theta, theta, n, np.arange(n, dtype=np.int32), coef)
    h.run()
    status = h.modelStatusToString(h.getModelStatus())
    if status != "Optimal":
        raise RuntimeError("CVaR-dual bound LP: %s" % status)
    t = np.clip(np.array(h.getSolution().col_value), 0.0, None)
    for s in ids:  # exact convex weights
        t[pos[s]] /= t[pos[s]].sum()
    lam_eff = {s: float(sum(t[j] * cols[j][1] for j in pos[s])) for s in ids}
    bound = float(sum(cost[j] * t[j] for j in range(n)))
    # Floating-point residual of sum_s pi_s lam_s = theta; losses lie in
    # [0, loss_max], so the residual changes the bound by at most this term.
    residual = abs(sum(probabilities[s] * lam_eff[s] for s in ids) - theta)
    bound += residual * float(loss_max)
    return bound, lam_eff


def lagrangian_bound(results, probabilities, mu, box):
    """
    Z* <= sum_s pi_s U_s(mu_s) + sum_j |sum_s pi_s mu_sj| * max_j |box_j|.

    U_s is the HiGHS dual bound (maximization sense) of scenario s's Lagrangian
    subproblem; the second term absorbs floating-point residuals of the
    zero-mean condition (box_j = largest |value| the j-th coupled variable can take).
    """
    ids = list(probabilities)
    total = sum(probabilities[s] * results[s]["bound"] for s in ids)
    if mu is None:
        return total, 0.0
    m = np.array([mu[s] for s in ids], dtype=float)
    p = np.array([probabilities[s] for s in ids], dtype=float)
    residual = np.abs(p @ m)
    correction = float(residual @ np.asarray(box, dtype=float))
    return total + correction, correction
