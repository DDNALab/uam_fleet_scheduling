"""
Consolidate every computational-improvement experiment into CSV tables,
figures and a manifest.

    python results_Yu/computational_improvements/consolidate.py

Inputs: E0 (= T3 of results_Yu/full_scale_tests, read-only), E*/ folders,
validation/seed*/ (multi-seed) and scalability/S*/ folders, each holding an
experiment_result.json written by run_full.py.
"""

import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

import ci_lib as L  # noqa: E402

FIG = L.HERE / "figures"

#: Display order and labels of the stage experiments (folders that exist are used).
STAGES = [
    ("E0", "E0 original (T3)"),
    ("E1", "E1 implied integers"),
    ("E2", "E2 + passenger flow"),
    ("E3", "E3 + warm start (single-scenario policy)"),
    ("E4", "E4 + bounds/cuts"),
    ("E5", "E5 + HiGHS tuning"),
    ("E3_consensus", "E3c F2 + consensus warm start (final)"),
]


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def e0_record():
    folder = L.FULL / "T3"
    r = load(folder / "experiment_result.json")
    parsed = load(folder / "solver_log_parsed.json")
    from stage0_diagnose import log_milestones
    m = log_milestones(folder / "solver.log")
    t = r["timings"]
    blocks = {row["prefix"]: row for row in csv.DictReader(open(L.HERE / "stage0" / "block_counts.csv"))
              if row["experiment"] == "T3"}
    pre_int = (r["presolved_types"] or {})
    return {
        "name": "E0",
        "label": "E0 original (T3)",
        "options": {"relax_implied_integers": False, "passenger_flow": False,
                    "tight_bounds": False, "release_inequalities": False},
        "warm_start": "none",
        "solver_profile": "default",
        "seed": 60, "raw": 50, "scenarios": 10,
        "variables": r["size"]["variables"],
        "integer_variables": r["size"]["integer_variables"],
        "continuous_variables": r["size"]["continuous_variables"],
        "constraints": r["size"]["constraints"],
        "nonzeros": r["nonzeros"],
        "presolved_rows": r["presolved"]["rows"],
        "presolved_cols": r["presolved"]["cols"],
        "presolved_nonzeros": r["presolved"]["nonzeros"],
        "presolved_integer": (pre_int.get("binary") or 0) + (pre_int.get("integer") or 0),
        "construction_s": t["model_construction_pulp_s"],
        "presolve_s": t["highs_presolve_s"],
        "root_lp_objective": m["root_lp_objective"],
        "root_lp_s": m["root_lp_seconds"],
        "warm_start_s": 0.0,
        "initial_objective": m["first_incumbent_objective"],
        "first_incumbent_s": m["first_incumbent_seconds"],
        "solver_runtime_s": t["highs_run_time_s"],
        "recovery_s": 0.0,
        "end_to_end_s": t["worker_wall_s"],
        "nodes": r["nodes"],
        "peak_private_mb": r["peak_private_mb"],
        "objective": r["objective"],
        "bound": r["best_bound"],
        "abs_gap": r["best_bound"] - r["objective"],
        "rel_gap": r["mip_gap"],
        "status": r["highs_model_status"],
        "target_met": False,
        "feasible_in_original": r["feasible_verified"],
        "trace": parsed["trace"],
        "blocks": {k: {"integer": int(v["integer"]), "continuous": int(v["continuous"])} for k, v in blocks.items()},
        "max_probability": None, "n_eff": None,
    }


def run_record(folder, name=None, label=None):
    r = load(folder / "experiment_result.json")
    parsed = load(folder / "solver_log_parsed.json")
    t = r["timings"]
    m = r.get("milestones", {})
    log = r.get("log", {})
    pre = log.get("presolved") or {}
    pre_types = log.get("presolved_types") or {}
    ws = r.get("warm_start_report") or {}
    res = r["result"]
    ver = r.get("verification_original_formulation") or {}
    initial = ws.get("start_objective") if ws else m.get("first_incumbent_objective")
    return {
        "name": name or r["name"],
        "label": label or r["name"],
        "options": r["options"],
        "warm_start": r["warm_start"],
        "solver_profile": r["solver_profile"],
        "seed": r["instance"]["seed"], "raw": r["instance"]["raw"],
        "scenarios": len(r["scenarios"]["retained"]),
        "variables": r["size"]["variables"],
        "integer_variables": r["size"]["integer_variables"],
        "continuous_variables": r["size"]["continuous_variables"],
        "constraints": r["size"]["constraints"],
        "nonzeros": r["size"]["nonzeros"],
        "presolved_rows": pre.get("rows"),
        "presolved_cols": pre.get("cols"),
        "presolved_nonzeros": pre.get("nonzeros"),
        "presolved_integer": (pre_types.get("binary") or 0) + (pre_types.get("integer") or 0),
        "construction_s": t.get("model_construction_seconds"),
        "presolve_s": (log.get("report") or {}).get("presolve_s"),
        "root_lp_objective": m.get("root_lp_objective"),
        "root_lp_s": m.get("root_lp_seconds"),
        "warm_start_s": t.get("warm_start_seconds", 0.0),
        "initial_objective": initial,
        "first_incumbent_s": m.get("first_incumbent_seconds"),
        "solver_runtime_s": t.get("solver_run_seconds"),
        "recovery_s": t.get("recovery_seconds"),
        "end_to_end_s": t.get("end_to_end_seconds"),
        "nodes": (r.get("solver_info") or {}).get("mip_node_count"),
        "peak_private_mb": (r.get("memory") or {}).get("peak_private_mb"),
        "objective": res.get("objective"),
        "bound": res.get("bound"),
        "abs_gap": r.get("absolute_gap"),
        "rel_gap": res.get("gap"),
        "status": res.get("status"),
        "target_met": r.get("target_met"),
        "feasible_in_original": ver.get("feasible"),
        "trace": parsed.get("trace") or [],
        "blocks": r.get("blocks") or {},
        "max_probability": r["scenarios"].get("max_probability"),
        "n_eff": r["scenarios"].get("n_eff"),
        "warm_start_accepted": None if not ws else (r.get("solver_info") or {}).get("mip_start"),
    }


COLUMNS = [
    "name", "label", "seed", "raw", "scenarios", "warm_start", "solver_profile",
    "variables", "integer_variables", "continuous_variables", "constraints", "nonzeros",
    "presolved_rows", "presolved_cols", "presolved_nonzeros", "presolved_integer",
    "construction_s", "presolve_s", "root_lp_objective", "root_lp_s", "warm_start_s",
    "initial_objective", "first_incumbent_s", "solver_runtime_s", "recovery_s", "end_to_end_s",
    "nodes", "peak_private_mb", "objective", "bound", "abs_gap", "rel_gap", "status",
    "target_met", "feasible_in_original", "max_probability", "n_eff",
]


def write_csv(path, records):
    with open(path, "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS, extrasaction="ignore")
        writer.writeheader()
        for record in records:
            writer.writerow({k: record.get(k) for k in COLUMNS})


def trace_xy(record, key):
    xs, ys = [], []
    for row in record["trace"]:
        value = row.get(key)
        if value is not None:
            xs.append(row["time_s"] + (record.get("warm_start_s") or 0.0) * 0)
            ys.append(value)
    return xs, ys


def plot_traces(records, path, title, ylim=(-50000, None), logx=False):
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    for record in records:
        xs, ys = trace_xy(record, "best_bound")
        line, = axes[0].plot(xs, ys, "--", lw=1)
        xs, ys = trace_xy(record, "incumbent")
        axes[0].step(xs, ys, where="post", color=line.get_color(), label=record["label"])
        gx, gy = [], []
        for row in record["trace"]:
            if row.get("incumbent") is not None and row.get("best_bound") is not None and row["incumbent"] > 0:
                gx.append(row["time_s"])
                gy.append(100 * (row["best_bound"] - row["incumbent"]) / abs(row["incumbent"]))
        axes[1].step(gx, gy, where="post", color=line.get_color(), label=record["label"])
    axes[0].set_ylim(*ylim)
    if logx:
        for ax in axes:
            ax.set_xscale("log")
            ax.set_xlim(left=1)
    axes[0].set_xlabel("solver time (s)")
    axes[0].set_ylabel("objective (solid: incumbent, dashed: bound)")
    axes[0].legend(fontsize=7)
    axes[1].axhline(5, color="k", lw=0.8, ls=":")
    axes[1].set_yscale("log")
    axes[1].set_xlabel("solver time (s)")
    axes[1].set_ylabel("relative gap % (positive incumbents only)")
    fig.suptitle(title)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def figures(stage_records, cold_warm, multiseed, scalability, multiseed_f0=()):
    FIG.mkdir(exist_ok=True)

    # 1. integer counts by block and formulation
    blocks = ["BookedFlow", "OndemandFlow", "UnservedBooked", "UnservedOndemand",
              "AddedDepartures", "CancelledDepartures", "EmergencyCharge", "DeployedInitialFleet",
              "Flights", "DurationStart", "PlannedDepartures", "ChargingReservation", "InitialFleet",
              "UnservedBookedTotal", "UnservedOndemandTotal"]
    shown = [r for r in stage_records if r["name"] in ("E0", "E1", "E2")]
    if shown:
        fig, ax = plt.subplots(figsize=(9, 4.5))
        bottoms = [0] * len(shown)
        cmap = plt.get_cmap("tab20")
        for i, block in enumerate(blocks):
            heights = [r["blocks"].get(block, {}).get("integer", 0) for r in shown]
            if any(heights):
                ax.bar([r["label"] for r in shown], heights, bottom=bottoms, label=L.BLOCKS.get(block, block),
                       color=cmap(i % 20))
                bottoms = [b + h for b, h in zip(bottoms, heights)]
        for x, total in enumerate(bottoms):
            ax.text(x, total, "{:,}".format(total), ha="center", va="bottom")
        ax.set_ylabel("declared integer variables (T3 instance)")
        ax.legend(fontsize=7, ncol=2)
        fig.tight_layout()
        fig.savefig(FIG / "fig1_integer_counts_by_block.png", dpi=130)
        plt.close(fig)

    # 2. original vs presolved dimensions
    if stage_records:
        fig, axes = plt.subplots(1, 3, figsize=(13, 4))
        labels = [r["name"] for r in stage_records]
        for ax, (a, b, title) in zip(axes, [("variables", "presolved_cols", "columns"),
                                            ("integer_variables", "presolved_integer", "integer columns"),
                                            ("constraints", "presolved_rows", "rows")]):
            xs = range(len(labels))
            ax.bar([x - 0.2 for x in xs], [r[a] or 0 for r in stage_records], 0.4, label="declared")
            ax.bar([x + 0.2 for x in xs], [r[b] or 0 for r in stage_records], 0.4, label="after presolve")
            ax.set_xticks(list(xs))
            ax.set_xticklabels(labels)
            ax.set_title(title)
        axes[0].legend()
        fig.tight_layout()
        fig.savefig(FIG / "fig2_original_vs_presolved.png", dpi=130)
        plt.close(fig)

    # 3-4. incumbent/bound and gap vs time
    if stage_records:
        plot_traces(stage_records, FIG / "fig3_4_incumbent_bound_gap_vs_time.png",
                    "T3 instance: incumbent, bound and gap by stage (solver clock)")

    # 5. runtime by stage
    if stage_records:
        fig, ax = plt.subplots(figsize=(9, 4.5))
        parts = [("construction_s", "model construction"), ("warm_start_s", "warm start"),
                 ("solver_runtime_s", "HiGHS"), ("recovery_s", "recovery")]
        bottoms = [0.0] * len(stage_records)
        for key, label in parts:
            values = [float(r.get(key) or 0) for r in stage_records]
            ax.bar([r["name"] for r in stage_records], values, bottom=bottoms, label=label)
            bottoms = [b + v for b, v in zip(bottoms, values)]
        for x, r in enumerate(stage_records):
            ax.text(x, bottoms[x], "gap %s" % ("–" if r["rel_gap"] is None else "%.1f%%" % (100 * r["rel_gap"])),
                    ha="center", va="bottom", fontsize=8)
        ax.axhline(3600, color="k", ls=":", lw=0.8)
        ax.set_ylabel("seconds")
        ax.legend()
        fig.tight_layout()
        fig.savefig(FIG / "fig5_runtime_by_stage.png", dpi=130)
        plt.close(fig)

    # 6. cold vs warm
    if cold_warm:
        plot_traces(cold_warm, FIG / "fig6_cold_vs_warm_start.png",
                "Cold vs warm start (E2 cold has no incumbent; bound only)",
                ylim=(76000, 90000), logx=True)

    # 7. multi-seed distribution (F2 + consensus, and F0 + consensus where run)
    if multiseed:
        fig, axes = plt.subplots(1, 2, figsize=(11, 4))
        series = [("F2 + consensus", multiseed, "tab:blue")]
        if multiseed_f0:
            series.append(("F0 + consensus", multiseed_f0, "tab:orange"))
        seeds = sorted({r["seed"] for _, rs, _ in series for r in rs})
        width = 0.8 / len(series)
        for i, (label, rs, color) in enumerate(series):
            by_seed = {r["seed"]: r for r in rs}
            xs = [j + (i - (len(series) - 1) / 2) * width for j in range(len(seeds))]
            e2e = [(by_seed[s]["end_to_end_s"] or 0) if s in by_seed else 0 for s in seeds]
            gaps = [100 * (by_seed[s]["rel_gap"] or 0) if s in by_seed else 0 for s in seeds]
            edge = ["k" if s in by_seed and not by_seed[s]["target_met"] else color for s in seeds]
            axes[0].bar(xs, e2e, width, color=color, edgecolor=edge, label=label)
            axes[1].bar(xs, gaps, width, color=color, label=label)
        for ax in axes:
            ax.set_xticks(range(len(seeds)))
            ax.set_xticklabels(["seed %d" % s for s in seeds])
        axes[0].axhline(3600, color="k", ls=":")
        axes[0].set_ylabel("end-to-end seconds")
        axes[0].legend(fontsize=8, loc="center right")
        axes[1].axhline(5, color="k", ls=":")
        axes[1].set_ylabel("final relative gap %")
        fig.tight_layout()
        fig.savefig(FIG / "fig7_multiseed.png", dpi=130)
        plt.close(fig)

    # 8. scalability
    if scalability:
        scalability = sorted(scalability, key=lambda r: r["scenarios"])
        fig, axes = plt.subplots(1, 3, figsize=(13, 4))
        xs = [r["scenarios"] for r in scalability]
        axes[0].plot(xs, [r["integer_variables"] for r in scalability], "o-", label="integer")
        axes[0].plot(xs, [r["variables"] / 10 for r in scalability], "s--", label="all variables / 10")
        axes[0].set_xlabel("optimization scenarios")
        axes[0].legend()
        axes[1].plot(xs, [r["end_to_end_s"] for r in scalability], "o-")
        axes[1].axhline(3600, color="k", ls=":")
        axes[1].set_ylabel("end-to-end seconds")
        axes[1].set_xlabel("optimization scenarios")
        axes[2].plot(xs, [100 * r["rel_gap"] if r["rel_gap"] is not None else float("nan") for r in scalability], "o-")
        axes[2].axhline(5, color="k", ls=":")
        axes[2].set_ylabel("final relative gap %")
        axes[2].set_xlabel("optimization scenarios")
        fig.tight_layout()
        fig.savefig(FIG / "fig8_scalability.png", dpi=130)
        plt.close(fig)


def failure_record(folder):
    """Row for a run that stopped with an exception (failure.json), so it is reported, not dropped."""
    f = load(folder / "failure.json")
    message = f.get("error") or f.get("exception") or f.get("message") or "see failure.json"
    return {"name": folder.name, "label": folder.name, "status": "FAILED: %s" % str(message)[:200],
            "target_met": False, "trace": []}


def collect(base, pattern):
    records = []
    if not base.exists():
        return records
    for folder in sorted(base.glob(pattern)):
        if (folder / "experiment_result.json").exists():
            records.append(run_record(folder, folder.name, folder.name))
        elif (folder / "failure.json").exists():
            records.append(failure_record(folder))
    return records


def main():
    stage_records = [e0_record()]
    for name, label in STAGES[1:]:
        if (L.HERE / name / "experiment_result.json").exists():
            stage_records.append(run_record(L.HERE / name, name, label))
    for record in stage_records:
        record["label"] = dict(STAGES).get(record["name"], record["name"])

    ablation = collect(L.HERE / "ablation", "*")
    multiseed = collect(L.HERE / "validation", "seed*")
    # F0 + consensus: seed 60 is the ablation run, seeds 61-64 are validation_F0/
    multiseed_f0 = [dict(r, name="seed60") for r in ablation if r["name"] == "E3c_F0_original"]
    multiseed_f0 += collect(L.HERE / "validation_F0", "seed*")
    scalability = collect(L.HERE / "scalability", "S*")
    succeeded = lambda records: [r for r in records if "variables" in r]  # noqa: E731

    write_csv(L.HERE / "computational_summary.csv", stage_records)
    write_csv(L.HERE / "ablation_summary.csv", stage_records + ablation)
    if multiseed:
        write_csv(L.HERE / "multiseed_validation.csv", multiseed)
    if len(multiseed_f0) > 1:
        write_csv(L.HERE / "multiseed_validation_F0.csv", multiseed_f0)
    if scalability:
        write_csv(L.HERE / "scenario_scalability.csv", scalability)

    cold_warm = [r for r in stage_records if r["name"] in ("E2", "E3", "E3_consensus")]
    cold_warm += [r for r in succeeded(ablation) if r["name"].startswith("E3")]
    figures(stage_records, cold_warm, succeeded(multiseed), succeeded(scalability),
            succeeded(multiseed_f0) if len(multiseed_f0) > 1 else [])

    manifest = {
        "stages": [{k: r[k] for k in COLUMNS if k in r} for r in stage_records],
        "ablation": [r["name"] for r in ablation],
        "multiseed": [r["name"] for r in multiseed],
        "multiseed_F0": [r["name"] for r in multiseed_f0],
        "scalability": [r["name"] for r in scalability],
        "environment": L.fs.environment_info(),
        "files": sorted(str(p.relative_to(L.HERE)).replace("\\", "/") for p in L.HERE.rglob("*")
                        if p.is_file() and "__pycache__" not in p.parts and "_smoke" not in p.parts),
    }
    L.write_json(L.HERE / "experiment_manifest.json", manifest)
    print("stages", [r["name"] for r in stage_records], "ablation", len(ablation),
          "multiseed", len(multiseed), "scalability", len(scalability))


if __name__ == "__main__":
    main()
