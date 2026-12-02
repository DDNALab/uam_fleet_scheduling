"""
Full-scale computational scalability tests T1-T4.

Run from the repository root with the project virtual environment::

    python results_Yu/full_scale_tests/experiment_runner.py verify
    python results_Yu/full_scale_tests/experiment_runner.py run T1
    python results_Yu/full_scale_tests/experiment_runner.py run T2
    python results_Yu/full_scale_tests/experiment_runner.py run T3
    python results_Yu/full_scale_tests/experiment_runner.py run T4
    python results_Yu/full_scale_tests/experiment_runner.py consolidate

``all`` runs verify, T1-T4 (sequentially, one subprocess each) and consolidate.

Each ``run`` drives the ordinary ``src/experiment_runner.run_experiment`` with
``--preset full`` settings, so the model, scenarios and reduction are exactly
what ``python run_experiment.py --preset full ...`` builds. This script only
adds instrumentation: per-experiment output folders, the HiGHS log, memory
sampling, scenario diagnostics, operational metrics and an independent
feasibility check of the returned solution. It never changes the formulation,
the scenario probabilities or the solver settings between experiments.

An experiment folder that already holds ``run_summary.json`` is never
overwritten; pass ``--force`` to rerun it deliberately.
"""

import argparse
import contextlib
import copy
import csv
import ctypes
import gzip
import hashlib
import io
import json
import math
import os
import pickle
import platform
import re
import subprocess
import sys
import threading
import time
import traceback
from datetime import datetime
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SRC = ROOT / "src"

if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import config  # noqa: E402


# ============================================================
# Experiment design (fixed; see README.md)
# ============================================================

PRESET = "full"
FORMULATION = "aggregated"
SOLVER = "highs"
TIME_LIMIT = 3600.0
GAP = 0.05
#: Explicit HiGHS thread count, identical for every experiment. 16 is the
#: scheduler size HiGHS chooses by itself on the test machine (16 physical
#: cores), so pinning it fixes the setting without tuning it.
THREADS = 16

EXPERIMENTS = {
    "T1": {"raw": 30, "retained": 4, "seed": 60, "reduce": True},
    "T2": {"raw": 30, "retained": 4, "seed": 61, "reduce": True},
    "T3": {"raw": 50, "retained": 10, "seed": 60, "reduce": True},
    "T4": {"raw": 50, "retained": 50, "seed": 60, "reduce": False, "reuse_from": "T3"},
}

ORDER = ("T1", "T2", "T3", "T4")

#: Output root per solver. HiGHS results live next to this script; the
#: Gurobi comparison runs go to a sibling folder so neither overwrites the other.
OUTPUT_ROOTS = {
    "highs": HERE,
    "gurobi": HERE.parent / "full_scale_tests_gurobi",
}
OUT = OUTPUT_ROOTS[SOLVER]


def configure(solver):
    """Select the solver (and with it the output folder) for this process."""
    global SOLVER, OUT
    SOLVER = solver
    OUT = OUTPUT_ROOTS[solver]
    OUT.mkdir(parents=True, exist_ok=True)


def out_rel():
    return OUT.relative_to(ROOT).as_posix()


def cli_command(name):
    """The equivalent ``run_experiment.py`` command for an experiment."""
    spec = EXPERIMENTS[name]
    parts = [
        "python run_experiment.py --preset full --formulation aggregated --solver %s" % SOLVER,
        "--raw-scenarios %d" % spec["raw"],
        "--optimization-scenarios %d" % spec["retained"],
        "--seed %d" % spec["seed"],
        "--time-limit %d --gap %.2f --threads %d --export" % (TIME_LIMIT, GAP, THREADS),
    ]
    if not spec["reduce"]:
        parts.append("--no-reduction")
    parts.append("--output-dir %s/%s" % (out_rel(), name))
    parts.append("--solver-log %s/%s/solver.log" % (out_rel(), name))
    return " ".join(parts)


# ============================================================
# Small utilities
# ============================================================

def write_json(path, payload):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, default=_json_default), encoding="utf-8")
    return path


def _json_default(value):
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, (set, tuple)):
        return list(value)
    return str(value)


def wmean(values, weights):
    values = np.asarray(values, dtype=float)
    weights = np.asarray(weights, dtype=float)
    return float(np.sum(weights * values) / np.sum(weights))


def wstd(values, weights):
    values = np.asarray(values, dtype=float)
    weights = np.asarray(weights, dtype=float)
    mean = wmean(values, weights)
    return float(math.sqrt(np.sum(weights * (values - mean) ** 2) / np.sum(weights)))


def wcorr(x, y, weights):
    sx, sy = wstd(x, weights), wstd(y, weights)
    if sx <= 0 or sy <= 0:
        return None
    mx, my = wmean(x, weights), wmean(y, weights)
    weights = np.asarray(weights, dtype=float)
    cov = float(np.sum(weights * (np.asarray(x) - mx) * (np.asarray(y) - my)) / np.sum(weights))
    return cov / (sx * sy)


# ============================================================
# Memory (Windows: kernel counters; elsewhere: resource)
# ============================================================

class _PMC(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.c_ulong),
        ("PageFaultCount", ctypes.c_ulong),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def memory_mb():
    """Current and peak working set / private bytes of this process, in MB."""
    if os.name == "nt":
        counters = _PMC()
        counters.cb = ctypes.sizeof(counters)
        kernel32 = ctypes.windll.kernel32
        kernel32.GetCurrentProcess.restype = ctypes.c_void_p
        psapi = ctypes.windll.psapi
        psapi.GetProcessMemoryInfo.argtypes = [
            ctypes.c_void_p, ctypes.POINTER(_PMC), ctypes.c_ulong,
        ]
        psapi.GetProcessMemoryInfo(
            kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.cb
        )
        mb = 1024.0 * 1024.0
        return {
            "working_set_mb": counters.WorkingSetSize / mb,
            "peak_working_set_mb": counters.PeakWorkingSetSize / mb,
            "private_mb": counters.PagefileUsage / mb,
            "peak_private_mb": counters.PeakPagefileUsage / mb,
        }
    import resource  # pragma: no cover - non-Windows

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    return {"peak_working_set_mb": peak}


class MemorySampler:
    """
    Samples this process's memory every ``interval`` seconds.

    The kernel peak counters are exact regardless of sampling. The time series
    can have gaps while a C extension holds the GIL (e.g. inside the HiGHS
    solve), which is why the peak is read from the counters, not the series.
    """

    def __init__(self, interval=2.0):
        self.interval = interval
        self.samples = []
        self._stop = threading.Event()
        self._started = time.perf_counter()
        self._thread = threading.Thread(target=self._loop, daemon=True)

    def _loop(self):
        while not self._stop.is_set():
            try:
                reading = memory_mb()
                reading["t"] = time.perf_counter() - self._started
                self.samples.append(reading)
            except Exception:  # pragma: no cover
                pass
            self._stop.wait(self.interval)

    def start(self):
        self._thread.start()
        return self

    def stop(self):
        self._stop.set()
        self._thread.join(timeout=5)
        return self.samples


# ============================================================
# Environment
# ============================================================

def environment_info():
    info = {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor_id": platform.processor(),
        "logical_cpus": os.cpu_count(),
    }

    try:
        from importlib.metadata import version

        for package in ("highspy", "gurobipy", "pulp", "numpy", "pandas", "geopandas"):
            try:
                info[package] = version(package)
            except Exception:  # package not installed
                info[package] = None
    except Exception:  # pragma: no cover
        pass

    if os.name == "nt":
        try:
            query = (
                "$c=Get-CimInstance Win32_Processor; $m=Get-CimInstance Win32_ComputerSystem; "
                "$o=Get-CimInstance Win32_OperatingSystem; "
                "'{0}|{1}|{2}|{3}|{4} {5}' -f $c.Name,$c.NumberOfCores,"
                "$c.NumberOfLogicalProcessors,$m.TotalPhysicalMemory,$o.Caption,$o.Version"
            )
            output = subprocess.run(
                ["powershell", "-NoProfile", "-Command", query],
                capture_output=True, text=True, timeout=60,
            ).stdout.strip()
            name, cores, logical, ram, os_name = output.split("|")
            info.update(
                {
                    "cpu_model": name.strip(),
                    "physical_cores": int(cores),
                    "logical_processors": int(logical),
                    "ram_gb": round(int(ram) / 1024 ** 3, 1),
                    "os": os_name.strip(),
                }
            )
        except Exception as error:  # pragma: no cover
            info["cpu_query_error"] = str(error)

    try:
        info["git_commit"] = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True
        ).stdout.strip()
        info["git_dirty"] = bool(
            subprocess.run(
                ["git", "status", "--porcelain", "src", "run_experiment.py"],
                cwd=ROOT, capture_output=True, text=True,
            ).stdout.strip()
        )
    except Exception:  # pragma: no cover
        pass

    return info


# ============================================================
# Scenario fingerprints, storage and diagnostics
# ============================================================

def scenario_fingerprint(scenarios):
    """SHA-256 over every realized quantity of a raw ensemble (not probabilities)."""
    digest = hashlib.sha256()
    for scenario in scenarios:
        digest.update(str(int(scenario.id)).encode())
        for key in sorted(scenario.ondemand_demand):
            digest.update(("%s|%s|%d;" % (key[0], key[1], scenario.ondemand_demand[key])).encode())
        digest.update(np.asarray(scenario.arrival_counts, dtype=np.int64).tobytes())
        for aircraft in scenario.aircraft:
            digest.update(
                (
                    "%d|%.12f|%d|%.12f;"
                    % (
                        aircraft.arrival_period,
                        aircraft.initial_soc,
                        aircraft.duration,
                        aircraft.energy,
                    )
                ).encode()
            )
    return digest.hexdigest()


def save_scenarios(path, scenarios):
    with gzip.open(path, "wb") as handle:
        pickle.dump(list(scenarios), handle, protocol=pickle.HIGHEST_PROTOCOL)


def load_scenarios(path):
    with gzip.open(path, "rb") as handle:
        return pickle.load(handle)


def per_scenario_metrics(scenario, booked, periods):
    """Exogenous per-scenario quantities used by the diagnostics."""
    by_period_demand = np.zeros(len(periods))
    index = {t: i for i, t in enumerate(periods)}
    for (t, _), value in booked.items():
        if t in index:
            by_period_demand[index[t]] += value
    for (t, _), value in scenario.ondemand_demand.items():
        if t in index:
            by_period_demand[index[t]] += value
    arrivals = np.asarray(scenario.arrival_counts, dtype=float)
    socs = [a.initial_soc for a in scenario.aircraft]
    durations = [a.duration for a in scenario.aircraft]
    return {
        "id": int(scenario.id),
        "total_demand": float(by_period_demand.sum()),
        "ondemand": float(scenario.ondemand_total),
        "aircraft": int(len(scenario.aircraft)),
        "charging_workload": float(sum(durations)),
        "charging_energy_kwh": float(sum(a.energy for a in scenario.aircraft)),
        "soc_mean": float(np.mean(socs)) if socs else None,
        "soc_min": float(np.min(socs)) if socs else None,
        "soc_max": float(np.max(socs)) if socs else None,
        "duration_counts": {
            int(h): int(sum(1 for d in durations if d == h)) for h in sorted(set(durations))
        },
        "peak_period_demand": float(by_period_demand.max()),
        "peak_period_demand_period": int(periods[int(by_period_demand.argmax())]),
        "peak_period_arrivals": float(arrivals.max()) if arrivals.size else 0.0,
        "peak_period_arrivals_period": int(periods[int(arrivals.argmax())]) if arrivals.size else None,
        "_socs": socs,
    }


def distribution_diagnostics(scenarios, probabilities, booked, periods):
    """Weighted moments of one scenario distribution."""
    probabilities = np.asarray(probabilities, dtype=float)
    rows = [per_scenario_metrics(s, booked, periods) for s in scenarios]

    def column(key):
        return np.array([row[key] for row in rows], dtype=float)

    def moments(key):
        values = column(key)
        return {"mean": wmean(values, probabilities), "std": wstd(values, probabilities)}

    # Arrival SoC pooled over aircraft; each aircraft carries its scenario's
    # probability divided by nothing (expectation over the scenario distribution).
    soc_values = np.concatenate([np.asarray(r["_socs"], dtype=float) for r in rows]) if rows else np.zeros(0)
    soc_weights = np.concatenate(
        [np.full(len(r["_socs"]), p) for r, p in zip(rows, probabilities)]
    ) if rows else np.zeros(0)

    durations = sorted({h for r in rows for h in r["duration_counts"]})
    expected_counts = {
        int(h): float(sum(p * r["duration_counts"].get(h, 0) for r, p in zip(rows, probabilities)))
        for h in durations
    }
    total_expected = sum(expected_counts.values()) or 1.0

    for row in rows:
        row.pop("_socs")

    return {
        "scenarios": len(rows),
        "probabilities": [float(p) for p in probabilities],
        "max_probability": float(probabilities.max()),
        "min_probability": float(probabilities.min()),
        "effective_scenarios": float(1.0 / np.sum(probabilities ** 2)),
        "total_demand": moments("total_demand"),
        "ondemand_demand": moments("ondemand"),
        "incoming_aircraft": moments("aircraft"),
        "charging_workload_unit_periods": moments("charging_workload"),
        "charging_energy_kwh": moments("charging_energy_kwh"),
        "arrival_soc": {
            "mean": wmean(soc_values, soc_weights) if soc_values.size else None,
            "std": wstd(soc_values, soc_weights) if soc_values.size else None,
            "min": float(soc_values.min()) if soc_values.size else None,
            "max": float(soc_values.max()) if soc_values.size else None,
        },
        "charging_duration_expected_counts": expected_counts,
        "charging_duration_shares": {h: c / total_expected for h, c in expected_counts.items()},
        "peak_period_demand": moments("peak_period_demand"),
        "peak_period_arrivals": moments("peak_period_arrivals"),
        "corr_demand_aircraft": wcorr(column("total_demand"), column("aircraft"), probabilities),
        "corr_demand_charging_workload": wcorr(
            column("total_demand"), column("charging_workload"), probabilities
        ),
        "per_scenario": rows,
    }


def compare_distributions(raw, retained):
    """Relative change of the retained distribution against the raw one."""
    out = {}
    for key in (
        "total_demand", "ondemand_demand", "incoming_aircraft",
        "charging_workload_unit_periods", "peak_period_demand", "peak_period_arrivals",
    ):
        r, k = raw[key], retained[key]
        out[key] = {
            "raw_mean": r["mean"], "retained_mean": k["mean"],
            "mean_change_pct": 100.0 * (k["mean"] - r["mean"]) / r["mean"] if r["mean"] else None,
            "raw_std": r["std"], "retained_std": k["std"],
            "std_ratio": k["std"] / r["std"] if r["std"] else None,
            "mean_shift_in_raw_sd": (k["mean"] - r["mean"]) / r["std"] if r["std"] else None,
        }
    for key in ("corr_demand_aircraft", "corr_demand_charging_workload"):
        out[key] = {"raw": raw[key], "retained": retained[key]}
    out["arrival_soc_mean"] = {"raw": raw["arrival_soc"]["mean"], "retained": retained["arrival_soc"]["mean"]}
    out["charging_duration_shares"] = {
        "raw": raw["charging_duration_shares"], "retained": retained["charging_duration_shares"],
    }
    return out


# ============================================================
# HiGHS log parsing
# ============================================================

_ROW = re.compile(
    r"^\s*(?P<src>[A-Za-z])?\s+(?P<nodes>\d+\.?\d*[kMG]?)\s+(?P<queue>\d+\.?\d*[kMG]?)\s+"
    r"(?P<leaves>\d+\.?\d*[kMG]?)\s+(?P<expl>[\d.]+%)\s+(?P<bound>\S+)\s+(?P<sol>\S+)\s+"
    r"(?P<gap>\S+)\s+.*?(?P<time>[\d.]+)s\s*$"
)


def _number(token):
    token = token.strip()
    if token.lower() in {"inf", "-inf", "+inf"}:
        return None
    scale = {"k": 1e3, "M": 1e6, "G": 1e9}.get(token[-1], 1.0) if token else 1.0
    if scale != 1.0:
        token = token[:-1]
    try:
        return float(token) * scale
    except ValueError:
        return None


def parse_highs_log(path):
    """Presolve dimensions, thread line, B&B trace and the final report."""
    path = Path(path)
    if not path.exists():
        return {"available": False}

    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    parsed = {"available": True, "trace": []}

    match = re.search(r"MIP has (\d+) rows; (\d+) cols; (\d+) nonzeros; (\d+) integer variables \((\d+) binary\)", text)
    if match:
        parsed["original"] = dict(zip(("rows", "cols", "nonzeros", "integer", "binary"), map(int, match.groups())))

    match = re.search(r"Presolve reductions: rows (\d+)\((-?\d+)\); columns (\d+)\((-?\d+)\); nonzeros (\d+)\((-?\d+)\)", text)
    if match:
        values = list(map(int, match.groups()))
        parsed["presolved"] = {
            "rows": values[0], "rows_removed": -values[1],
            "cols": values[2], "cols_removed": -values[3],
            "nonzeros": values[4], "nonzeros_removed": -values[5],
        }

    match = re.search(
        r"(\d+) cols \((\d+) binary, (\d+) integer, (\d+) implied int\., (\d+) continuous", text
    )
    if match:
        parsed["presolved_types"] = dict(
            zip(("cols", "binary", "integer", "implied_integer", "continuous"), map(int, match.groups()))
        )

    match = re.search(r"Thread count:.*", text)
    if match:
        parsed["thread_line"] = match.group(0).strip()

    in_table = False
    for line in lines:
        if line.startswith("Src  Proc."):
            in_table = True
            continue
        if in_table and line.startswith("Solving report"):
            in_table = False
            continue
        if not in_table:
            continue
        row = _ROW.match(line)
        if not row:
            continue
        bound = _number(row.group("bound"))
        sol = _number(row.group("sol"))
        gap = row.group("gap")
        parsed["trace"].append(
            {
                "source": row.group("src") or "",
                "nodes": _number(row.group("nodes")),
                "time_s": float(row.group("time")),
                # HiGHS minimizes the negated profit; flip back to our sense.
                "best_bound": None if bound is None else -bound,
                "incumbent": None if sol is None else -sol,
                "gap_pct": None if gap.lower() == "inf" else _number(gap.rstrip("%")),
            }
        )

    first = next((row for row in parsed["trace"] if row["incumbent"] is not None), None)
    parsed["time_to_first_incumbent_s"] = None if first is None else first["time_s"]
    parsed["first_incumbent"] = None if first is None else first["incumbent"]

    report = text.split("Solving report", 1)[1] if "Solving report" in text else ""
    if report:
        def grab(pattern, cast=float):
            found = re.search(pattern, report)
            return cast(found.group(1)) if found else None

        parsed["report"] = {
            "status": grab(r"Status\s+(.+)", str),
            "primal_bound_min_sense": grab(r"Primal bound\s+(\S+)", _number),
            "dual_bound_min_sense": grab(r"Dual bound\s+(\S+)", _number),
            "gap": grab(r"Gap\s+(.+)", str),
            "timing_total_s": grab(r"Timing\s+([\d.]+)"),
            "presolve_s": grab(r"([\d.]+) \(Presolve\)"),
            "solve_s": grab(r"([\d.]+) \(Solve\)"),
            "postsolve_s": grab(r"([\d.]+) \(Postsolve\)"),
            "nodes": grab(r"Nodes\s+(\d+)", int),
            "lp_iterations": grab(r"LP iterations\s+(\d+)", int),
        }
        if parsed["report"]["status"]:
            parsed["report"]["status"] = parsed["report"]["status"].strip()
    else:
        parsed["report"] = None
        parsed["log_tail"] = lines[-20:]

    return parsed


#: Gurobi B&B table row: optional marker (H heuristic, * new incumbent at a
#: node), explored/unexplored counts, then the last five columns
#: Incumbent, BestBd, Gap, It/Node, Time.
_GRB_ROW = re.compile(
    r"^(?P<src>[H*])?\s*(?P<expl>\d+)\s+(?P<unexpl>\d+)\s.*?"
    r"(?P<inc>\S+)\s+(?P<bd>\S+)\s+(?P<gap>\S+)\s+(?P<itn>\S+)\s+(?P<time>\d+)s\s*$"
)


def _grb_number(token):
    token = token.strip().rstrip("%")
    if token in {"-", ""}:
        return None
    try:
        return float(token)
    except ValueError:
        return None


def parse_gurobi_log(path):
    """Same structure as :func:`parse_highs_log`, from a Gurobi log file.

    Gurobi prints a B&B row at least every ``DisplayInterval`` (default 5 s)
    and on every new incumbent, so times are whole seconds. The model is a
    maximization, so Gurobi's values are already in our sign convention.
    """
    path = Path(path)
    if not path.exists():
        return {"available": False}

    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    parsed = {"available": True, "trace": []}

    # A log file is appended to by every optimize() in the process; keep the
    # last full solve only (the booking screen solves with HiGHS, not here).
    marker = "Optimize a model with"
    if text.count(marker) > 1:
        text = marker + text.rsplit(marker, 1)[1]
        lines = text.splitlines()

    match = re.search(r"Optimize a model with (\d+) rows, (\d+) columns and (\d+) nonzeros", text)
    if match:
        rows, cols, nnz = map(int, match.groups())
        parsed["original"] = {"rows": rows, "cols": cols, "nonzeros": nnz}
    match = re.search(r"Variable types: (\d+) continuous, (\d+) integer \((\d+) binary\)", text)
    if match and parsed.get("original"):
        parsed["original"].update(dict(zip(("continuous", "integer", "binary"), map(int, match.groups()))))

    match = re.search(r"Presolved: (\d+) rows, (\d+) columns, (\d+) nonzeros", text)
    if match:
        rows, cols, nnz = map(int, match.groups())
        original = parsed.get("original") or {}
        parsed["presolved"] = {
            "rows": rows, "rows_removed": original.get("rows", rows) - rows,
            "cols": cols, "cols_removed": original.get("cols", cols) - cols,
            "nonzeros": nnz, "nonzeros_removed": original.get("nonzeros", nnz) - nnz,
        }
        after = text.split(match.group(0), 1)[1]
        types = re.search(r"Variable types: (\d+) continuous, (\d+) integer \((\d+) binary\)", after)
        if types:
            continuous, integer, binary = map(int, types.groups())
            parsed["presolved_types"] = {
                "cols": cols, "binary": binary, "integer": integer - binary,
                "implied_integer": None, "continuous": continuous,
            }

    match = re.search(r"Thread count was (\d+) \(of (\d+) available processors\)", text)
    if match:
        parsed["thread_line"] = match.group(0)
    else:
        match = re.search(r"Thread count: .*", text)
        if match:
            parsed["thread_line"] = match.group(0).strip()

    match = re.search(r"Root relaxation: objective (\S+), (\d+) iterations, ([\d.]+) seconds", text)
    root = None
    if match:
        root = {"objective": _grb_number(match.group(1)), "iterations": int(match.group(2)),
                "seconds": float(match.group(3))}

    in_table = False
    for line in lines:
        if line.strip().startswith("Expl Unexpl"):
            in_table = True
            continue
        if in_table and (line.startswith("Cutting planes") or line.startswith("Explored")):
            in_table = False
            continue
        if not in_table:
            continue
        row = _GRB_ROW.match(line)
        if not row:
            continue
        parsed["trace"].append({
            "source": row.group("src") or "",
            "nodes": float(row.group("expl")),
            "time_s": float(row.group("time")),
            "best_bound": _grb_number(row.group("bd")),
            "incumbent": _grb_number(row.group("inc")),
            "gap_pct": _grb_number(row.group("gap")),
        })

    first = next((row for row in parsed["trace"] if row["incumbent"] is not None), None)
    parsed["time_to_first_incumbent_s"] = None if first is None else first["time_s"]
    parsed["first_incumbent"] = None if first is None else first["incumbent"]
    heuristic = re.search(r"Found heuristic solution: objective (\S+)", text)
    parsed["first_heuristic_solution_before_bnb"] = None if heuristic is None else _grb_number(heuristic.group(1))

    def grab(pattern, cast=float):
        found = re.search(pattern, text)
        return cast(found.group(1)) if found else None

    explored = re.search(r"Explored (\d+) nodes \((\d+) simplex iterations\) in ([\d.]+) seconds", text)
    best = re.search(r"Best objective (\S+), best bound (\S+), gap (\S+)", text)
    status = None
    for pattern, label in ((r"Optimal solution found", "Optimal (within MIPGap)"),
                           (r"Time limit reached", "Time limit reached"),
                           (r"Model is infeasible", "Infeasible"),
                           (r"Memory limit reached|Out of memory", "Memory limit")):
        if re.search(pattern, text):
            status = label
    parsed["report"] = {
        "status": status,
        "primal_bound": None if best is None else _grb_number(best.group(1)),
        "dual_bound": None if best is None else _grb_number(best.group(2)),
        "gap": None if best is None else best.group(3),
        "presolve_s": grab(r"Presolve time: ([\d.]+)s"),
        "root_relaxation": root,
        "nodes": None if explored is None else int(explored.group(1)),
        "lp_iterations": None if explored is None else int(explored.group(2)),
        "timing_total_s": None if explored is None else float(explored.group(3)),
    }
    if explored is None:
        parsed["log_tail"] = lines[-20:]
    return parsed


def parse_solver_log(path):
    return parse_gurobi_log(path) if SOLVER == "gurobi" else parse_highs_log(path)


def classify_termination(results, log):
    """Map raw solver facts (not PuLP's status) to the reporting categories."""
    info = (results or {}).get("solver_info") or {}
    if SOLVER == "gurobi":
        state = info.get("model_status")
        has_solution = (info.get("sol_count") or 0) > 0
        gap = info.get("mip_gap")
        if state == "OPTIMAL" and has_solution and gap is not None and gap <= 1e-6:
            return "proven_optimal"
        if state == "OPTIMAL" and has_solution and gap is not None and gap <= GAP + 1e-9:
            return "gap_target_met"
        if state == "TIME_LIMIT" and has_solution:
            return "time_limit_with_incumbent"
        if state == "TIME_LIMIT":
            return "time_limit_no_incumbent"
        if state == "MEM_LIMIT":
            return "memory_failure"
        if state in {"INFEASIBLE", "INF_OR_UNBD"}:
            return "infeasible"
        return "other_failure(%s)" % state
    status = info.get("model_status")
    has_solution = info.get("primal_solution_status") == 2
    gap = info.get("mip_gap")

    if status == "kOptimal" and has_solution and gap is not None and gap <= 1e-6:
        return "proven_optimal"
    if status == "kOptimal" and has_solution and gap is not None and gap <= GAP + 1e-9:
        return "gap_target_met"
    if status == "kTimeLimit" and has_solution:
        return "time_limit_with_incumbent"
    if status == "kTimeLimit":
        return "time_limit_no_incumbent"
    if status == "kMemoryLimit":
        return "memory_failure"
    if status in {"kInfeasible", "kUnboundedOrInfeasible"}:
        return "infeasible"
    return "other_failure(%s)" % status


# ============================================================
# Solution analysis (operational metrics and independent checks)
# ============================================================

def _v(variable):
    value = variable.value()
    return 0.0 if value is None else float(value)


def operational_results(model_data):
    """First-stage decisions, expected recourse outcomes and utilization."""
    from solution_export import build_summary, first_stage_costs, objective_breakdown, cvar_summary

    parameters = model_data["parameters"]
    variables = model_data["variables"]
    scenarios = model_data["scenarios"]
    periods = list(model_data["periods"])
    destinations = list(model_data["destinations"])
    L = len(periods)
    facilities = float(parameters["charging_facilities"])
    max_departures = float(parameters["max_departures"])
    seats = float(parameters["evtol_capacity"])
    eps = 1e-6

    x0 = _v(variables["x0"])
    n = {key: _v(var) for key, var in variables["n"].items()}
    b = {t: _v(var) for t, var in variables["b"].items()}

    planned_by_destination = {d: sum(n[d, t] for t in periods) for d in destinations}
    planned_by_period = {t: sum(n[d, t] for d in destinations) for t in periods}

    per_scenario = []
    period_series = {
        t: {"occupancy": 0.0, "departures": 0.0, "emergency": 0.0, "inventory": 0.0} for t in periods
    }

    for sid, scenario in scenarios.items():
        p = float(scenario["probability"])
        occupancy = {t: 0.0 for t in periods}
        for (duration, start), var in variables["duration_start"][sid].items():
            value = _v(var)
            for t in range(start, min(L, start + duration - 1) + 1):
                occupancy[t] += value
        departures = {k: _v(variables["departure_totals"][sid][k]) for k in periods}
        emergency = {t: _v(variables["emergency_capacity"][sid][t]) for t in periods}
        flights = sum(_v(v) for v in variables["flights"][sid].values())
        added = sum(_v(v) for v in variables["added_departures"][sid].values())
        cancelled = sum(_v(v) for v in variables["cancelled_departures"][sid].values())
        a0 = _v(variables["deployed_initial"][sid])
        charged = sum(_v(v) for v in variables["duration_start"][sid].values())
        served_b = sum(_v(v) for v in variables["booked_passengers"][sid].values())
        served_o = sum(_v(v) for v in variables["ondemand_passengers"][sid].values())
        unserved_b = sum(_v(v) for v in variables["unserved_booked"][sid].values())
        unserved_o = sum(_v(v) for v in variables["unserved_ondemand"][sid].values())
        aircraft = scenario["aircraft"]
        arrivals = {t: 0 for t in periods}
        for info in aircraft.values():
            arrivals[int(info["arrival_period"])] += 1

        cum_arrivals = 0.0
        cum_departures = 0.0
        inventory = {}
        for t in periods:
            cum_arrivals += arrivals[t]
            cum_departures += departures[t]
            inventory[t] = x0 + cum_arrivals - cum_departures

        reserved_used = sum(min(occupancy[t], b[t]) for t in periods)
        reserved_total = sum(b.values())

        row = {
            "scenario": sid,
            "probability": p,
            "realized_departures": sum(departures.values()),
            "flights": flights,
            "added_departures": added,
            "cancelled_departures": cancelled,
            "charged_incoming_aircraft": charged,
            "incoming_aircraft": len(aircraft),
            "initial_ready_used": a0,
            "emergency_unit_periods": sum(emergency.values()),
            "served_booked": served_b,
            "served_ondemand": served_o,
            "unserved_booked": unserved_b,
            "unserved_ondemand": unserved_o,
            "booked_demand": served_b + unserved_b,
            "ondemand_demand": served_o + unserved_o,
            "load_factor": (served_b + served_o) / (seats * flights) if flights > 0 else None,
            "charger_util_avg": float(np.mean([occupancy[t] / facilities for t in periods])),
            "charger_util_max": max(occupancy[t] / facilities for t in periods),
            "charger_binding_periods": sum(1 for t in periods if occupancy[t] >= facilities - eps),
            "reserved_capacity_util": reserved_used / reserved_total if reserved_total > 0 else None,
            "occupancy_beyond_reservation_unit_periods": sum(max(0.0, occupancy[t] - b[t]) for t in periods),
            "departure_util_avg": float(np.mean([departures[t] / max_departures for t in periods])),
            "departure_util_max": max(departures[t] / max_departures for t in periods),
            "departure_binding_periods": sum(1 for t in periods if departures[t] >= max_departures - eps),
            "aircraft_supply_util": (a0 + charged) / (x0 + len(aircraft)) if (x0 + len(aircraft)) > 0 else None,
            "incoming_charged_share": charged / len(aircraft) if aircraft else None,
            "initial_fleet_used_share": a0 / x0 if x0 > 0 else None,
            "peak_implied_inventory": max(inventory.values()),
            "peak_implied_inventory_period": max(inventory, key=inventory.get),
            "min_implied_inventory": min(inventory.values()),
        }
        per_scenario.append(row)
        for t in periods:
            period_series[t]["occupancy"] += p * occupancy[t]
            period_series[t]["departures"] += p * departures[t]
            period_series[t]["emergency"] += p * emergency[t]
            period_series[t]["inventory"] += p * inventory[t]

    def expected(key):
        values = [(r["probability"], r[key]) for r in per_scenario if r[key] is not None]
        if not values:
            return None
        total = sum(p for p, _ in values)
        return sum(p * v for p, v in values) / total

    summary = build_summary(model_data)
    risk = cvar_summary(model_data)
    _, components, expected_profit = objective_breakdown(model_data)
    first = first_stage_costs(model_data)

    exp = {key: expected(key) for key in (
        "realized_departures", "flights", "added_departures", "cancelled_departures",
        "charged_incoming_aircraft", "incoming_aircraft", "initial_ready_used",
        "emergency_unit_periods", "served_booked", "served_ondemand", "unserved_booked",
        "unserved_ondemand", "booked_demand", "ondemand_demand", "load_factor",
        "charger_util_avg", "charger_binding_periods", "reserved_capacity_util",
        "occupancy_beyond_reservation_unit_periods", "departure_util_avg",
        "departure_binding_periods", "aircraft_supply_util", "incoming_charged_share",
        "initial_fleet_used_share", "peak_implied_inventory",
    )}
    total_demand = (exp["booked_demand"] or 0) + (exp["ondemand_demand"] or 0)
    exp["booked_service_rate"] = exp["served_booked"] / exp["booked_demand"] if exp["booked_demand"] else None
    exp["ondemand_service_rate"] = exp["served_ondemand"] / exp["ondemand_demand"] if exp["ondemand_demand"] else None
    exp["total_service_rate"] = (exp["served_booked"] + exp["served_ondemand"]) / total_demand if total_demand else None
    exp["charger_binding_share"] = exp["charger_binding_periods"] / L
    exp["departure_binding_share"] = exp["departure_binding_periods"] / L

    return {
        "first_stage": {
            "initial_ready_fleet_x0": x0,
            "max_initial_fleet": parameters["max_initial_fleet"],
            "planned_departures_total": sum(n.values()),
            "planned_departures_by_destination": planned_by_destination,
            "planned_departures_by_period": planned_by_period,
            "planned_departure_capacity_binding_periods": sum(
                1 for t in periods if planned_by_period[t] >= max_departures - eps
            ),
            "reserved_charger_unit_periods": sum(b.values()),
            "reserved_charging_by_period": b,
            "costs": first,
        },
        "expected": exp,
        "maxima": {
            "charger_util_max": max(r["charger_util_max"] for r in per_scenario),
            "departure_util_max": max(r["departure_util_max"] for r in per_scenario),
            "peak_implied_inventory_max": max(r["peak_implied_inventory"] for r in per_scenario),
        },
        "objective_decomposition": {
            "expected_profit": expected_profit,
            "components": components,
            "first_stage_total": first["total"],
            "var": risk["var"],
            "cvar": risk["cvar"],
            "cvar_penalty": risk["penalty"],
            "recomputed_objective": summary["objective"],
        },
        "per_scenario": per_scenario,
        "period_series": {
            t: {
                "expected_charger_occupancy": s["occupancy"],
                "expected_physical_charger_util": s["occupancy"] / facilities,
                "reserved_units": b[t],
                "reserved_share_of_physical": b[t] / facilities,
                "expected_departures": s["departures"],
                "expected_departure_util": s["departures"] / max_departures,
                "planned_departures": planned_by_period[t],
                "expected_emergency_units": s["emergency"],
                "expected_implied_inventory": s["inventory"],
            }
            for t, s in period_series.items()
        },
    }


def verify_solution(model, model_data):
    """
    Independent feasibility checks of the returned solution.

    Part 1 re-evaluates every model row and variable bound/integrality.
    Part 2 rechecks the key physical rules from the *input data* rather than
    from the model rows, so a modeling slip would show up as a mismatch.
    """
    import pulp

    tol_abs = 1e-6
    violations = {}
    worst = {}
    rows_checked = 0

    for name, constraint in model.constraints.items():
        rows_checked += 1
        value = constraint.value()  # includes the constant
        if value is None:
            continue
        scale = max(1.0, abs(constraint.constant))
        excess = 0.0
        if constraint.sense == pulp.LpConstraintLE:
            excess = value
        elif constraint.sense == pulp.LpConstraintGE:
            excess = -value
        else:
            excess = abs(value)
        if excess > tol_abs * scale:
            family = re.match(r"[A-Za-z]+", name)
            family = family.group(0) if family else name
            violations[family] = violations.get(family, 0) + 1
            worst[family] = max(worst.get(family, 0.0), excess)

    bound_violations = 0
    integrality_violations = 0
    max_integrality = 0.0
    for variable in model.variables():
        value = variable.value()
        if value is None:
            continue
        if variable.lowBound is not None and value < variable.lowBound - 1e-6:
            bound_violations += 1
        if variable.upBound is not None and value > variable.upBound + 1e-6:
            bound_violations += 1
        if variable.cat == pulp.LpInteger:
            frac = abs(value - round(value))
            max_integrality = max(max_integrality, frac)
            if frac > 1e-5:
                integrality_violations += 1

    # ---- Part 2: checks from the input data ----------------------------
    parameters = model_data["parameters"]
    variables = model_data["variables"]
    periods = list(model_data["periods"])
    L = len(periods)
    destinations = model_data["destinations"]
    windows = model_data["structure"]["windows"]
    seats = float(parameters["evtol_capacity"])
    facilities = float(parameters["charging_facilities"])
    max_dep = float(parameters["max_departures"])
    booked_input = model_data["booked_demand"]
    issues = []

    def note(text):
        if len(issues) < 50:
            issues.append(text)

    x0 = _v(variables["x0"])
    n = {key: _v(var) for key, var in variables["n"].items()}
    b = {t: _v(var) for t, var in variables["b"].items()}
    q = {key: _v(var) for key, var in variables["protection"].items()}

    counters = {
        "passenger_balance": 0, "seat_capacity": 0, "charging_capacity": 0,
        "departure_capacity": 0, "cumulative_availability": 0,
        "charging_start_validity": 0, "booking_protection": 0, "commitment_link": 0,
    }

    for t in periods:
        if sum(n[d, t] for d in destinations) > max_dep + 1e-6:
            counters["departure_capacity"] += 1
            note("planned departures exceed hub limit in period %d" % t)
    for (r, d), count in booked_input.items():
        protected = sum(q.get((r, d, k), 0.0) for k in windows[r])
        if abs(protected - count) > 1e-6:
            counters["booking_protection"] += 1
            note("booking protection %s,%s: %.3f vs %d" % (r, d, protected, count))
    for d in destinations:
        for k in periods:
            protected = sum(q.get((r, d, k), 0.0) for r in periods if k in windows.get(r, []))
            if protected > seats * n[d, k] + 1e-6:
                counters["booking_protection"] += 1
                note("protected seats exceed planned seats %s,%d" % (d, k))

    for sid, scenario in model_data["scenarios"].items():
        groups = variables["groups"][sid]
        chi = variables["group_charge"][sid]
        w = variables["duration_start"][sid]

        # Charging starts: after arrival, finishing inside the horizon, never
        # more aircraft than the group holds; duration totals consistent.
        used = {}
        for (key, t), var in chi.items():
            value = _v(var)
            group = groups[key]
            if value > 1e-6 and (t < group["arrival"] or t + group["duration"] > L):
                counters["charging_start_validity"] += 1
                note("S%s group %s starts at %d" % (sid, key, t))
            used[key] = used.get(key, 0.0) + value
        for key, total in used.items():
            if total > groups[key]["N"] + 1e-6:
                counters["charging_start_validity"] += 1
                note("S%s group %s overused" % (sid, key))
        # group membership matches the scenario input
        input_count = len(scenario["aircraft"])
        if sum(g["N"] for g in groups.values()) != input_count:
            counters["charging_start_validity"] += 1
            note("S%s group sizes do not add up to the input aircraft" % sid)

        occupancy = {t: 0.0 for t in periods}
        completions = {t: 0.0 for t in periods}
        for (duration, start), var in w.items():
            value = _v(var)
            for t in range(start, min(L, start + duration - 1) + 1):
                occupancy[t] += value
            if start + duration <= L:
                completions[start + duration] += value
            elif value > 1e-6:
                counters["charging_start_validity"] += 1
        for t in periods:
            e = _v(variables["emergency_capacity"][sid][t])
            if occupancy[t] > b[t] + e + 1e-6 or b[t] + e > facilities + 1e-6:
                counters["charging_capacity"] += 1
                note("S%s charger capacity period %d" % (sid, t))

        flights = {key: _v(var) for key, var in variables["flights"][sid].items()}
        a0 = _v(variables["deployed_initial"][sid])
        if a0 > x0 + 1e-6:
            counters["cumulative_availability"] += 1
        cum_dep = cum_ready = 0.0
        for k in periods:
            dep = sum(flights[d, k] for d in destinations)
            if dep > max_dep + 1e-6:
                counters["departure_capacity"] += 1
                note("S%s departures exceed hub limit in %d" % (sid, k))
            cum_dep += dep
            cum_ready += completions[k]
            if cum_dep > a0 + cum_ready + 1e-6:
                counters["cumulative_availability"] += 1
                note("S%s cumulative departures exceed availability at %d" % (sid, k))
        for d in destinations:
            for k in periods:
                link = n[d, k] + _v(variables["added_departures"][sid][d, k]) - _v(
                    variables["cancelled_departures"][sid][d, k]
                )
                if abs(flights[d, k] - link) > 1e-6 or _v(
                    variables["cancelled_departures"][sid][d, k]
                ) > n[d, k] + 1e-6:
                    counters["commitment_link"] += 1

        # Passenger balance against the scenario's own input demand.
        yb = variables["booked_passengers"][sid]
        yo = variables["ondemand_passengers"][sid]
        ub = variables["unserved_booked"][sid]
        uo = variables["unserved_ondemand"][sid]
        boarding = {}
        for (r, d), count in booked_input.items():
            served = sum(_v(yb[r, d, k]) for k in windows[r] if (r, d, k) in yb)
            if abs(served + _v(ub[r, d]) - count) > 1e-6:
                counters["passenger_balance"] += 1
                note("S%s booked balance %s,%s" % (sid, r, d))
        for (r, d), count in scenario["ondemand_demand"].items():
            served = sum(_v(yo[r, d, k]) for k in windows[r] if (r, d, k) in yo)
            if abs(served + _v(uo[r, d]) - count) > 1e-6:
                counters["passenger_balance"] += 1
                note("S%s on-demand balance %s,%s" % (sid, r, d))
        for (r, d, k), var in list(yb.items()) + list(yo.items()):
            if k not in windows[r]:
                counters["passenger_balance"] += 1
            boarding[d, k] = boarding.get((d, k), 0.0) + _v(var)
        for (d, k), passengers in boarding.items():
            if passengers > seats * flights[d, k] + 1e-6:
                counters["seat_capacity"] += 1
                note("S%s seats exceeded %s,%d" % (sid, d, k))

    return {
        "model_rows_checked": rows_checked,
        "model_row_violations_by_family": violations,
        "model_row_worst_violation_by_family": worst,
        "variable_bound_violations": bound_violations,
        "integrality_violations": integrality_violations,
        "max_integrality_violation": max_integrality,
        "independent_check_violations": counters,
        "independent_check_notes": issues,
        "feasible": (
            not violations and bound_violations == 0 and integrality_violations == 0
            and not any(counters.values())
        ),
    }


# ============================================================
# Worker: one experiment
# ============================================================

def run_one(name, force=False, smoke_dir=None, smoke_time_limit=None):
    """
    Run one experiment. ``smoke_dir``/``smoke_time_limit`` exist only to test
    this harness end to end on a short budget in a scratch folder; reported
    experiments never use them.
    """
    global TIME_LIMIT
    if smoke_time_limit is not None:
        TIME_LIMIT = float(smoke_time_limit)
    spec = EXPERIMENTS[name]
    out = OUT / name if smoke_dir is None else Path(smoke_dir) / name
    if (out / "run_summary.json").exists() and not force:
        raise SystemExit(
            "%s already has results (%s); refusing to overwrite. Use --force to rerun."
            % (name, out / "run_summary.json")
        )
    out.mkdir(parents=True, exist_ok=True)

    from experiment_runner import run_experiment

    started_at = datetime.now().isoformat(timespec="seconds")
    sampler = MemorySampler().start()
    wall_started = time.perf_counter()

    overrides = dict(
        raw_scenarios=spec["raw"],
        optimization_scenarios=spec["retained"],
        seed=spec["seed"],
        solver={"time_limit": TIME_LIMIT, "gap_rel": GAP},
    )
    effective = config.build_preset_parameters(PRESET, **overrides)
    write_json(out / "effective_config.json", {
        "experiment": name,
        "spec": spec,
        "equivalent_command": cli_command(name),
        "formulation": FORMULATION,
        "solver": SOLVER,
        "threads": THREADS,
        "scenario_reduction": "tail-preserving backward reduction" if spec["reduce"] else "none (all raw scenarios, original probabilities)",
        "parameters": effective,
    })

    status = {"experiment": name, "started_at": started_at, "stage": "setup"}
    write_json(out / "experiment_status.json", status)

    raw_record = {}

    def save_raw(raw, baseline, parameters):
        status["stage"] = "raw scenarios generated"
        fingerprint = scenario_fingerprint(raw)
        raw_record["fingerprint"] = fingerprint
        raw_record["count"] = len(raw)
        raw_record["pristine"] = copy.deepcopy(raw)
        raw_record["baseline"] = baseline
        save_scenarios(out / "raw_scenarios.pkl.gz", raw)
        write_json(out / "raw_scenarios_fingerprint.json", {
            "experiment": name, "seed": spec["seed"], "scenarios": len(raw),
            "sha256": fingerprint,
        })
        write_json(out / "experiment_status.json", status)

    supplied = None
    reuse = None
    if spec.get("reuse_from"):
        source = OUT / spec["reuse_from"]
        stored = json.loads((source / "raw_scenarios_fingerprint.json").read_text())
        supplied = load_scenarios(source / "raw_scenarios.pkl.gz")
        loaded_fp = scenario_fingerprint(supplied)
        # Fresh generation with the same seed and settings, to confirm the saved
        # ensemble is the one this configuration produces.
        fresh = {}
        with contextlib.redirect_stdout(io.StringIO()):
            run_experiment(
                preset=PRESET, solve=False, verbose=False, no_reduction=True,
                raw_scenarios=spec["raw"], seed=spec["seed"],
                on_raw_scenarios=lambda raw, *_: fresh.update(fp=scenario_fingerprint(raw)),
            )
        reuse = {
            "source_experiment": spec["reuse_from"],
            "stored_sha256": stored["sha256"],
            "loaded_sha256": loaded_fp,
            "fresh_regeneration_sha256": fresh.get("fp"),
            "identical": stored["sha256"] == loaded_fp == fresh.get("fp"),
        }
        write_json(out / "scenario_reuse_check.json", reuse)
        if not reuse["identical"]:
            raise SystemExit("raw scenario ensemble differs from %s; aborting" % spec["reuse_from"])
        print("[runner] reusing %s raw scenarios (sha256 %s, verified identical)"
              % (spec["reuse_from"], loaded_fp[:16]))

    failure = None
    returned = None
    try:
        returned = run_experiment(
            preset=PRESET,
            seed=spec["seed"],
            solve=True,
            solver=SOLVER,
            formulation=FORMULATION,
            raw_scenarios=spec["raw"],
            optimization_scenarios=spec["retained"],
            no_reduction=not spec["reduce"],
            raw_scenario_set=supplied,
            time_limit=TIME_LIMIT,
            gap=GAP,
            threads=THREADS,
            export=True,
            output_dir=out,
            solver_log=out / "solver.log",
            on_raw_scenarios=save_raw,
            verbose=True,
        )
    except MemoryError as error:
        failure = {"type": "MemoryError", "message": str(error), "traceback": traceback.format_exc()}
    except BaseException as error:  # noqa: BLE001 - record everything, then re-raise below
        failure = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}

    memory_after_solve = memory_mb()
    samples = sampler.stop()
    wall = time.perf_counter() - wall_started

    write_json(out / "memory_profile.json", {
        "final": memory_after_solve,
        "samples": samples,
        "note": "peak_* are kernel counters for the whole worker process (Python, PuLP and the in-process %s solver)." % SOLVER,
    })

    if failure is not None:
        status.update({"stage": "failed", "failure": failure, "wall_seconds": wall,
                       "memory": memory_after_solve})
        write_json(out / "experiment_status.json", status)
        write_json(out / "failure.json", status)
        log = parse_solver_log(out / "solver.log")
        write_json(out / "solver_log_parsed.json", log)
        print("[runner] %s FAILED: %s" % (name, failure["type"]))
        return 1

    status["stage"] = "solved; analysing"
    write_json(out / "experiment_status.json", status)

    results = returned["results"]
    model_data = returned["model_data"]
    reduced = returned["reduced"]
    baseline = returned["baseline"]
    periods = list(baseline["periods"])

    # Retained scenario data (with reassigned probabilities).
    save_scenarios(out / "retained_scenarios.pkl.gz", reduced)

    log = parse_solver_log(out / "solver.log")
    write_json(out / "solver_log_parsed.json", log)

    raw = raw_record.get("pristine") or supplied
    raw_diag = distribution_diagnostics(raw, [1.0 / len(raw)] * len(raw), baseline["booked"], periods)
    kept_diag = distribution_diagnostics(reduced, [s.probability for s in reduced], baseline["booked"], periods)
    scenario_diag = {
        "experiment": name,
        "raw_sha256": raw_record.get("fingerprint") or (reuse or {}).get("loaded_sha256"),
        "raw": raw_diag,
        "retained": kept_diag,
        "assignment": [
            {"representative": int(s.id), "probability": float(s.probability),
             "stratum": s.stratum, "represents": s.represents}
            for s in reduced
        ],
        "comparison": compare_distributions(raw_diag, kept_diag),
        "reuse_check": reuse,
    }
    write_json(out / "scenario_diagnostics.json", scenario_diag)

    termination = classify_termination(results, log)
    operational = None
    verification = None
    if results.get("objective") is not None and model_data is not None:
        status["stage"] = "operational analysis"
        write_json(out / "experiment_status.json", status)
        operational = operational_results(model_data)
        write_json(out / "operational_results.json", operational)
        status["stage"] = "feasibility verification"
        write_json(out / "experiment_status.json", status)
        verification = verify_solution(model_data["model"], model_data)
        objective = float(results["objective"])
        recomputed = operational["objective_decomposition"]["recomputed_objective"]
        info = results.get("solver_info") or {}
        if SOLVER == "gurobi":
            solver_obj = info.get("objective")
        else:
            min_sense = info.get("objective_function_value_min_sense")
            solver_obj = None if min_sense is None else -min_sense
        verification["objective_reconciliation"] = {
            "pulp_objective": objective,
            "recomputed_from_components": recomputed,
            "solver": SOLVER,
            "solver_objective": solver_obj,
            "abs_difference_recomputed": abs(recomputed - objective),
            "abs_difference_solver": None if solver_obj is None else abs(solver_obj - objective),
        }
        write_json(out / "feasibility_verification.json", verification)

    timings = returned["summary"].get("timings", {})
    info = results.get("solver_info") or {}
    construction = (timings.get("model_variables_seconds") or 0) + (timings.get("model_constraints_seconds") or 0)
    run_time = info.get("run_time_seconds") if SOLVER == "gurobi" else info.get("highs_run_time_seconds")
    transfer = None
    if info.get("solve_wall_seconds") is not None and run_time is not None:
        transfer = info["solve_wall_seconds"] - run_time
    if SOLVER == "gurobi":
        has_incumbent = (info.get("sol_count") or 0) > 0
    else:
        has_incumbent = info.get("primal_solution_status") == 2

    report = log.get("report") or {}
    record = {
        "experiment": name,
        "spec": spec,
        "solver": SOLVER,
        "started_at": started_at,
        "finished_at": datetime.now().isoformat(timespec="seconds"),
        "termination": termination,
        "solver_model_status": info.get("model_status"),
        "pulp_side_status": results.get("status"),
        "has_incumbent": has_incumbent,
        "objective": results.get("objective"),
        "best_bound": results.get("bound"),
        "mip_gap": results.get("gap"),
        "size": results.get("size"),
        "nonzeros": info.get("num_nonzeros"),
        "presolved": log.get("presolved"),
        "presolved_types": log.get("presolved_types"),
        "thread_line": log.get("thread_line"),
        "timings": {
            "demand_and_booking_screen_s": (timings.get("demand_seconds") or 0) + (timings.get("booking_screen_seconds") or 0),
            "scenario_generation_s": timings.get("scenario_generation_seconds"),
            "scenario_reduction_s": timings.get("scenario_reduction_seconds"),
            "model_input_s": timings.get("model_input_seconds"),
            "model_construction_pulp_s": construction,
            "pulp_to_solver_transfer_s": transfer,
            "solver_presolve_s": report.get("presolve_s"),
            "solver_run_time_s": run_time,
            "time_to_first_incumbent_s": log.get("time_to_first_incumbent_s"),
            "solve_call_wall_s": info.get("solve_wall_seconds"),
            "run_experiment_total_s": timings.get("total_seconds"),
            "worker_wall_s": wall,
        },
        "nodes": info.get("mip_node_count"),
        "lp_iterations": report.get("lp_iterations"),
        "peak_working_set_mb": memory_after_solve.get("peak_working_set_mb"),
        "peak_private_mb": memory_after_solve.get("peak_private_mb"),
        "solver_info": info,
        "feasible_verified": None if verification is None else verification["feasible"],
    }
    write_json(out / "experiment_result.json", record)

    status.update({"stage": "done", "termination": termination, "wall_seconds": wall})
    write_json(out / "experiment_status.json", status)
    print("[runner] %s done: %s, objective %s, gap %s, wall %.0fs"
          % (name, termination, results.get("objective"), results.get("gap"), wall))
    return 0


# ============================================================
# Dry-run verification
# ============================================================

#: Pilot instance fingerprint recorded before the preset changes (commit
#: 289688c): demand, raw scenarios, reduction and model size must not move.
PILOT_REFERENCE = {
    "periods": 12,
    "booked_total": 36,
    "ondemand_total": 54.0,
    "booked_hash": "f23b08c85ddd11e8",
    "fares_hash": "7676976981b1920a",
    "raw_hash": "f781349a0978e9a3",
    "reduced": [[11, 0.033333333, "tail"], [17, 0.066666667, "tail"],
                [21, 0.633333333, "central"], [28, 0.266666667, "central"]],
    "size": {"variables": 2001, "integer_variables": 1306, "binary_variables": 0,
             "continuous_variables": 695, "constraints": 1124},
}


def _h(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()[:16]


def pilot_fingerprint():
    from experiment_runner import run_experiment, get_formulation
    from stochastic_model import formulation_size

    with contextlib.redirect_stdout(io.StringIO()):
        out = run_experiment(solve=False, verbose=False)
    base = out["baseline"]
    mi = out["model_input"]
    _, build, add = get_formulation("aggregated")
    size = formulation_size(add(build(mi)))
    return {
        "periods": len(base["periods"]),
        "booked_total": base["booked_total"],
        "ondemand_total": round(base["ondemand_total"], 6),
        "booked_hash": _h(sorted((str(k), v) for k, v in base["booked"].items())),
        "fares_hash": _h({k: round(v, 6) for k, v in mi["parameters"]["destination_fares"].items()}),
        "raw_hash": _h([[sorted((str(k), v) for k, v in s.ondemand_demand.items()),
                         [(a.arrival_period, round(a.initial_soc, 9), a.duration) for a in s.aircraft]]
                        for s in out["scenarios"]]),
        "reduced": [[s.id, round(s.probability, 9), s.stratum] for s in out["reduced"]],
        "size": size,
    }


def verify():
    """Dry-run checks of the full preset (no MILP solve), plus the pilot check."""
    from experiment_runner import run_experiment, get_formulation
    from demand_model import aircraft_time_profile
    from economics import period_hour, charging_cost_per_kwh
    from stochastic_model import formulation_size

    checks = []

    def check(label, ok, detail):
        checks.append({"check": label, "ok": bool(ok), "detail": detail})

    full = config.build_preset_parameters("full")
    pilot = config.build_parameters()

    required = {
        "horizon start (min)": (full["horizon"]["start"], 360),
        "horizon end (min)": (full["horizon"]["end"], 1200),
        "bin size (min)": (full["bin_size"], 15),
        "periods": (full["periods"], 56),
        "expected passengers": (full["total_passengers"], 2000),
        "booking share": (full["booking_share"], 0.40),
        "destinations": (len(full["destinations"]), 9),
        "max initial fleet": (full["max_initial_fleet"], 40),
        "aircraft/passenger ratio": (full["aircraft_passenger_ratio"], 0.30),
        "expected incoming aircraft": (full["expected_incoming_aircraft"], 600.0),
        "charging units": (full["charging_facilities"], 35),
        "max departures / period": (full["max_departures"], 17),
        "seats / aircraft": (full["evtol_capacity"], 4),
        "battery kWh": (full["battery_capacity"], 110.0),
        "charging kW": (full["charging_rate"], 120.0),
        "departure SoC %": (full["soc_min"], 70.0),
        "arrival SoC min %": (full["soc"]["min"], 20.0),
        "arrival SoC max %": (full["soc"]["max"], 60.0),
        "max wait (periods of 15 min = 30 min)": (full["los_periods"], 2),
        "CVaR alpha": (full["cvar"]["alpha"], 0.90),
        "CVaR weight": (full["cvar"]["weight"], 22.0),
        "booked risk weight": (full["cvar"]["weight_booked"], 2.0),
        "on-demand risk weight": (full["cvar"]["weight_ondemand"], 1.0),
        "default raw scenarios": (full["raw_scenarios"], 100),
        "default retained scenarios": (full["optimization_scenarios"], 10),
    }
    for label, (actual, expected) in required.items():
        check("full preset: " + label, actual == expected, {"actual": actual, "expected": expected})

    intended_changes = {
        "periods", "horizon", "total_passengers", "max_initial_fleet", "raw_scenarios",
        "optimization_scenarios", "expected_incoming_aircraft", "vertiports", "destinations",
        "preset",
    }
    unchanged = {
        key: (pilot.get(key), full.get(key)) for key in set(pilot) | set(full)
        if key not in intended_changes and pilot.get(key) != full.get(key)
    }
    check("all other parameters equal the pilot defaults", not unchanged, unchanged or "identical")

    overridden = config.build_preset_parameters(
        "full", raw_scenarios=30, optimization_scenarios=4, seed=61,
        solver={"time_limit": 3600.0, "gap_rel": 0.05},
    )
    check(
        "explicit overrides win over the preset",
        overridden["raw_scenarios"] == 30 and overridden["optimization_scenarios"] == 4
        and overridden["seed"] == 61 and overridden["solver"] == {"time_limit": 3600.0, "gap_rel": 0.05}
        and overridden["periods"] == 56,
        {k: overridden[k] for k in ("raw_scenarios", "optimization_scenarios", "seed", "solver", "periods")},
    )

    captured = {}
    t0 = time.perf_counter()
    with contextlib.redirect_stdout(io.StringIO()):
        out = run_experiment(
            preset="full", solve=False, verbose=False, raw_scenarios=30,
            optimization_scenarios=4, seed=60,
            on_raw_scenarios=lambda raw, *_: captured.update(raw=copy.deepcopy(raw)),
        )
    dry_seconds = time.perf_counter() - t0
    base = out["baseline"]
    params = out["parameters"]
    raw = captured["raw"]
    mi = out["model_input"]

    check("model periods = 56 covering 06:00-20:00",
          base["periods"] == list(range(1, 57)) and period_hour(1, params) == 6.0
          and period_hour(56, params) == 19.75,
          {"first_period_start_h": period_hour(1, params), "last_period_start_h": period_hour(56, params),
           "horizon_end_h": params["horizon"]["end"] / 60})
    check("nine destinations in demand and model input",
          len(base["destinations"]) == 9 and sorted(mi["destinations"]) == sorted(params["destinations"]),
          base["destinations"])
    check("fares/distances for every destination",
          all(mi["parameters"]["destination_fares"].get(d, 0) > 0 for d in mi["destinations"]),
          {d: round(v, 2) for d, v in mi["parameters"]["destination_fares"].items()})
    lam = sum(base["lambda_bar"].values())
    check("baseline total demand = 2000", abs(lam - 2000) < 1e-6, lam)
    check("advance-booked demand = 800", base["booked_total"] == 800 and sum(base["booked"].values()) == 800,
          base["booked_total"])
    check("baseline expected on-demand = 1200", abs(base["ondemand_total"] - 1200) < 1e-6, base["ondemand_total"])
    expected_aircraft = params["aircraft_passenger_ratio"] * (sum(base["booked"].values()) + base["ondemand_total"])
    profile = aircraft_time_profile(n_periods=56, bin_size=15, horizon_start=360)
    check("expected incoming aircraft = 600 (generator and config)",
          abs(expected_aircraft - 600) < 1e-6 and abs(params["expected_incoming_aircraft"] - 600) < 1e-6
          and abs(profile.sum() - 1) < 1e-9 and len(profile) == 56,
          {"generator": expected_aircraft, "config": params["expected_incoming_aircraft"]})

    ondemand = np.array([s.ondemand_total for s in raw], dtype=float)
    aircraft = np.array([len(s.aircraft) for s in raw], dtype=float)
    # Sampling consistency: Poisson-lognormal mixture, so compare the sample
    # mean to the target with its standard error.
    z_od = (ondemand.mean() - 1200) / (ondemand.std(ddof=1) / math.sqrt(len(raw)))
    z_ac = (aircraft.mean() - 600) / (aircraft.std(ddof=1) / math.sqrt(len(raw)))
    check("scenario demand and aircraft consistent with the generator (|z| < 3)",
          abs(z_od) < 3 and abs(z_ac) < 3,
          {"ondemand_mean": ondemand.mean(), "ondemand_sd": ondemand.std(ddof=1), "z": z_od,
           "aircraft_mean": aircraft.mean(), "aircraft_sd": aircraft.std(ddof=1), "z_aircraft": z_ac})
    socs = np.array([a.initial_soc for s in raw for a in s.aircraft])
    check("arrival SoC within 20-60 %", socs.min() >= 20 and socs.max() <= 60,
          {"min": socs.min(), "max": socs.max(), "mean": socs.mean()})
    durations = sorted({a.duration for s in raw for a in s.aircraft})
    check("charging durations from 110 kWh / 120 kW / 15 min / 70 % rule",
          set(durations) <= {1, 2},
          {"durations": durations, "energy_per_period_kWh": 120 * 0.25,
           "max_energy_kWh": 110 * (70 - 20) / 100})
    lengths = {len(s.arrival_counts) for s in raw} | {len(s.common_factor) for s in raw}
    arrival_ok = all(1 <= a.arrival_period <= 56 and a.arrival_time == 360 + (a.arrival_period - 1) * 15
                     for s in raw for a in s.aircraft)
    check("demand, arrivals and factor share the 56-period grid; arrival clock = period start",
          lengths == {56} and arrival_ok and {t for s in raw for (t, _) in s.ondemand_demand} <= set(range(1, 57)),
          {"series_lengths": sorted(lengths)})
    prices = {t: charging_cost_per_kwh(t, params) for t in (1, 40, 41, 56)}
    check("electricity price indexed by charging start period (16:00 = period 41 is peak)",
          abs(prices[41] / prices[40] - 1.5 / 1.05) < 1e-9,
          {"period_%d" % t: round(v, 5) for t, v in prices.items()})

    _, build, add = get_formulation("aggregated")
    t0 = time.perf_counter()
    md = build(mi)
    model = add(md)
    build_seconds = time.perf_counter() - t0
    bad_starts = 0
    unchargeable = 0
    for sid, groups in md["variables"]["groups"].items():
        starts = {}
        for (key, t) in md["variables"]["group_charge"][sid]:
            starts.setdefault(key, []).append(t)
            g = groups[key]
            if t < g["arrival"] or t + g["duration"] > 56:
                bad_starts += 1
        unchargeable += sum(g["N"] for key, g in groups.items() if key not in starts)
    check("charging cannot start before arrival or complete after period 56",
          bad_starts == 0,
          {"violating_start_variables": bad_starts,
           "incoming aircraft with no feasible start (arrive too late to finish)": unchargeable})
    check("booking feasibility screen (data cut and exact first-stage MILP)",
          out["feasibility"]["cut_ok"] and out["feasibility"]["exact_ok"],
          {"cut_ok": out["feasibility"]["cut_ok"], "exact_ok": out["feasibility"]["exact_ok"],
           "peak_booked_per_period": max(sum(base["booked"].get((t, d), 0) for d in base["destinations"])
                                         for t in base["periods"])})

    reference = pilot_fingerprint()
    check("pilot configuration produces the same instance as before the change",
          reference == PILOT_REFERENCE, {"now": reference, "reference": PILOT_REFERENCE})

    result = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "all_ok": all(c["ok"] for c in checks),
        "checks": checks,
        "t1_instance_dry_run": {
            "pipeline_seconds": dry_seconds,
            "model_build_seconds": build_seconds,
            "size": formulation_size(model),
            "retained": [(s.id, s.probability, s.stratum) for s in out["reduced"]],
        },
        "environment": environment_info(),
    }
    write_json(OUT / "verification.json", result)

    lines = ["# Configuration verification (dry run)", "",
             "Generated %s. All checks passed: **%s**." % (result["generated_at"], result["all_ok"]), "",
             "| Check | OK | Detail |", "|---|---|---|"]
    for c in checks:
        detail = json.dumps(c["detail"], default=_json_default)
        if len(detail) > 220:
            detail = detail[:217] + "..."
        lines.append("| %s | %s | `%s` |" % (c["check"], "yes" if c["ok"] else "**NO**", detail.replace("|", "/")))
    (OUT / "verification.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    for c in checks:
        print("%-4s %s" % ("ok" if c["ok"] else "FAIL", c["check"]))
    print("T1 instance: %s, built in %.1fs" % (result["t1_instance_dry_run"]["size"], build_seconds))
    return 0 if result["all_ok"] else 1


# ============================================================
# Consolidation, table and figures
# ============================================================

#: Timing keys were renamed when Gurobi support was added; the HiGHS result
#: files written before that keep the old names.
_TIMING_ALIASES = {
    "pulp_to_solver_transfer_s": "pulp_to_highs_transfer_s",
    "solver_presolve_s": "highs_presolve_s",
    "solver_run_time_s": "highs_run_time_s",
}


def timing(timings, key):
    value = (timings or {}).get(key)
    if value is None and key in _TIMING_ALIASES:
        value = (timings or {}).get(_TIMING_ALIASES[key])
    return value


def load_experiment(name):
    folder = OUT / name
    data = {"name": name, "folder": folder}
    for key, file in (
        ("result", "experiment_result.json"), ("summary", "run_summary.json"),
        ("diag", "scenario_diagnostics.json"), ("ops", "operational_results.json"),
        ("verify", "feasibility_verification.json"), ("log", "solver_log_parsed.json"),
        ("status", "experiment_status.json"),
    ):
        path = folder / file
        data[key] = json.loads(path.read_text()) if path.exists() else None
    return data


def consolidate():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    experiments = [load_experiment(name) for name in ORDER if (OUT / name).exists()]
    figures = OUT / "figures"
    solver_label = {"highs": "HiGHS", "gurobi": "Gurobi"}[SOLVER]
    figures.mkdir(exist_ok=True)

    rows = []
    for e in experiments:
        r = e["result"] or {}
        s = r.get("size") or {}
        t = r.get("timings") or {}
        d = (e["diag"] or {}).get("retained") or {}
        raw = (e["diag"] or {}).get("raw") or {}
        ops = (e["ops"] or {}).get("expected") or {}
        first = (e["ops"] or {}).get("first_stage") or {}
        dec = (e["ops"] or {}).get("objective_decomposition") or {}
        pres = r.get("presolved") or {}
        spec = EXPERIMENTS[e["name"]]
        rows.append({
            "experiment": e["name"],
            "solver": SOLVER,
            "raw_scenarios": spec["raw"],
            "optimization_scenarios": spec["retained"],
            "seed": spec["seed"],
            "reduction": "tail-preserving" if spec["reduce"] else "none",
            "termination": r.get("termination") or (e["status"] or {}).get("stage"),
            "variables": s.get("variables"),
            "integer_variables": s.get("integer_variables"),
            "binary_variables": s.get("binary_variables"),
            "continuous_variables": s.get("continuous_variables"),
            "constraints": s.get("constraints"),
            "nonzeros": r.get("nonzeros"),
            "presolved_rows": pres.get("rows"),
            "presolved_cols": pres.get("cols"),
            "presolved_nonzeros": pres.get("nonzeros"),
            "demand_s": t.get("demand_and_booking_screen_s"),
            "scenario_generation_s": t.get("scenario_generation_s"),
            "scenario_reduction_s": t.get("scenario_reduction_s"),
            "model_construction_s": t.get("model_construction_pulp_s"),
            "pulp_to_solver_s": timing(t, "pulp_to_solver_transfer_s"),
            "presolve_s": timing(t, "solver_presolve_s"),
            "first_incumbent_s": t.get("time_to_first_incumbent_s"),
            "solver_runtime_s": timing(t, "solver_run_time_s"),
            "total_wall_s": t.get("worker_wall_s"),
            "peak_working_set_mb": r.get("peak_working_set_mb"),
            "peak_private_mb": r.get("peak_private_mb"),
            "objective": r.get("objective"),
            "best_bound": r.get("best_bound"),
            "mip_gap": r.get("mip_gap"),
            "nodes": r.get("nodes"),
            "feasible_verified": r.get("feasible_verified"),
            "raw_max_probability": raw.get("max_probability"),
            "retained_max_probability": d.get("max_probability"),
            "retained_n_eff": d.get("effective_scenarios"),
            "x0": first.get("initial_ready_fleet_x0"),
            "planned_departures": first.get("planned_departures_total"),
            "reserved_unit_periods": first.get("reserved_charger_unit_periods"),
            "expected_profit": dec.get("expected_profit"),
            "var": dec.get("var"),
            "cvar": dec.get("cvar"),
            "booked_service_rate": ops.get("booked_service_rate"),
            "ondemand_service_rate": ops.get("ondemand_service_rate"),
            "total_service_rate": ops.get("total_service_rate"),
            "load_factor": ops.get("load_factor"),
            "charger_util_avg": ops.get("charger_util_avg"),
            "charger_binding_share": ops.get("charger_binding_share"),
            "departure_util_avg": ops.get("departure_util_avg"),
            "departure_binding_share": ops.get("departure_binding_share"),
            "aircraft_supply_util": ops.get("aircraft_supply_util"),
            "peak_implied_inventory": ops.get("peak_implied_inventory"),
        })

    with open(OUT / "comparison_summary.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    solved = [e for e in experiments if e["result"]]
    colors = {"T1": "#2a6f97", "T2": "#61a5c2", "T3": "#e07a5f", "T4": "#81b29a"}

    # 1. dimensions vs scenario count
    fig, ax = plt.subplots(figsize=(7, 4.2))
    for key, label in (("variables", "variables"), ("integer_variables", "integer variables"),
                       ("constraints", "constraints")):
        pts = sorted((EXPERIMENTS[e["name"]]["retained"], (e["result"]["size"] or {}).get(key))
                     for e in solved if e["result"].get("size"))
        if pts:
            ax.plot([p[0] for p in pts], [p[1] for p in pts], marker="o", label=label)
    pts = sorted((EXPERIMENTS[e["name"]]["retained"], e["result"].get("nonzeros")) for e in solved
                 if e["result"].get("nonzeros"))
    if pts:
        ax.plot([p[0] for p in pts], [p[1] for p in pts], marker="s", linestyle="--", label="nonzeros")
    ax.set_xlabel("optimization scenarios")
    ax.set_ylabel("count (before presolve)")
    ax.set_yscale("log")
    ax.set_title("Model dimensions vs optimization scenarios")
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(figures / "fig1_dimensions_vs_scenarios.png", dpi=150)
    plt.close(fig)

    # 2. construction vs solver time
    fig, ax = plt.subplots(figsize=(7, 4.2))
    names = [e["name"] for e in solved]
    x = np.arange(len(names))
    parts = [("model_construction_pulp_s", "PuLP model construction"),
             ("pulp_to_solver_transfer_s", "PuLP to %s transfer" % solver_label),
             ("solver_run_time_s", "%s run (presolve + B&B)" % solver_label)]
    bottom = np.zeros(len(names))
    for key, label in parts:
        values = np.array([float(timing(e["result"]["timings"], key) or 0) for e in solved])
        ax.bar(x, values, bottom=bottom, label=label)
        bottom += values
    ax.set_xticks(x)
    ax.set_xticklabels(names)
    ax.set_ylabel("seconds")
    ax.set_title("Model construction and solver time")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(figures / "fig2_construction_vs_solve_time.png", dpi=150)
    plt.close(fig)

    # 3/4. incumbent/bound and gap over time
    fig3, ax3 = plt.subplots(figsize=(7.5, 4.5))
    fig4, ax4 = plt.subplots(figsize=(7.5, 4.5))
    for e in experiments:
        trace = (e["log"] or {}).get("trace") or []
        if not trace:
            continue
        c = colors.get(e["name"])
        tb = [(r["time_s"], r["best_bound"]) for r in trace if r["best_bound"] is not None]
        ti = [(r["time_s"], r["incumbent"]) for r in trace if r["incumbent"] is not None]
        if tb:
            ax3.step([p[0] for p in tb], [p[1] for p in tb], where="post", color=c, linestyle="--",
                     label="%s bound" % e["name"])
        if ti:
            ax3.step([p[0] for p in ti], [p[1] for p in ti], where="post", color=c,
                     label="%s incumbent" % e["name"])
        tg = [(r["time_s"], r["gap_pct"]) for r in trace if r["gap_pct"] is not None]
        if tg:
            ax4.step([p[0] for p in tg], [p[1] for p in tg], where="post", color=c, label=e["name"])
    ax3.set_xlabel("%s run time (s)" % solver_label)
    ax3.set_ylabel("objective (risk-adjusted profit, $)")
    ax3.set_title("Incumbent and best bound vs run time")
    ax3.grid(alpha=0.3)
    ax3.legend(fontsize=8)
    fig3.tight_layout()
    fig3.savefig(figures / "fig3_incumbent_and_bound.png", dpi=150)
    ax4.axhline(100 * GAP, color="black", linewidth=0.8, linestyle=":", label="5% target")
    ax4.set_xlabel("%s run time (s)" % solver_label)
    ax4.set_ylabel("relative MIP gap (%)")
    ax4.set_yscale("log")
    ax4.set_title("Relative MIP gap vs run time")
    ax4.grid(alpha=0.3)
    ax4.legend()
    fig4.tight_layout()
    fig4.savefig(figures / "fig4_gap_vs_time.png", dpi=150)
    plt.close(fig3)
    plt.close(fig4)

    # 5. retained probabilities
    with_diag = [e for e in experiments if e["diag"]]
    if with_diag:
        fig, axes = plt.subplots(1, len(with_diag), figsize=(3.4 * len(with_diag), 3.6), squeeze=False)
        for ax, e in zip(axes[0], with_diag):
            assignment = e["diag"]["assignment"]
            probs = sorted((a["probability"] for a in assignment), reverse=True)
            strata = [a["stratum"] for a in sorted(assignment, key=lambda a: -a["probability"])]
            ax.bar(range(len(probs)), probs,
                   color=["#e07a5f" if s == "tail" else "#3d5a80" for s in strata])
            ax.set_title("%s (N_eff %.1f, max %.2f)" % (
                e["name"], e["diag"]["retained"]["effective_scenarios"], max(probs)), fontsize=9)
            ax.set_xlabel("retained scenario (sorted)")
            ax.set_ylim(0, max(0.05, max(probs) * 1.1))
        axes[0][0].set_ylabel("probability")
        fig.suptitle("Retained scenario probabilities (orange = tail stratum)", fontsize=10)
        fig.tight_layout()
        fig.savefig(figures / "fig5_retained_probabilities.png", dpi=150)
        plt.close(fig)

    # 6. period utilization
    with_ops = [e for e in experiments if e["ops"]]
    if with_ops:
        fig, axes = plt.subplots(2, 1, figsize=(8, 6), sharex=True)
        for e in with_ops:
            series = e["ops"]["period_series"]
            periods = sorted(series, key=int)
            hours = [6 + (int(t) - 1) * 0.25 for t in periods]
            c = colors.get(e["name"])
            axes[0].plot(hours, [series[t]["expected_physical_charger_util"] for t in periods], color=c,
                         label="%s occupied / 35" % e["name"])
            axes[0].plot(hours, [series[t]["reserved_share_of_physical"] for t in periods], color=c,
                         linestyle=":", label="%s reserved / 35" % e["name"])
            axes[1].plot(hours, [series[t]["expected_departure_util"] for t in periods], color=c,
                         label=e["name"])
        axes[0].set_ylabel("physical charger utilization")
        axes[0].legend(fontsize=7, ncol=2)
        axes[0].grid(alpha=0.3)
        axes[1].set_ylabel("departures / 17")
        axes[1].set_xlabel("clock hour (period start)")
        axes[1].legend(fontsize=8)
        axes[1].grid(alpha=0.3)
        fig.suptitle("Expected period-level capacity utilization", fontsize=10)
        fig.tight_layout()
        fig.savefig(figures / "fig6_period_utilization.png", dpi=150)
        plt.close(fig)

    manifest = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "design": {
            "preset": PRESET, "formulation": FORMULATION, "solver": SOLVER,
            "time_limit_s": TIME_LIMIT, "mip_rel_gap": GAP, "threads": THREADS,
            "experiments": EXPERIMENTS,
            "commands": {name: cli_command(name) for name in ORDER},
            "harness_commands": {
                name: "python results_Yu/full_scale_tests/experiment_runner.py --solver %s run %s" % (SOLVER, name)
                for name in ORDER
            },
        },
        "environment": environment_info(),
        "experiments": {
            e["name"]: {
                "status": (e["status"] or {}).get("stage"),
                "termination": (e["result"] or {}).get("termination"),
                "started_at": (e["result"] or {}).get("started_at"),
                "finished_at": (e["result"] or {}).get("finished_at"),
                "files": sorted(str(p.relative_to(OUT)).replace("\\", "/")
                                for p in e["folder"].rglob("*") if p.is_file()),
            }
            for e in experiments
        },
    }
    write_json(OUT / "experiment_manifest.json", manifest)
    print("consolidated %d experiments" % len(experiments))
    return 0


# ============================================================
# CLI
# ============================================================

def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--solver", choices=sorted(OUTPUT_ROOTS), default="highs",
        help="highs (default; results in full_scale_tests/) or gurobi "
             "(results in full_scale_tests_gurobi/)",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("verify")
    run = sub.add_parser("run")
    run.add_argument("experiment", choices=ORDER)
    run.add_argument("--force", action="store_true")
    run.add_argument("--smoke-dir", default=None, help=argparse.SUPPRESS)
    run.add_argument("--smoke-time-limit", type=float, default=None, help=argparse.SUPPRESS)
    sub.add_parser("consolidate")
    run_all = sub.add_parser("all")
    run_all.add_argument("--experiments", nargs="+", choices=ORDER, default=list(ORDER),
                         help="subset to run, in this order (default: T1 T2 T3 T4)")
    args = parser.parse_args()
    configure(args.solver)

    if args.command == "verify":
        return verify()
    if args.command == "run":
        return run_one(args.experiment, force=args.force, smoke_dir=args.smoke_dir,
                       smoke_time_limit=args.smoke_time_limit)
    if args.command == "consolidate":
        return consolidate()
    if args.command == "all":
        if os.name == "nt":
            # Keep the machine from idle-sleeping while this process lives
            # (ES_CONTINUOUS | ES_SYSTEM_REQUIRED); no power setting changes.
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)
        if verify() != 0:
            print("verification failed; not running experiments")
            return 1
        for name in args.experiments:
            if (OUT / name / "run_summary.json").exists():
                print("%s already has results; skipped (use run %s --force)" % (name, name))
                continue
            (OUT / name).mkdir(exist_ok=True)
            with open(OUT / name / "console.log", "w", encoding="utf-8") as log:
                subprocess.run([sys.executable, "-u", str(Path(__file__)), "--solver", SOLVER, "run", name],
                               stdout=log, stderr=subprocess.STDOUT, cwd=ROOT)
        return consolidate()
    return 1


if __name__ == "__main__":
    sys.exit(main())
