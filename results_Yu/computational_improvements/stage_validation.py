"""
Numerical exactness validation of the computational reformulations.

Small pilot-preset instances (12 periods, 3 destinations, 8 raw -> 3 retained
scenarios) are solved to proven optimality (mip_rel_gap = 0) with:

    F0  original aggregated formulation
    F1  + relax_implied_integers                       (Stage 1, E1)
    F2  F1 + passenger_flow                            (Stage 2, E2)
    F3  F2 + tight_bounds + release_inequalities       (Stage 4, E4)

Two independent checks per case:
  (a) independent optima: z(F1), z(F2), z(F3) vs z(F0);
  (b) fixed-policy recourse: F0's optimal first stage is fixed in every
      formulation and the recourse problem re-solved to optimality.
Every F1-F3 solution is passed through the integral recovery and loaded into
the ORIGINAL formulation, where every row, bound and integrality requirement
is checked and the objective recomputed.

    python results_Yu/computational_improvements/stage_validation.py
"""

import contextlib
import csv
import io
import time

import ci_lib as L
import warm_start as W
from passenger_recovery import recover_integral_solution

OUT = L.HERE / "exactness"

FORMULATIONS = {
    "F0": None,
    "F1": {"relax_implied_integers": True},
    "F2": {"relax_implied_integers": True, "passenger_flow": True},
    "F3": {"relax_implied_integers": True, "passenger_flow": True,
           "tight_bounds": True, "release_inequalities": True},
}

CASES = [
    ("V01_base", 11, {}),
    ("V02_seed", 12, {}),
    ("V03_seed", 13, {}),
    ("V04_scarce_chargers", 14, {"charging_facilities": 2}),
    ("V05_scarce_fleet", 15, {"max_initial_fleet": 2}),
    ("V06_high_demand", 16, {"total_passengers": 160}),
    ("V07_risk_neutral", 17, {"cvar": {"weight": 0.0}}),
    ("V08_alpha080_w50", 18, {"cvar": {"alpha": 0.80, "weight": 50.0}}),
    ("V09_alpha095", 19, {"cvar": {"alpha": 0.95}}),
    ("V10_scarce_departures_chargers", 20, {"max_departures": 2, "charging_facilities": 3}),
    ("V11_booking60_high_demand", 21, {"booking_share": 0.6, "total_passengers": 140}),
    ("V12_scarce_all_risk_neutral", 22, {"max_initial_fleet": 2, "charging_facilities": 2,
                                         "cvar": {"weight": 0.0}}),
]

ABS_TOL = 1e-3
REL_TOL = 1e-7
THREADS = 16
TIME_LIMIT = 900


def agree(a, b):
    return abs(a - b) <= max(ABS_TOL, REL_TOL * max(abs(a), abs(b)))


def quiet(function, *args, **kwargs):
    with contextlib.redirect_stdout(io.StringIO()):
        return function(*args, **kwargs)


def solve_case(model_input, options, policy=None):
    data, model, timing = L.build_model(model_input, options)
    if policy is not None:
        W.fix_first_stage(data, policy)
    result = quiet(L.solve, model, TIME_LIMIT, 0.0, THREADS)
    record = {
        "status": result["status"],
        "objective": result["objective"],
        "bound": result["bound"],
        "seconds": result["wall_seconds"],
        "integer_variables": L.model_size(model)["integer_variables"],
    }
    recovery = audit = None
    if options:
        recovery = recover_integral_solution(data)
        audit = quiet(L.verify_against_original, model_input, L.values_by_name(model))
    return data, model, record, recovery, audit


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    details = {}

    for case, seed, overrides in CASES:
        inst = quiet(L.build_instance, seed=seed, raw_count=8, retained=3,
                     preset="pilot", overrides=overrides)
        mi = inst["model_input"]
        unserved_total = None
        details[case] = {"overrides": overrides, "seed": seed}

        base_data, base_model, base, _, _ = solve_case(mi, None)
        policy = W.first_stage_policy(base_data)
        variables = base_data["variables"]
        unserved_total = sum(
            (v.varValue or 0) for s in base_data["scenarios"]
            for v in list(variables["unserved_booked"][s].values()) + list(variables["unserved_ondemand"][s].values())
        )
        seats_binding = 0
        for s in base_data["scenarios"]:
            for (d, k), f in variables["flights"][s].items():
                load = sum((v.varValue or 0) for (r, dd, kk), v in variables["booked_passengers"][s].items() if dd == d and kk == k) + \
                    sum((v.varValue or 0) for (r, dd, kk), v in variables["ondemand_passengers"][s].items() if dd == d and kk == k)
                if (f.varValue or 0) > 0.5 and abs(load - 4 * f.varValue) < 1e-6:
                    seats_binding += 1

        fixed_base = solve_case(mi, None, policy)[2]

        for tag, options in FORMULATIONS.items():
            if tag == "F0":
                record, recovery, audit = base, None, None
                fixed = fixed_base
            else:
                _, _, record, recovery, audit = solve_case(mi, options)
                _, _, fixed, _, fixed_audit = solve_case(mi, options, policy)
            row = {
                "case": case,
                "seed": seed,
                "overrides": str(overrides),
                "formulation": tag,
                "integer_variables": record["integer_variables"],
                "status": record["status"],
                "objective": record["objective"],
                "bound": record["bound"],
                "solve_seconds": round(record["seconds"], 2),
                "objective_F0": base["objective"],
                "abs_diff_vs_F0": abs(record["objective"] - base["objective"]),
                "optimum_agrees": agree(record["objective"], base["objective"]),
                "fixed_policy_objective": fixed["objective"],
                "fixed_policy_objective_F0": fixed_base["objective"],
                "fixed_policy_abs_diff": abs(fixed["objective"] - fixed_base["objective"]),
                "fixed_policy_agrees": agree(fixed["objective"], fixed_base["objective"]),
                "recovered_feasible_in_F0": None if audit is None else audit["feasible"],
                "recovered_objective_in_F0": None if audit is None else audit["objective_original_model"],
                "recovered_objective_matches": None if audit is None else agree(audit["objective_original_model"], record["objective"]),
                "fractional_passenger_values_before_recovery": None if not recovery or "passengers" not in recovery
                    else sum(x["fractional_values_before"] for x in recovery["passengers"]["scenarios"].values()),
                "implied_values_changed": None if not recovery or "implied" not in recovery
                    else sum(recovery["implied"]["changed"].values()),
                "recovery_seconds": None if not recovery else round(recovery["seconds"], 4),
                "F0_unserved_passengers": unserved_total,
                "F0_binding_seat_departures": seats_binding,
            }
            rows.append(row)
            details[case][tag] = {"record": record, "fixed": fixed, "recovery": recovery,
                                  "audit": None if audit is None else {k: audit[k] for k in audit if k != "losses"}}
            print(case, tag, row["status"], row["objective"], row["abs_diff_vs_F0"],
                  row["fixed_policy_abs_diff"], row["recovered_feasible_in_F0"], flush=True)

        L.write_json(OUT / "exactness_details.json", details)
        with open(L.HERE / "exactness_validation.csv", "w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

    failures = [r for r in rows if r["formulation"] != "F0" and not (
        r["optimum_agrees"] and r["fixed_policy_agrees"] and r["recovered_feasible_in_F0"]
        and r["recovered_objective_matches"] and r["status"] == "Optimal")]
    print("cases", len(CASES), "rows", len(rows), "failures", len(failures))
    L.write_json(OUT / "exactness_summary.json", {
        "cases": len(CASES), "rows": len(rows), "failures": failures,
        "tolerance": {"absolute": ABS_TOL, "relative": REL_TOL},
        "mip_rel_gap": 0.0, "threads": THREADS, "time_limit": TIME_LIMIT,
    })


if __name__ == "__main__":
    main()
