"""
Problem-specific MIP starts for the aggregated two-stage model.

A start is built in three steps; none of them changes the target problem:

1. a first-stage policy (x0, n, b, booking protection) is obtained from a
   cheaper source -- a reduced stochastic program on a subset of the target
   scenarios, or a policy stored by an earlier run;
2. with that policy fixed, the recourse problem of every target scenario is
   solved on its own (risk-penalized: profit - theta * L_s, which is the
   one-scenario CVaR objective);
3. the scenario solutions are assembled into one complete solution of the
   target model, and the shared VaR threshold and excess variables are set to
   the empirical VaR/CVaR of the realized losses under the TARGET
   probabilities.

The assembled point is then audited against every row of the target model
and passed to HiGHS as a MIP start; all first-stage decisions are released.
"""

import copy
import time

import pulp

from aggregated_model import add_constraints_and_objective, build_aggregated_model
from stochastic_model import solve_model


FIRST_STAGE_KEYS = ("x0", "n", "b", "protection")


def _value(variable):
    value = variable.varValue
    return 0.0 if value is None else float(value)


def first_stage_policy(model_data):
    """Extract the first-stage values of a solved model as {name: value}."""
    variables = model_data["variables"]
    policy = {variables["x0"].name: round(_value(variables["x0"]))}
    for variable in variables["n"].values():
        policy[variable.name] = round(_value(variable))
    for variable in variables["b"].values():
        policy[variable.name] = round(_value(variable))
    for variable in variables["protection"].values():
        policy[variable.name] = _value(variable)
    return policy


def policy_from_dump(dump_dir, model_data):
    """
    Read a first-stage policy from a solution_dump folder (initial_fleet.csv,
    planned_departures.csv, reserved_capacity.csv, booking_protection.csv) and
    map it onto the variable names of ``model_data``. Entries absent from the
    CSVs are zero.
    """
    import csv
    from pathlib import Path

    dump_dir = Path(dump_dir)
    variables = model_data["variables"]
    destinations = model_data["destinations"]

    policy = {v.name: 0.0 for v in variables["n"].values()}
    policy.update({v.name: 0.0 for v in variables["b"].values()})
    policy.update({v.name: 0.0 for v in variables["protection"].values()})

    with open(dump_dir / "initial_fleet.csv") as handle:
        policy[variables["x0"].name] = round(float(next(csv.DictReader(handle))["x0"]))

    with open(dump_dir / "planned_departures.csv") as handle:
        for row in csv.DictReader(handle):
            key = (row["destination"], int(row["period"]))
            policy[variables["n"][key].name] = round(float(row["n"]))

    with open(dump_dir / "reserved_capacity.csv") as handle:
        for row in csv.DictReader(handle):
            policy[variables["b"][int(row["period"])].name] = round(float(row["b_reserved"]))

    with open(dump_dir / "booking_protection.csv") as handle:
        for row in csv.DictReader(handle):
            key = (int(row["request_period"]), row["destination"], int(row["protected_period"]))
            if key in variables["protection"]:
                policy[variables["protection"][key].name] = float(row["qB"])

    unknown = [d for d in destinations if d not in model_data["parameters"]["destination_fares"]]
    if unknown:
        raise ValueError("policy destinations without fares: %s" % unknown)

    return policy


def subset_input(model_input, scenario_ids, renormalize=True):
    """Model input restricted to ``scenario_ids`` (probabilities renormalized)."""
    sub = dict(model_input)
    scenarios = {sid: copy.copy(model_input["scenarios"][sid]) for sid in scenario_ids}
    if renormalize:
        total = sum(float(s["probability"]) for s in scenarios.values())
        for s in scenarios.values():
            s["probability"] = float(s["probability"]) / total
    sub["scenarios"] = scenarios
    return sub


def _fix(variable, value):
    variable.lowBound = value
    variable.upBound = value


def fix_first_stage(model_data, policy):
    """Fix x0, n and b of a built model to an integer policy (protection stays free)."""
    variables = model_data["variables"]
    _fix(variables["x0"], policy[variables["x0"].name])
    for variable in list(variables["n"].values()) + list(variables["b"].values()):
        _fix(variable, policy[variable.name])


def solve_recourse(model_input, scenario_id, policy, options, time_limit, gap,
                   threads=None, log_path=None):
    """
    Solve one target scenario's recourse with the first stage fixed.

    Returns ({name: value} of the scenario's variables, info dict).
    """
    single = subset_input(model_input, [scenario_id], renormalize=False)
    single["scenarios"][scenario_id]["probability"] = 1.0

    data = build_aggregated_model(single, options=options)
    model = add_constraints_and_objective(data)
    fix_first_stage(data, policy)

    started = time.perf_counter()
    attempts = []
    limit = float(time_limit)
    for _ in range(4):
        result = solve_model(
            model, solver="highs", time_limit=limit, gap_rel=gap,
            threads=threads or 0, log_path=log_path, verbose=False,
        )
        attempts.append({"time_limit": limit, "status": result["status"]})
        if result.get("has_solution"):
            break
        # The recourse always has a feasible point (no flights, no charging,
        # every passenger unserved), so "no solution" only means the budget
        # was too short for HiGHS' heuristics: retry with twice the time.
        limit *= 2.0
    seconds = time.perf_counter() - started

    if not result.get("has_solution"):
        raise RuntimeError("recourse of scenario %s found no solution" % scenario_id)

    values = {v.name: _value(v) for v in model.variables()}
    info = {
        "status": result["status"],
        "objective": result["objective"],
        "bound": result["bound"],
        "gap": result["gap"],
        "seconds": seconds,
        "attempts": attempts,
        "loss": _value(data["variables"]["loss"][scenario_id]),
    }
    return values, info


def solve_scenario_policy(model_input, scenario_id, options, time_limit, gap, threads=None):
    """
    Wait-and-see problem of one scenario (probability 1, first stage free).
    Returns (first-stage policy {name: value}, info).
    """
    single = subset_input(model_input, [scenario_id], renormalize=False)
    single["scenarios"][scenario_id]["probability"] = 1.0
    data = build_aggregated_model(single, options=options)
    model = add_constraints_and_objective(data)
    started = time.perf_counter()
    result = solve_model(model, solver="highs", time_limit=float(time_limit), gap_rel=gap,
                         threads=threads or 0, verbose=False)
    if not result.get("has_solution"):
        raise RuntimeError("wait-and-see problem of scenario %s found no solution" % scenario_id)
    info = {k: result.get(k) for k in ("status", "objective", "bound", "gap")}
    info["seconds"] = time.perf_counter() - started
    return first_stage_policy(data), info


def _policy_worker(payload):
    import contextlib
    import io
    model_input, sid, options, time_limit, gap, threads = payload
    with contextlib.redirect_stdout(io.StringIO()):
        policy, info = solve_scenario_policy(model_input, sid, options, time_limit, gap, threads)
    return sid, policy, info


def scenario_policies_parallel(model_input, scenario_ids, options, time_limit, gap,
                               threads_per_solve=1, workers=None):
    """Wait-and-see policies of several scenarios, one process each."""
    from concurrent.futures import ProcessPoolExecutor

    scenario_ids = list(scenario_ids)
    payloads = [(model_input, sid, options, time_limit, gap, threads_per_solve) for sid in scenario_ids]
    policies, infos = {}, {}
    with ProcessPoolExecutor(max_workers=workers or len(scenario_ids)) as pool:
        for sid, policy, info in pool.map(_policy_worker, payloads):
            policies[sid] = policy
            infos[sid] = info
    return policies, infos


def consensus_policy(policies, probabilities, rule="median"):
    """
    Combine scenario policies element by element: probability-weighted median
    or probability-weighted mean (rounded to the nearest integer). A primal
    heuristic only; the result is evaluated on the full target problem.
    """
    ids = list(policies)
    names = set().union(*(policies[s].keys() for s in ids))
    combined = {}
    for name in names:
        values = [float(policies[s].get(name, 0.0)) for s in ids]
        weights = [float(probabilities[s]) for s in ids]
        total = sum(weights)
        if rule == "mean":
            combined[name] = round(sum(v * w for v, w in zip(values, weights)) / total)
        else:
            order = sorted(range(len(values)), key=lambda i: values[i])
            cumulative = 0.0
            for i in order:
                cumulative += weights[i]
                if cumulative >= 0.5 * total - 1e-12:
                    combined[name] = round(values[i])
                    break
    return combined


def repair_first_stage(model_input, policy, threads=None):
    """
    Make a candidate policy satisfy the first-stage rows (planned takeoff
    capacity, booking-protection balance, protected-seat capacity).

    x0 and b are kept. n is moved as little as possible (minimum total
    absolute change, n = candidate + up - down), so a rounded plan that
    exceeds the planned takeoff capacity can be lowered and a plan whose
    seats miss booked demand can be raised. A consistent protection flow is
    recomputed. Uses a separate model so the target model's variables are
    not touched. Returns (repaired policy, report).
    """
    from stochastic_model import add_first_stage_constraints

    first = next(iter(model_input["scenarios"]))
    single = subset_input(model_input, [first], renormalize=False)
    data = build_aggregated_model(single)
    variables = data["variables"]
    problem = pulp.LpProblem("FirstStageRepair", pulp.LpMinimize)
    add_first_stage_constraints(problem, data)
    deviation = []
    for i, variable in enumerate(variables["n"].values()):
        up = pulp.LpVariable("RepairUp_%d" % i, lowBound=0)
        down = pulp.LpVariable("RepairDown_%d" % i, lowBound=0, upBound=policy[variable.name])
        problem += variable == policy[variable.name] + up - down, "RepairLink_%d" % i
        deviation += [up, down]
    problem += pulp.lpSum(deviation)
    result = solve_model(problem, solver="highs", time_limit=120.0, gap_rel=0.0,
                         threads=threads or 0, verbose=False)
    fallback = (model_input.get("parameters") or {}).get("repair_fallback_n")
    used_fallback = False
    if not result.get("has_solution") and fallback:
        # Hard first-stage restrictions (e.g. a fixed total of planned departures) can make
        # the repair MILP time out. Fall back to a known feasible n vector supplied with the
        # instance; only the protection flow is then recomputed (n fixed).
        for variable in variables["n"].values():
            problem += variable == fallback[variable.name], "RepairFallback_%s" % variable.name
        result = solve_model(problem, solver="highs", time_limit=120.0, gap_rel=0.0,
                             threads=threads or 0, verbose=False)
        used_fallback = True
    if not result.get("has_solution"):
        raise RuntimeError("first-stage repair found no feasible commitment plan")
    repaired = dict(policy)
    added = removed = 0
    for variable in variables["n"].values():
        value = round(_value(variable))
        change = value - policy[variable.name]
        added += max(change, 0)
        removed += max(-change, 0)
        repaired[variable.name] = value
    for variable in variables["protection"].values():
        repaired[variable.name] = _value(variable)
    return repaired, {"added_commitments": added, "removed_commitments": removed,
                      "status": result["status"], "used_fallback_n": used_fallback}


def _recourse_worker(payload):
    import contextlib
    import io
    model_input, sid, policy, options, time_limit, gap, threads = payload
    with contextlib.redirect_stdout(io.StringIO()):
        values, info = solve_recourse(model_input, sid, policy, options, time_limit, gap, threads)
    return sid, values, info


def solve_recourse_parallel(model_input, scenario_ids, policy, options, time_limit, gap,
                            threads_per_solve=1, workers=None):
    """
    Solve the fixed-policy recourse of several scenarios in separate processes.

    The scenario problems are independent once the first stage is fixed, so
    this only changes wall-clock time, not the problems solved. Each process
    has its own HiGHS thread scheduler. Returns ({sid: values}, {sid: info}).
    """
    from concurrent.futures import ProcessPoolExecutor

    scenario_ids = list(scenario_ids)
    workers = workers or len(scenario_ids)
    payloads = [(model_input, sid, policy, options, time_limit, gap, threads_per_solve)
                for sid in scenario_ids]
    values, infos = {}, {}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for sid, v, info in pool.map(_recourse_worker, payloads):
            values[sid] = v
            infos[sid] = info
    return values, infos


def empirical_cvar(losses, probabilities, alpha):
    """
    Rockafellar-Uryasev minimizer: zeta = weighted alpha-quantile (VaR) and
    CVaR = zeta + E[(L - zeta)+] / (1 - alpha).
    """
    order = sorted(range(len(losses)), key=lambda i: losses[i])
    cumulative = 0.0
    var = losses[order[-1]]
    for i in order:
        cumulative += probabilities[i]
        if cumulative >= alpha - 1e-12:
            var = losses[i]
            break
    excess = [max(loss - var, 0.0) for loss in losses]
    cvar = var + sum(p * e for p, e in zip(probabilities, excess)) / (1.0 - alpha)
    return var, cvar, excess


def assemble_start(target_data, policy, scenario_values):
    """
    Build a complete {name: value} start for the target model.

    ``scenario_values``: {scenario_id: {name: value}} from :func:`solve_recourse`.
    Sets zeta and rho from the empirical VaR/CVaR under the target
    probabilities. Returns (start, summary).
    """
    variables = target_data["variables"]
    parameters = target_data["parameters"]
    alpha = float(parameters["cvar"]["alpha"])

    start = dict(policy)
    target_names = {v.name for v in target_data["model"].variables()}

    for values in scenario_values.values():
        for name, value in values.items():
            if name in target_names and name not in policy and name != "CVaR_VaR" \
                    and not name.startswith("CVaRExcess"):
                start[name] = value

    ids = list(target_data["scenarios"])
    probabilities = [float(target_data["scenarios"][s]["probability"]) for s in ids]
    losses = [start[variables["loss"][s].name] for s in ids]
    var, cvar, excess = empirical_cvar(losses, probabilities, alpha)
    start[target_data["zeta"].name] = var
    for s, e in zip(ids, excess):
        start[variables["rho"][s].name] = e

    return start, {"var": var, "cvar": cvar, "losses": dict(zip(map(str, ids), losses))}


def audit_start(model, start, tolerance=1e-6):
    """
    Check a start against every row, bound and integrality of ``model``.

    Assigns the values to the model's variables (so pulp.value(objective) is
    the start objective). Returns a report dict.
    """
    variables = model.variables()
    missing = [v.name for v in variables if v.name not in start]
    for v in variables:
        v.varValue = float(start.get(v.name, 0.0))

    bound_violations = []
    integrality = []
    for v in variables:
        x = v.varValue
        if v.lowBound is not None and x < v.lowBound - tolerance:
            bound_violations.append((v.name, x, "lb", v.lowBound))
        if v.upBound is not None and x > v.upBound + tolerance:
            bound_violations.append((v.name, x, "ub", v.upBound))
        if v.cat == pulp.LpInteger and abs(x - round(x)) > tolerance:
            integrality.append((v.name, x))

    row_violations = {}
    worst = 0.0
    for cname, constraint in model.constraints.items():
        lhs = sum(coef * var.varValue for var, coef in constraint.items()) + constraint.constant
        if constraint.sense == pulp.LpConstraintEQ:
            violation = abs(lhs)
        elif constraint.sense == pulp.LpConstraintLE:
            violation = max(lhs, 0.0)
        else:
            violation = max(-lhs, 0.0)
        scale = tolerance * max(1.0, abs(constraint.constant))
        if violation > scale:
            family = cname.split("_")[0]
            row_violations[family] = row_violations.get(family, 0) + 1
        worst = max(worst, violation)

    return {
        "variables": len(variables),
        "missing_set_to_zero": len(missing),
        "missing_examples": missing[:10],
        "bound_violations": len(bound_violations),
        "bound_examples": bound_violations[:10],
        "integrality_violations": len(integrality),
        "integrality_examples": integrality[:10],
        "row_violations_by_family": row_violations,
        "worst_row_violation": worst,
        "feasible": not bound_violations and not integrality and not row_violations,
        "objective": pulp.value(model.objective),
    }


__all__ = [
    "first_stage_policy",
    "subset_input",
    "fix_first_stage",
    "solve_recourse",
    "empirical_cvar",
    "assemble_start",
    "audit_start",
]
