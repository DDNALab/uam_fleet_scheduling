"""
Shared helpers for the computational-improvement experiments.

* instance construction for the full preset, reusing the scenario pickles of
  results_Yu/full_scale_tests where they exist and checking their identity;
* model construction with the exact options of aggregated_model;
* integer/continuous counts by variable block;
* solving through stochastic_model.solve_model (HiGHS only);
* verification of a (recovered) solution against the ORIGINAL formulation.
"""

import gzip
import hashlib
import json
import pickle
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SRC = ROOT / "src"
FULL = ROOT / "results_Yu" / "full_scale_tests"

if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import pulp  # noqa: E402

from config import build_preset_parameters  # noqa: E402
from demand_model import build_baseline_demand  # noqa: E402
from experiment_runner import build_spatial_demand  # noqa: E402
from model_builder import build_model_input  # noqa: E402
from scenario_generator import generate_scenarios  # noqa: E402
from scenario_reduction import reduce_scenarios  # noqa: E402
from aggregated_model import (  # noqa: E402
    add_constraints_and_objective,
    build_aggregated_model,
    resolve_options,
)
from stochastic_model import solve_model  # noqa: E402

# The full-scale harness module is also called experiment_runner; import its
# helpers by path so they do not shadow src/experiment_runner.
import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location("fs_harness", FULL / "experiment_runner.py")
fs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fs)


# ============================================================
# JSON helpers
# ============================================================

def _default(value):
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, set):
        return sorted(value)
    return str(value)


def write_json(path, payload):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, default=_default), encoding="utf-8")


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


# ============================================================
# Instance construction
# ============================================================

def scenario_fingerprint(scenarios, with_probability=False):
    digest = hashlib.sha256(fs.scenario_fingerprint(scenarios).encode())
    if with_probability:
        for s in scenarios:
            digest.update(("%d:%.15f;" % (int(s.id), float(s.probability))).encode())
    return digest.hexdigest()


def load_pickle(path):
    with gzip.open(path, "rb") as handle:
        return pickle.load(handle)


def save_pickle(path, payload):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wb") as handle:
        pickle.dump(payload, handle, protocol=pickle.HIGHEST_PROTOCOL)


def build_instance(seed=60, raw_count=50, retained=10, no_reduction=False,
                   raw_set=None, preset="full", overrides=None, verbose=False):
    """
    Build the model input of one full-scale instance.

    Demand and scenarios are generated exactly as in src/experiment_runner
    (np.random.seed(seed), generate_scenarios(seed), reduce_scenarios). If
    ``raw_set`` is given it replaces the generated ensemble (after a
    fingerprint check by the caller). Returns a dict.
    """
    timings = {}
    started = time.perf_counter()

    params = {"seed": int(seed), "raw_scenarios": int(raw_count),
              "optimization_scenarios": int(retained)}
    params.update(overrides or {})
    parameters = build_preset_parameters(preset, **params)
    destinations = list(parameters["destinations"])

    np.random.seed(int(parameters["seed"]))
    od_table, profile = build_spatial_demand(parameters)
    baseline = build_baseline_demand(
        od_table=od_table, profile=profile,
        total_passengers=parameters["total_passengers"],
        booking_share=parameters["booking_share"],
        destinations=destinations, n_periods=None,
        bin_size=parameters["bin_size"],
        horizon_start=parameters["horizon"]["start"],
        vertiports=parameters["vertiports"],
    )
    timings["demand_seconds"] = time.perf_counter() - started

    t0 = time.perf_counter()
    if raw_set is not None:
        raw = list(raw_set)
    else:
        raw = generate_scenarios(baseline, n_scenarios=parameters["raw_scenarios"],
                                 seed=parameters["seed"], parameters=parameters)
    timings["scenario_generation_seconds"] = time.perf_counter() - t0

    t0 = time.perf_counter()
    if no_reduction:
        reduced = list(raw)
        for s in reduced:
            s.stratum = "raw"
            s.represents = [int(s.id)]
        parameters["optimization_scenarios"] = len(reduced)
    else:
        reduced = reduce_scenarios(raw, target_size=parameters["optimization_scenarios"],
                                   parameters=parameters, booked=baseline["booked"])
    timings["scenario_reduction_seconds"] = time.perf_counter() - t0

    t0 = time.perf_counter()
    model_input = build_model_input(reduced, baseline=baseline, parameters=parameters,
                                    destinations=destinations)
    timings["model_input_seconds"] = time.perf_counter() - t0
    timings["instance_total_seconds"] = time.perf_counter() - started

    return {
        "parameters": parameters,
        "baseline": baseline,
        "raw": raw,
        "reduced": reduced,
        "model_input": model_input,
        "timings": timings,
    }


def scenario_identity(reduced_a, reduced_b):
    """Compare two retained sets: ids, probabilities and realized quantities."""
    ids_a = [int(s.id) for s in reduced_a]
    ids_b = [int(s.id) for s in reduced_b]
    probs_a = [float(s.probability) for s in reduced_a]
    probs_b = [float(s.probability) for s in reduced_b]
    return {
        "ids_equal": ids_a == ids_b,
        "ids": ids_a,
        "max_probability_difference": (
            max(abs(a - b) for a, b in zip(probs_a, probs_b)) if ids_a == ids_b else None
        ),
        "realizations_sha256_equal": fs.scenario_fingerprint(reduced_a) == fs.scenario_fingerprint(reduced_b),
        "sha256": fs.scenario_fingerprint(reduced_a),
    }


# ============================================================
# Model construction and block counts
# ============================================================

#: Variable-name prefix -> manuscript block label.
BLOCKS = {
    "InitialFleet": "x0 initial ready fleet",
    "PlannedDepartures": "n planned departures",
    "ChargingReservation": "b charger reservation",
    "BookingProtection": "q booking protection",
    "DeployedInitialFleet": "A0 deployed initial fleet",
    "GroupCharge": "chi group-start flow",
    "DurationStart": "w duration-start count",
    "Flights": "f realized departures",
    "BookedFlow": "yB booked allocation",
    "OndemandFlow": "yO on-demand allocation",
    "UnservedBooked": "etaB unserved booked",
    "UnservedOndemand": "etaO unserved on-demand",
    "UnservedBookedTotal": "UB unserved booked total",
    "UnservedOndemandTotal": "UO unserved on-demand total",
    "ChargeCompletions": "C charge completions",
    "DepartureTotal": "D departure totals",
    "EmergencyCharge": "b+ emergency charging",
    "AddedDepartures": "v+ added departures",
    "CancelledDepartures": "v- cancelled departures",
    "ServiceLoss": "L service loss",
    "CVaRExcess": "rho CVaR excess",
    "CVaR": "zeta VaR",
}


def block_of(variable_name):
    prefix = variable_name.split("_")[0]
    if variable_name.startswith("UnservedBookedTotal"):
        prefix = "UnservedBookedTotal"
    elif variable_name.startswith("UnservedOndemandTotal"):
        prefix = "UnservedOndemandTotal"
    return prefix


def block_counts(model):
    counts = {}
    for v in model.variables():
        block = block_of(v.name)
        row = counts.setdefault(block, {"block": BLOCKS.get(block, block),
                                        "integer": 0, "continuous": 0})
        row["integer" if v.cat == pulp.LpInteger else "continuous"] += 1
    return counts


def model_size(model):
    variables = model.variables()
    integer = sum(1 for v in variables if v.cat == pulp.LpInteger)
    nonzeros = sum(len(c) for c in model.constraints.values())
    return {
        "variables": len(variables),
        "integer_variables": integer,
        "continuous_variables": len(variables) - integer,
        "constraints": len(model.constraints),
        "nonzeros": nonzeros,
    }


def build_model(model_input, options=None):
    t0 = time.perf_counter()
    model_data = build_aggregated_model(model_input, options=options)
    t1 = time.perf_counter()
    model = add_constraints_and_objective(model_data)
    t2 = time.perf_counter()
    return model_data, model, {
        "variables_seconds": t1 - t0,
        "constraints_seconds": t2 - t1,
        "construction_seconds": t2 - t0,
    }


def values_by_name(model):
    return {v.name: (0.0 if v.varValue is None else float(v.varValue)) for v in model.variables()}


# ============================================================
# Verification against the ORIGINAL formulation
# ============================================================

def verify_against_original(model_input, values, tolerance=1e-6):
    """
    Load ``values`` ({name: value}) into the original aggregated formulation
    and check every row, bound and integrality requirement.

    The passenger-flow totals (UnservedBookedTotal/UnservedOndemandTotal) do
    not exist in the original model and are ignored. Returns the audit plus
    the original-model objective and the objective with zeta/rho re-set to
    the empirical VaR/CVaR of the realized losses.
    """
    from warm_start import audit_start, empirical_cvar

    data, model, _ = build_model(model_input, options=None)
    audit = audit_start(model, values, tolerance=tolerance)

    ids = list(data["scenarios"])
    probabilities = [float(data["scenarios"][s]["probability"]) for s in ids]
    losses = [float(data["variables"]["loss"][s].varValue) for s in ids]
    alpha = float(data["parameters"]["cvar"]["alpha"])
    var, cvar, excess = empirical_cvar(losses, probabilities, alpha)
    reconciled = dict(values)
    reconciled[data["zeta"].name] = var
    for s, e in zip(ids, excess):
        reconciled[data["variables"]["rho"][s].name] = e
    audit_reconciled = audit_start(model, reconciled, tolerance=tolerance)

    audit["objective_original_model"] = audit.pop("objective")
    audit["objective_cvar_reconciled"] = audit_reconciled["objective"]
    audit["reconciled_feasible"] = audit_reconciled["feasible"]
    audit["var"] = var
    audit["cvar"] = cvar
    audit["losses"] = dict(zip(map(str, ids), losses))
    return audit


def solve(model, time_limit, gap, threads, log_path=None, start=None, highs_options=None):
    t0 = time.perf_counter()
    result = solve_model(
        model, solver="highs", time_limit=time_limit, gap_rel=gap,
        threads=threads, log_path=None if log_path is None else str(log_path),
        verbose=False, highs_start=start, highs_options=highs_options,
    )
    result["wall_seconds"] = time.perf_counter() - t0
    return result


def parse_log(path):
    return fs.parse_highs_log(path)


MemorySampler = fs.MemorySampler
