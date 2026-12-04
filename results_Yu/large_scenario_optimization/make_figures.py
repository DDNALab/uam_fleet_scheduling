"""
Figures and summary tables for the large-scenario optimization stage.

Reads saved run outputs only (no solving):
  LD_final/seed*_S*/ and LD/S200 (A2-LD, final configuration),
  LD/S50, LD/S100 (earlier A2-LD runs: their averaged-plan candidates),
  A1/S50, A1/S100 (warm-started extensive form), A2_rerun/S50 (consensus A2,
  bounds without MIP starts), validation/ld_check_S50.json,
  stageB/S50_scaling.json, */out_of_sample.json.

Figures follow section 15 of the specification:
  fig01 end-to-end runtime vs scenario count
  fig02 peak memory vs scenario count
  fig03 primal and dual bound trajectories
  fig04 certified gap vs time
  fig05 candidate-plan (warm-start) quality vs scenario count
  fig06 upper-bound strength by bound type
  fig07 parallel speedup and efficiency
  fig08 runtime breakdown by component
  fig09 first-stage plan disagreement across scenarios
  fig10 multi-seed robustness
  fig11 out-of-sample evaluation (extra)
  fig12 bounds of every run (extra)
Panels whose data are missing are skipped with a message.

    python make_figures.py
"""

import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
FIG, TAB = HERE / "figures", HERE / "tables"
FIG.mkdir(exist_ok=True)
TAB.mkdir(exist_ok=True)

C1, C2, C3, C4, C5 = "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"
SEED_COLORS = [C1, C2, C3, C4, C5]
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
SIZE_COLOR = {50: C1, 100: C2, 200: C3}

plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Segoe UI", "DejaVu Sans"], "font.size": 9,
    "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.titlesize": 10, "axes.titlecolor": INK, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
    "axes.spines.top": False, "axes.spines.right": False, "lines.linewidth": 2,
    "legend.frameon": False, "legend.fontsize": 8, "savefig.dpi": 200, "savefig.bbox": "tight",
})


def load(p):
    p = Path(p)
    return json.loads(p.read_text()) if p.exists() else None


def ld_runs():
    dirs = [d for d in sorted((HERE / "LD_final").glob("seed*_S*")) if (d / "certificate.json").exists()]
    dirs.append(HERE / "LD" / "S200")  # seed 60, 200 scenarios, final code
    out = []
    for d in dirs:
        r, c = load(d / "result.json"), load(d / "certificate.json")
        if r and c:
            out.append({"seed": int(r["instance"]["seed"]), "S": int(r["instance"]["scenarios"]),
                        "dir": d, "result": r, "cert": c, "oos": load(d / "out_of_sample.json")})
    return sorted(out, key=lambda x: (x["S"], x["seed"]))


def save(fig, name):
    fig.savefig(FIG / name)
    plt.close(fig)
    print("wrote", name)


def write_csv(name, rows):
    if not rows:
        return
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(TAB / name, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    print("wrote", name)


def jitter(i, n, width=0.2):
    return (i - (n - 1) / 2) * width / max(n - 1, 1)


def trajectory(r):
    """(time, lb, ub) events of an A2-LD run, from phase durations (instance build of a few s omitted)."""
    t, res = r["result"]["timings"], r["result"]
    t_ls = t["model_construction_seconds"]
    ev = [(t_ls + h["time"], None, h["upper"]) for h in res["lshaped"]["history"] if np.isfinite(h["upper"])]
    t1 = t_ls + t["lshaped_seconds"] + t.get("repair_seconds", 0) + t["recourse_seconds"]
    lp_cand = next(c for c in res["candidates"] if c["name"] == "LP-rounded")
    ev.append((t1, lp_cand["lb"], None))
    t2 = t1 + t["lagrangian_seconds"]
    ev.append((t2, None, res["ub_lagrangian"]))
    t3 = r["cert"]["end_to_end_seconds"]
    ev.append((t3, r["cert"]["lb"], None))
    lb, ub, rows = -np.inf, np.inf, []
    for tt, l, u in ev:
        if l is not None:
            lb = max(lb, l)
        if u is not None:
            ub = min(ub, u)
        rows.append((tt, lb, ub))
    return rows


def main():
    runs = ld_runs()
    sizes = sorted({r["S"] for r in runs})
    seeds = sorted({r["seed"] for r in runs})
    s60 = {r["S"]: r for r in runs if r["seed"] == 60}
    a1 = {S: load(HERE / "A1" / ("S%d" % S) / "experiment_result.json") for S in (50, 100)}

    # ---------------- tables ----------------
    rows = []
    for r in runs:
        t, c = r["result"]["timings"], r["cert"]
        mem = r["result"].get("worker_memory") or []
        rows.append({"seed": r["seed"], "scenarios": r["S"], "lb": round(c["lb"], 1),
                     "ub_lagrangian": round(c["ub_lagrangian"], 1), "ub_lshaped_lp": round(c["ub_lshaped_lp"], 1),
                     "certified_gap": round(c["rel_gap"], 5), "end_to_end_s": round(c["end_to_end_seconds"], 1),
                     "model_construction_s": round(t["model_construction_seconds"], 1),
                     "lshaped_s": round(t["lshaped_seconds"], 1), "recourse_s": round(t["recourse_seconds"], 1),
                     "lagrangian_s": round(t["lagrangian_seconds"], 1),
                     "zeta_refinement_s": round(t["zeta_refinement_seconds"], 1),
                     "lshaped_iterations": r["result"]["lshaped"]["iterations"],
                     "workers_peak_private_gb": round(sum(m.get("peak_private_mb", 0) for m in mem) / 1024, 2),
                     "var": c["best_solution"]["var"], "cvar": round(c["best_solution"]["cvar"], 2),
                     "audit_feasible": c["audit_feasible"], "target_met": c["target_met"]})
    write_csv("a2ld_runs.csv", rows)

    comp = []
    for S in (50, 100):
        r = s60.get(S)
        if r:
            comp.append({"method": "A2-LD", "scenarios": S, "lb": r["cert"]["lb"], "ub": r["cert"]["ub"],
                         "gap": r["cert"]["rel_gap"], "seconds": r["cert"]["end_to_end_seconds"]})
        a = a1.get(S)
        if a:
            res = a["result"]
            ub = res.get("bound")
            comp.append({"method": "A1 (warm-started EF)", "scenarios": S, "lb": res["objective"], "ub": ub,
                         "gap": (ub - res["objective"]) / res["objective"] if ub else None,  # (UB-LB)/LB
                         "seconds": a["timings"]["end_to_end_seconds"]})
    a2r = load(HERE / "A2_rerun" / "S50" / "result.json")
    if a2r:
        c = a2r["certificate"]
        comp.append({"method": "A2 (consensus, scenario bounds)", "scenarios": 50, "lb": c["lb"], "ub": c["ub"],
                     "gap": c["rel_gap"], "seconds": a2r["timings"].get("end_to_end_seconds")})
    write_csv("method_comparison_seed60.csv", comp)

    # ---------------- fig01 runtime vs scenario count ----------------
    fig, ax = plt.subplots(figsize=(5.4, 3.3))
    for S in sizes:
        ts = [r["cert"]["end_to_end_seconds"] for r in runs if r["S"] == S]
        ax.plot([S] * len(ts), ts, "o", color=C1, ms=6, mec="white", mew=1, alpha=0.9,
                label="A2-LD (seeds 60-64)" if S == sizes[0] else None)
    med = [np.median([r["cert"]["end_to_end_seconds"] for r in runs if r["S"] == S]) for S in sizes]
    ax.plot(sizes, med, color=C1, lw=1.5)
    a1pts = [(S, a1[S]["timings"]["end_to_end_seconds"]) for S in (50, 100) if a1.get(S)]
    if a1pts:
        ax.plot(*zip(*a1pts), "s-", color=C2, ms=6, mec="white", lw=1.5, label="A1 warm-started EF (seed 60)")
        for S, v in a1pts:
            if a1[S]["result"].get("bound") is None:
                ax.annotate("no bound", (S, v), textcoords="offset points", xytext=(6, -3), fontsize=7.5, color=INK2)
    ax.axhline(3600, color=INK2, lw=1, ls="--")
    ax.text(205, 3600, "1 h", color=INK2, va="center", fontsize=8)
    ax.set_xticks(sizes)
    ax.set_xlabel("scenarios (unreduced)")
    ax.set_ylabel("end-to-end time (s)")
    ax.set_ylim(0, 5600)
    ax.set_title("End-to-end runtime vs scenario count")
    ax.legend(loc="upper left")
    save(fig, "fig01_runtime_vs_scenarios.png")

    # ---------------- fig02 peak memory ----------------
    fig, ax = plt.subplots(figsize=(5.4, 3.3))
    mem_pts = [(r["S"], sum(m.get("peak_private_mb", 0) for m in r["result"].get("worker_memory") or []) / 1024)
               for r in runs]
    ax.plot(*zip(*mem_pts), "o", color=C1, ms=6, mec="white", label="A2-LD: 16 workers, sum of peaks")
    a1m = [(S, a1[S]["memory"]["peak_private_mb"] / 1024) for S in (50, 100) if a1.get(S)]
    if a1m:
        ax.plot(*zip(*a1m), "s-", color=C2, ms=6, mec="white", lw=1.5, label="A1: extensive-form solver process")
    ax.set_xticks(sizes)
    ax.set_xlabel("scenarios (unreduced)")
    ax.set_ylabel("peak private memory (GB)")
    ax.set_ylim(0, None)
    ax.set_title("Peak memory vs scenario count")
    ax.legend(loc="upper left")
    save(fig, "fig02_peak_memory.png")

    # ---------------- fig03 / fig04 trajectories ----------------
    fig, ax = plt.subplots(figsize=(6.2, 3.5))
    gap_fig, gax = plt.subplots(figsize=(6.2, 3.3))
    for S, r in sorted(s60.items()):
        tr = trajectory(r)
        col = SIZE_COLOR.get(S, C4)
        t = [e[0] for e in tr]
        ax.step(t, [e[2] for e in tr], where="post", color=col, lw=1.6, label="%d scen.: upper bound" % S)
        lbp = [(e[0], e[1]) for e in tr if np.isfinite(e[1])]
        ax.step(*zip(*lbp), where="post", color=col, lw=1.6, ls="--", label="%d scen.: best plan" % S)
        gp = [(e[0], 100 * (e[2] - e[1]) / e[1]) for e in tr if np.isfinite(e[1]) and np.isfinite(e[2])]
        gax.step(*zip(*gp), where="post", color=col, lw=1.8, label="%d scenarios" % S)
        gax.plot(gp[-1][0], gp[-1][1], "o", color=col, mec="white")
    ax.set_ylim(78000, 95000)
    ax.set_xlabel("seconds since start")
    ax.set_ylabel("objective")
    ax.set_title("Primal and dual bound trajectories, A2-LD (seed 60)")
    ax.legend(ncol=3, fontsize=7, loc="lower center", bbox_to_anchor=(0.5, -0.42))
    save(fig, "fig03_bound_trajectories.png")
    gax.axhline(5, color=INK2, lw=1, ls="--")
    gax.text(10, 5.1, "5% target", color=INK2, fontsize=8, va="bottom")
    gax.set_ylim(0, 12)
    gax.set_xlabel("seconds since start")
    gax.set_ylabel("certified gap (%)")
    gax.set_title("Certified gap vs time, A2-LD (seed 60)")
    gax.legend()
    save(gap_fig, "fig04_gap_vs_time.png")

    # ---------------- fig05 candidate-plan quality ----------------
    best_ub = {S: min(r["cert"]["ub"] for r in runs if r["S"] == S and r["seed"] == 60) for S in s60}
    for S, d in ((50, "LD/S50"), (100, "LD/S100")):
        c = load(HERE / d / "certificate.json")
        if c and S in best_ub:
            best_ub[S] = min(best_ub[S], c["ub"])
    cand = []
    for S, r in sorted(s60.items()):
        lp = next(c for c in r["result"]["candidates"] if c["name"] == "LP-rounded")
        cand.append({"scenarios": S, "candidate": "LP-rounded (A2-LD)", "objective": lp["lb"]})
        cand.append({"scenarios": S, "candidate": "LP-rounded + zeta refinement (A2-LD final)", "objective": r["cert"]["lb"]})
    for S, d in ((50, "LD/S50"), (100, "LD/S100")):
        rr = load(HERE / d / "result.json")
        if rr:
            cc = next((c for c in rr["candidates"] if c["name"] == "Lagrangian-consensus"), None)
            if cc:
                cand.append({"scenarios": S, "candidate": "mean of Lagrangian plans", "objective": cc["lb"]})
    for S in (50, 100):
        if a1.get(S):
            cand.append({"scenarios": S, "candidate": "mean of wait-and-see plans (A1 warm start)",
                         "objective": a1[S]["warm_start_report"]["start_objective"]})
    for c in cand:
        c["best_certified_ub"] = best_ub.get(c["scenarios"])
        c["gap_to_best_ub"] = (c["best_certified_ub"] - c["objective"]) / c["objective"] if c["best_certified_ub"] else None
    write_csv("candidate_quality_seed60.csv", cand)
    fig, ax = plt.subplots(figsize=(6.0, 3.4))
    kinds = [("mean of wait-and-see plans (A1 warm start)", C2, "s"), ("mean of Lagrangian plans", C5, "D"),
             ("LP-rounded (A2-LD)", C3, "^"), ("LP-rounded + zeta refinement (A2-LD final)", C1, "o")]
    for k, (name, col, mk) in enumerate(kinds):
        pts = [(sizes.index(c["scenarios"]) + jitter(k, len(kinds), 0.3), 100 * c["gap_to_best_ub"])
               for c in cand if c["candidate"] == name and c["gap_to_best_ub"] is not None]
        if pts:
            ax.plot(*zip(*pts), mk, color=col, ms=7, mec="white", label=name, linestyle="none")
    ax.axhline(5, color=INK2, lw=1, ls="--")
    ax.set_xticks(range(len(sizes)), ["%d" % s for s in sizes])
    ax.set_xlim(-0.5, len(sizes) - 0.5)
    ax.set_ylim(0, None)
    ax.set_xlabel("scenarios (seed 60)")
    ax.set_ylabel("gap to best certified\nupper bound (%)")
    ax.set_title("Quality of candidate plans vs scenario count")
    ax.legend(fontsize=7, loc="lower center", bbox_to_anchor=(0.5, -0.55), ncol=2)
    save(fig, "fig05_candidate_quality.png")

    # ---------------- fig06 upper-bound strength ----------------
    ub_rows = []
    for S, r in sorted(s60.items()):
        lb = max(x["cert"]["lb"] for x in runs if x["S"] == S and x["seed"] == 60)
        ub_rows.append({"scenarios": S, "bound": "L-shaped LP (A2-LD)", "value": r["cert"]["ub_lshaped_lp"], "best_lb": lb})
        ub_rows.append({"scenarios": S, "bound": "Lagrangian, MILP subproblems (A2-LD)", "value": r["cert"]["ub_lagrangian"], "best_lb": lb})
    v50 = load(HERE / "validation" / "ld_check_S50.json")
    if v50 and 50 in s60:
        ub_rows.append({"scenarios": 50, "bound": "extensive-form LP (direct)", "value": v50["ef_lp"], "best_lb": s60[50]["cert"]["lb"]})
    if a1.get(50) and 50 in s60:
        ub_rows.append({"scenarios": 50, "bound": "A1 EF root bound (HiGHS)", "value": a1[50]["result"]["bound"], "best_lb": s60[50]["cert"]["lb"]})
    if a2r and 50 in s60:
        ub_rows.append({"scenarios": 50, "bound": "independent scenarios, CVaR-dual (A2)", "value": a2r["certificate"]["ub"],
                        "best_lb": s60[50]["cert"]["lb"]})
        ws = a2r.get("wait_and_see", {}).get("bound")
        if ws:
            ub_rows.append({"scenarios": 50, "bound": "independent scenarios, wait-and-see (A2)", "value": ws,
                            "best_lb": s60[50]["cert"]["lb"]})
    for u in ub_rows:
        u["gap_vs_best_lb"] = (u["value"] - u["best_lb"]) / u["best_lb"]
    write_csv("upper_bound_strength_seed60.csv", ub_rows)
    order = ["independent scenarios, wait-and-see (A2)", "independent scenarios, CVaR-dual (A2)",
             "L-shaped LP (A2-LD)", "extensive-form LP (direct)", "A1 EF root bound (HiGHS)",
             "Lagrangian, MILP subproblems (A2-LD)"]
    cols = {order[0]: "#9c9c9c", order[1]: C5, order[2]: C2, order[3]: C4, order[4]: "#6a4ce2", order[5]: C1}
    present = [b for b in order if any(u["bound"] == b for u in ub_rows)]
    fig, ax = plt.subplots(figsize=(6.4, 3.5))
    w = 0.8 / max(len(present), 1)
    for k, b in enumerate(present):
        pts = [(sizes.index(u["scenarios"]) + (k - (len(present) - 1) / 2) * w, 100 * u["gap_vs_best_lb"])
               for u in ub_rows if u["bound"] == b]
        ax.bar(*zip(*pts), width=w * 0.92, color=cols[b], label=b)
    ax.axhline(5, color=INK2, lw=1, ls="--")
    ax.set_xticks(range(len(sizes)), ["%d" % s for s in sizes])
    ax.set_xlabel("scenarios (seed 60)")
    ax.set_ylabel("bound minus best plan (% of plan)")
    ax.set_title("Upper-bound strength by bound type")
    ax.grid(axis="x", visible=False)
    ax.legend(fontsize=7, ncol=2, loc="lower center", bbox_to_anchor=(0.5, -0.5))
    save(fig, "fig06_upper_bound_strength.png")

    # ---------------- fig07 parallel speedup and efficiency ----------------
    sc = load(HERE / "stageB" / "S50_scaling.json")
    if sc and "speedup" in sc[-1]:
        write_csv("stageB_scaling.csv", sc)
        w = [r["workers"] for r in sc]
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.4, 3.2))
        ax1.plot(w, w, color=INK2, lw=1, ls="--", label="ideal")
        ax1.plot(w, [r["speedup"] for r in sc], "o-", color=C1, mec="white", label="measured")
        ax1.axvline(16, color=AXIS, lw=1)
        ax1.text(16.4, 1, "16 cores", color=INK2, fontsize=7.5)
        ax1.set_xlabel("worker processes (1 thread each)")
        ax1.set_ylabel("speedup over 1 worker")
        ax1.set_title("Speedup")
        ax1.legend(loc="upper left")
        ax2.plot(w, [100 * r["efficiency"] for r in sc], "o-", color=C1, mec="white")
        ax2.set_ylim(0, 110)
        ax2.axvline(16, color=AXIS, lw=1)
        ax2.set_xlabel("worker processes")
        ax2.set_ylabel("efficiency (%)")
        ax2.set_title("Efficiency")
        fig.suptitle("Fixed-plan evaluation of 50 scenarios (seed 60)", x=0.02, ha="left", fontsize=9, color=INK2)
        save(fig, "fig07_parallel_speedup_efficiency.png")
    else:
        print("skip fig07: stageB/S50_scaling.json not complete")

    # ---------------- fig08 runtime breakdown ----------------
    phases = [("model_construction_seconds", "model construction", "#9c9c9c"),
              ("lshaped_seconds", "L-shaped LP bound", C1),
              ("recourse_seconds", "plan evaluation (recourse)", C2),
              ("lagrangian_seconds", "Lagrangian MILP bound", C3),
              ("zeta_refinement_seconds", "zeta refinement", "#6a4ce2")]
    fig, ax = plt.subplots(figsize=(6.0, 2.9))
    sel = [s60[S] for S in sorted(s60)]
    for i, r in enumerate(sel):
        left = 0
        for key, lab, col in phases:
            v = r["result"]["timings"].get(key, 0.0)
            ax.barh(i, v, left=left, color=col, edgecolor="white", linewidth=1.5, height=0.6,
                    label=lab if i == 0 else None)
            left += v
        ax.text(r["cert"]["end_to_end_seconds"] + 40, i, "%.0f s" % r["cert"]["end_to_end_seconds"],
                va="center", color=INK, fontsize=8)
    ax.set_yticks(range(len(sel)), ["%d scenarios" % r["S"] for r in sel])
    ax.axvline(3600, color=INK2, lw=1, ls="--")
    ax.set_xlim(0, 3800)
    ax.set_xlabel("seconds")
    ax.set_title("Runtime by algorithm component, A2-LD (seed 60)")
    ax.grid(axis="y", visible=False)
    ax.legend(ncol=3, loc="lower center", bbox_to_anchor=(0.5, -0.5), fontsize=7.5)
    save(fig, "fig08_runtime_breakdown.png")

    # ---------------- fig09 plan disagreement ----------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.4, 3.0))
    for i, s in enumerate(seeds):
        sub = [r for r in runs if r["seed"] == s and r["result"].get("policy_disagreement")]
        if not sub:
            continue
        xs = [sizes.index(r["S"]) + jitter(i, len(seeds)) for r in sub]
        ax1.plot(xs, [100 * r["result"]["policy_disagreement"]["share_variables_disagreeing"] for r in sub], "o",
                 color=SEED_COLORS[i % 5], ms=6, mec="white", label="seed %d" % s, linestyle="none")
        ax2.plot(xs, [r["result"]["policy_disagreement"]["mean_std"] for r in sub], "o",
                 color=SEED_COLORS[i % 5], ms=6, mec="white", linestyle="none")
    for ax in (ax1, ax2):
        ax.set_xticks(range(len(sizes)), ["%d" % s for s in sizes])
        ax.set_xlim(-0.5, len(sizes) - 0.5)
        ax.set_xlabel("scenarios")
    ax1.set_ylim(0, 100)
    ax1.set_ylabel("variables with disagreement (%)")
    ax1.set_title("Share of first-stage variables")
    ax2.set_ylim(0, None)
    ax2.set_ylabel("mean std. dev. across scenarios")
    ax2.set_title("Spread")
    ax1.legend(ncol=5, loc="lower center", bbox_to_anchor=(1.1, -0.45))
    fig.suptitle("Disagreement among the scenarios' Lagrangian plans", x=0.02, ha="left", fontsize=9, color=INK2)
    save(fig, "fig09_plan_disagreement.png")

    # ---------------- fig10 multi-seed robustness ----------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.4, 3.1))
    for i, s in enumerate(seeds):
        sub = [r for r in runs if r["seed"] == s]
        xs = [sizes.index(r["S"]) + jitter(i, len(seeds)) for r in sub]
        ax1.plot(xs, [100 * r["cert"]["rel_gap"] for r in sub], "o", color=SEED_COLORS[i % 5], ms=6,
                 mec="white", label="seed %d" % s, linestyle="none")
        ax2.plot(xs, [r["cert"]["end_to_end_seconds"] for r in sub], "o", color=SEED_COLORS[i % 5], ms=6,
                 mec="white", linestyle="none")
    ax1.axhline(5, color=INK2, lw=1, ls="--")
    ax1.set_ylim(0, 6)
    ax1.set_ylabel("certified gap (%)")
    ax1.set_title("Certified gap")
    ax2.axhline(3600, color=INK2, lw=1, ls="--")
    ax2.set_ylim(0, 3900)
    ax2.set_ylabel("end-to-end time (s)")
    ax2.set_title("Time")
    for ax in (ax1, ax2):
        ax.set_xticks(range(len(sizes)), ["%d" % s for s in sizes])
        ax.set_xlim(-0.5, len(sizes) - 0.5)
        ax.set_xlabel("scenarios")
    ax1.legend(ncol=5, loc="lower center", bbox_to_anchor=(1.1, -0.45))
    fig.suptitle("A2-LD across seeds 60-64 (dashed: 5% and 1-hour targets)", x=0.02, ha="left", fontsize=9, color=INK2)
    save(fig, "fig10_multiseed_robustness.png")

    # ---------------- fig11 out-of-sample ----------------
    oos_rows = []
    for r in runs:
        if r["oos"]:
            o = r["oos"]
            oos_rows.append({"plan": "A2-LD S%d" % r["S"], "method": "A2-LD", "seed": r["seed"],
                             "scenarios_optimized": r["S"], "in_sample": o["in_sample_objective"],
                             "out_of_sample_500": o["out_of_sample_objective"],
                             "se_mean_profit": o["objective_standard_error_of_mean_profit"],
                             "oos_var": o.get("var"), "oos_cvar": o.get("cvar"),
                             "recourse_max_gap": o.get("recourse_max_gap")})
    for S in (50, 100):
        o = load(HERE / "A1" / ("S%d" % S) / "out_of_sample.json")
        if o:
            oos_rows.append({"plan": "A1 S%d" % S, "method": "A1", "seed": 60, "scenarios_optimized": S,
                             "in_sample": o["in_sample_objective"], "out_of_sample_500": o["out_of_sample_objective"],
                             "se_mean_profit": o["objective_standard_error_of_mean_profit"],
                             "oos_var": o.get("var"), "oos_cvar": o.get("cvar"),
                             "recourse_max_gap": o.get("recourse_max_gap")})
    write_csv("out_of_sample.csv", oos_rows)
    o60 = [o for o in oos_rows if o["seed"] == 60]
    if o60:
        fig, ax = plt.subplots(figsize=(6.2, 3.3))
        x = np.arange(len(o60))
        ax.bar(x - 0.18, [o["in_sample"] for o in o60], width=0.34, color=C1, label="in-sample (optimization scenarios)")
        ax.bar(x + 0.18, [o["out_of_sample_500"] for o in o60], width=0.34, color=C2,
               yerr=[2 * o["se_mean_profit"] for o in o60], ecolor=INK2, capsize=3,
               label="out-of-sample (500 new scenarios), ±2 SE of mean profit")
        ax.set_xticks(x, [o["plan"] for o in o60])
        lo = min(min(o["in_sample"], o["out_of_sample_500"]) for o in o60)
        hi = max(o["out_of_sample_500"] + 2 * o["se_mean_profit"] for o in o60)
        ax.set_ylim(lo - 3000, hi + 1000)
        ax.set_ylabel("objective")
        ax.set_title("In-sample vs out-of-sample objective (seed 60)")
        ax.grid(axis="x", visible=False)
        ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.38), ncol=1)
        save(fig, "fig11_out_of_sample.png")

    # ---------------- fig12 bounds of every run ----------------
    fig, ax = plt.subplots(figsize=(7.4, 3.4))
    x = np.arange(len(runs))
    lb = np.array([r["cert"]["lb"] for r in runs])
    ul = np.array([r["cert"]["ub_lagrangian"] for r in runs])
    up = np.array([r["cert"]["ub_lshaped_lp"] for r in runs])
    ax.vlines(x, lb, up, color=GRID, lw=6)
    ax.plot(x, up, "_", ms=14, mew=2, color=INK2, label="L-shaped LP bound")
    ax.plot(x, ul, "_", ms=14, mew=2.5, color=C1, label="Lagrangian bound (certificate)")
    ax.plot(x, lb, "o", ms=6, color=C2, mec="white", mew=1, label="best plan")
    ax.set_xticks(x, ["S%d\ns%d" % (r["S"], r["seed"]) for r in runs], fontsize=7.5)
    ax.set_ylabel("objective")
    ax.set_title("Bounds of every A2-LD run")
    ax.legend(ncol=3, loc="lower center", bbox_to_anchor=(0.5, -0.38))
    save(fig, "fig12_bounds_per_run.png")


if __name__ == "__main__":
    main()
