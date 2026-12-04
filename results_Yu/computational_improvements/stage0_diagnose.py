"""
Stage 0: diagnose the computational bottlenecks of the existing T1-T4 runs.

Reads results_Yu/full_scale_tests (never writes there), rebuilds each
instance's original model only to count variables by block, and writes
stage0/diagnosis.json and stage0/block_counts.csv.

    python results_Yu/computational_improvements/stage0_diagnose.py
"""

import contextlib
import csv
import io
import json
import re

import ci_lib as L

OUT = L.HERE / "stage0"

SPECS = {
    "T1": dict(seed=60, raw_count=30, retained=4),
    "T2": dict(seed=61, raw_count=30, retained=4),
    "T3": dict(seed=60, raw_count=50, retained=10),
    "T4": dict(seed=60, raw_count=50, retained=50, no_reduction=True),
}

ROW = re.compile(
    r"^\s*(?P<src>[A-Za-z]?)\s+(?P<proc>\d+)\s+(?P<queue>\d+)\s+(?P<leaves>\d+)\s+"
    r"(?P<expl>[\d.]+)%\s+(?P<bound>\S+)\s+(?P<sol>\S+)\s+(?P<gap>\S+)\s+"
    r"(?P<cuts>\d+)\s+(?P<inlp>\d+)\s+(?P<confl>\d+)\s+(?P<iters>\S+)\s+(?P<time>[\d.]+)s"
)


def _num(token):
    token = token.strip()
    if token in ("inf", "-inf", "Large"):
        return None
    if token.endswith("k"):
        return float(token[:-1]) * 1e3
    if token.endswith("%"):
        token = token[:-1]
    try:
        return float(token)
    except ValueError:
        return None


def log_milestones(path):
    """Root LP, end of root node, first incumbent, row-level trace (HiGHS log)."""
    rows = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = ROW.match(line)
        if m:
            rows.append({
                "src": m.group("src"), "nodes": int(m.group("proc")),
                "bound_min": _num(m.group("bound")), "sol_min": _num(m.group("sol")),
                "lp_iters": _num(m.group("iters")), "time": float(m.group("time")),
                "cuts": int(m.group("cuts")),
            })
    root_lp = next((r for r in rows if r["lp_iters"] and r["lp_iters"] > 0), None)
    leave_root = next((r for r in rows if r["nodes"] > 0), None)
    # Rows printed before the first bound (e.g. the MIP-start row) carry "inf"/"Large",
    # which _num maps to None; skip them when picking bound milestones.
    root_rows = [r for r in rows if r["nodes"] == 0 and r["bound_min"] is not None]
    last_root = root_rows[-1] if root_rows else None
    first_inc = next((r for r in rows if r["sol_min"] is not None), None)
    sources = {}
    for r in rows:
        if r["src"]:
            sources[r["src"]] = sources.get(r["src"], 0) + 1
    neg = lambda v: None if v is None else -v
    return {
        "root_lp_objective": None if not root_lp else neg(root_lp["bound_min"]),
        "root_lp_seconds": None if not root_lp else root_lp["time"],
        "root_lp_iterations": None if not root_lp else root_lp["lp_iters"],
        "bound_after_root_cuts": None if not last_root else neg(last_root["bound_min"]),
        "seconds_at_root_node": (leave_root or (rows[-1] if rows else {})).get("time"),
        "left_root_node": leave_root is not None,
        "first_incumbent_seconds": None if not first_inc else first_inc["time"],
        "first_incumbent_objective": None if not first_inc else -first_inc["sol_min"],
        "first_incumbent_source": None if not first_inc else first_inc["src"],
        "incumbent_sources": sources,
        "final_nodes": rows[-1]["nodes"] if rows else None,
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    summary = {r["experiment"]: r for r in csv.DictReader(open(L.FULL / "comparison_summary.csv"))}
    result = {}
    block_rows = []

    for name, spec in SPECS.items():
        folder = L.FULL / name
        raw_saved = L.load_pickle(folder / "raw_scenarios.pkl.gz")
        with contextlib.redirect_stdout(io.StringIO()):
            inst = L.build_instance(raw_set=raw_saved, **spec)
        retained_saved = L.load_pickle(folder / "retained_scenarios.pkl.gz")
        identity = L.scenario_identity(inst["reduced"], retained_saved)
        data, model, timing = L.build_model(inst["model_input"], options=None)
        size = L.model_size(model)
        blocks = L.block_counts(model)
        for block, row in sorted(blocks.items()):
            block_rows.append({"experiment": name, "prefix": block, **row})
        parsed = json.loads((folder / "solver_log_parsed.json").read_text())
        milestones = log_milestones(folder / "solver.log")
        result[name] = {
            "scenario_identity": identity,
            "size": size,
            "construction_seconds_rebuilt": timing["construction_seconds"],
            "presolved": parsed.get("presolved"),
            "presolved_types": parsed.get("presolved_types"),
            "csv": summary[name],
            "milestones": milestones,
        }
        del model, data
        print(name, size, milestones)

    L.write_json(OUT / "diagnosis.json", result)
    with open(OUT / "block_counts.csv", "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(block_rows[0]))
        writer.writeheader()
        writer.writerows(block_rows)


if __name__ == "__main__":
    main()
