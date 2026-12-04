"""
Integral solution recovery for the exact computational reformulations.

Two kinds of variables may be continuous in the improved aggregated model
(``aggregated_model.DEFAULT_OPTIONS``):

* ``relax_implied_integers`` -- added/cancelled departures v+/v-, emergency
  charging units b+ and the deployed initial fleet A0. Given integer flights,
  plans, reservations and duration-start counts, the integral values

      v+ = max(f - n, 0),  v- = max(n - f, 0),
      b+ = max(O - b, 0),  A0 = sum_k D_k - sum_k C_k

  are feasible and cost no more than any fractional values.

* ``passenger_flow`` -- individual passenger flows y and unserved groups eta.
  Given integer flights f_dks and integer class totals U^B_s, U^O_s, the
  passenger allocation of a scenario is a bipartite transportation problem
  with fixed class totals (totally unimodular); a basic optimal solution of
  that LP is integral and keeps f, U^B, U^O (hence the service loss and the
  CVaR term) unchanged, while its revenue is at least the solver's.

Nothing here rounds a fractional passenger flow independently.
"""

import math
import time

import numpy as np

INTEGRALITY_TOLERANCE = 1e-6


def _value(variable):
    value = variable.varValue
    return 0.0 if value is None else float(value)


def _integer(value, what):
    nearest = round(value)
    if abs(value - nearest) > INTEGRALITY_TOLERANCE:
        raise ValueError("%s = %.9f is not integral" % (what, value))
    return int(nearest)


def recover_implied(model_data):
    """Reset v+, v-, b+ and A0 to their integral cost-minimal values."""
    variables = model_data["variables"]
    destinations = model_data["destinations"]
    periods = model_data["periods"]
    structure = model_data["structure"]

    changed = {"added_departures": 0, "cancelled_departures": 0,
               "emergency_capacity": 0, "deployed_initial": 0}
    max_change = 0.0

    for scenario_id in model_data["scenarios"]:

        flights = variables["flights"][scenario_id]
        duration_start = variables["duration_start"][scenario_id]
        durations = structure["scenarios"][scenario_id]["durations"]

        for destination in destinations:
            for k in periods:
                f = _integer(_value(flights[destination, k]), "flights")
                n = _integer(_value(variables["n"][destination, k]), "plan")
                for key, target in (("added_departures", max(f - n, 0)),
                                    ("cancelled_departures", max(n - f, 0))):
                    variable = variables[key][scenario_id][destination, k]
                    delta = abs(_value(variable) - target)
                    if delta > INTEGRALITY_TOLERANCE:
                        changed[key] += 1
                    max_change = max(max_change, delta)
                    variable.varValue = float(target)

        for t in periods:
            occupancy = sum(
                _integer(_value(w), "duration start")
                for (h, start), w in duration_start.items()
                if start <= t < start + h
            )
            b = _integer(_value(variables["b"][t]), "reservation")
            target = max(occupancy - b, 0)
            variable = variables["emergency_capacity"][scenario_id][t]
            delta = abs(_value(variable) - target)
            if delta > INTEGRALITY_TOLERANCE:
                changed["emergency_capacity"] += 1
            max_change = max(max_change, delta)
            variable.varValue = float(target)

        departures = sum(_integer(_value(v), "flights") for v in flights.values())
        completions = sum(
            _integer(_value(duration_start[h, k - h]), "duration start")
            for k in periods for h in durations if (h, k - h) in duration_start
        )
        variable = variables["deployed_initial"][scenario_id]
        target = departures - completions
        delta = abs(_value(variable) - target)
        if delta > INTEGRALITY_TOLERANCE:
            changed["deployed_initial"] += 1
        max_change = max(max_change, delta)
        variable.varValue = float(target)

        # Continuous definitional variables follow their integer sources.
        for k in periods:
            variables["completions"][scenario_id][k].varValue = float(sum(
                _integer(_value(duration_start[h, k - h]), "duration start")
                for h in durations if (h, k - h) in duration_start
            ))
            variables["departure_totals"][scenario_id][k].varValue = float(sum(
                _integer(_value(flights[d, k]), "flights") for d in destinations
            ))

    return {"changed": changed, "max_abs_change": max_change}


def _solve_transportation(columns, rows_eq, rows_le, objective):
    """
    Solve max c'x s.t. equality/<= rows, x >= 0 with HiGHS simplex.

    ``columns``: list of keys; ``rows_eq``/``rows_le``: list of (indices, rhs);
    ``objective``: array of profit coefficients. Returns the column values.
    """
    import highspy

    h = highspy.Highs()
    h.setOptionValue("output_flag", False)
    h.setOptionValue("solver", "simplex")
    # No "threads" option: HiGHS keeps one process-wide scheduler, and asking
    # for a different size than the MIP solve used makes run() refuse to start.
    inf = highspy.kHighsInf
    n = len(columns)
    h.addCols(
        n,
        (-np.asarray(objective, dtype=float)),
        np.zeros(n),
        np.full(n, inf),
        0,
        np.zeros(0, dtype=np.int32),
        np.zeros(0, dtype=np.int32),
        np.zeros(0),
    )

    starts, index, lower, upper = [], [], [], []
    for indices, rhs in rows_eq:
        starts.append(len(index)); index.extend(indices)
        lower.append(float(rhs)); upper.append(float(rhs))
    for indices, rhs in rows_le:
        starts.append(len(index)); index.extend(indices)
        lower.append(-inf); upper.append(float(rhs))

    h.addRows(
        len(lower),
        np.asarray(lower),
        np.asarray(upper),
        len(index),
        np.asarray(starts, dtype=np.int32),
        np.asarray(index, dtype=np.int32),
        np.ones(len(index)),
    )
    h.run()
    status = h.getModelStatus()
    if status != highspy.HighsModelStatus.kOptimal:
        raise RuntimeError("passenger recovery LP not optimal: %s" % status)
    basis_valid = bool(h.getBasis().valid)
    return np.asarray(h.getSolution().col_value), basis_valid


def recover_passengers(model_data):
    """
    Replace the passenger flows of every scenario by an integral optimal
    solution of the conditional transportation problem.

    Fixed: integer flights f[d,k] and integer class totals of unserved
    passengers (read from the U totals if present, else from the sums of the
    unserved groups, which must then be integral). Returns a report.
    """
    variables = model_data["variables"]
    parameters = model_data["parameters"]
    structure = model_data["structure"]
    windows = structure["windows"]
    fare = parameters["destination_fares"]
    capacity = int(parameters["evtol_capacity"])

    report = {"scenarios": {}, "seconds": 0.0}
    started = time.perf_counter()

    for scenario_id in model_data["scenarios"]:

        info = structure["scenarios"][scenario_id]
        flights = variables["flights"][scenario_id]
        yB = variables["booked_passengers"][scenario_id]
        yO = variables["ondemand_passengers"][scenario_id]
        eB = variables["unserved_booked"][scenario_id]
        eO = variables["unserved_ondemand"][scenario_id]
        totals = variables.get("unserved_totals", {}).get(scenario_id)

        if totals is not None:
            UB = _integer(_value(totals["booked"]), "U^B")
            UO = _integer(_value(totals["ondemand"]), "U^O")
        else:
            UB = _integer(sum(_value(v) for v in eB.values()), "sum eta^B")
            UO = _integer(sum(_value(v) for v in eO.values()), "sum eta^O")

        revenue_before = sum(fare[d] * _value(v) for (r, d, k), v in yB.items()) + \
            sum(fare[d] * _value(v) for (r, d, k), v in yO.items())
        fractional_before = sum(
            1 for v in list(yB.values()) + list(yO.values()) + list(eB.values()) + list(eO.values())
            if abs(_value(v) - round(_value(v))) > INTEGRALITY_TOLERANCE
        )

        columns, objective = [], []
        position = {}

        def add(key, coefficient):
            position[key] = len(columns)
            columns.append(key)
            objective.append(coefficient)

        for (r, d, k) in yB:
            add(("yB", r, d, k), fare[d])
        for (r, d, k) in yO:
            add(("yO", r, d, k), fare[d])
        for key in eB:
            add(("eB",) + key, 0.0)
        for key in eO:
            add(("eO",) + key, 0.0)

        rows_eq, rows_le = [], []

        for (r, d), count in info["booked"].items():
            cols = [position["yB", r, d, k] for k in windows.get(r, []) if ("yB", r, d, k) in position]
            rows_eq.append((cols + [position["eB", r, d]], count))
        for (r, d), count in info["ondemand"].items():
            cols = [position["yO", r, d, k] for k in windows.get(r, []) if ("yO", r, d, k) in position]
            rows_eq.append((cols + [position["eO", r, d]], count))

        rows_eq.append(([position[("eB",) + key] for key in eB], UB))
        rows_eq.append(([position[("eO",) + key] for key in eO], UO))

        seats = {}
        for key in columns:
            if key[0] in ("yB", "yO"):
                seats.setdefault((key[2], key[3]), []).append(position[key])
        for (d, k), cols in seats.items():
            f = _integer(_value(flights[d, k]), "flights")
            rows_le.append((cols, capacity * f))

        values, basis_valid = _solve_transportation(columns, rows_eq, rows_le, objective)

        rounded = np.round(values)
        max_violation = float(np.max(np.abs(values - rounded))) if len(values) else 0.0
        if max_violation > INTEGRALITY_TOLERANCE:
            raise RuntimeError(
                "scenario %s: recovered passenger flow not integral (%.2e); "
                "the conditional problem lost total unimodularity" % (scenario_id, max_violation)
            )

        for key, value in zip(columns, rounded):
            tag = key[0]
            if tag == "yB":
                yB[key[1:]].varValue = float(value)
            elif tag == "yO":
                yO[key[1:]].varValue = float(value)
            elif tag == "eB":
                eB[key[1:]].varValue = float(value)
            else:
                eO[key[1:]].varValue = float(value)

        if totals is not None:
            totals["booked"].varValue = float(UB)
            totals["ondemand"].varValue = float(UO)

        revenue_after = sum(fare[d] * _value(v) for (r, d, k), v in yB.items()) + \
            sum(fare[d] * _value(v) for (r, d, k), v in yO.items())

        report["scenarios"][str(scenario_id)] = {
            "UB": UB,
            "UO": UO,
            "columns": len(columns),
            "fractional_values_before": fractional_before,
            "max_integrality_gap_lp": max_violation,
            "basis_valid": basis_valid,
            "revenue_before": revenue_before,
            "revenue_after": revenue_after,
            "revenue_change": revenue_after - revenue_before,
        }

    report["seconds"] = time.perf_counter() - started
    return report


def recover_integral_solution(model_data):
    """Run both recoveries according to the model options; return a report."""
    options = model_data.get("options") or {}
    report = {}
    started = time.perf_counter()
    if options.get("relax_implied_integers"):
        report["implied"] = recover_implied(model_data)
    if options.get("passenger_flow"):
        report["passengers"] = recover_passengers(model_data)
    report["seconds"] = time.perf_counter() - started
    return report


__all__ = ["recover_implied", "recover_passengers", "recover_integral_solution"]
