"""
Task 3: component ablation of A2-LD from SAVED results (no new solves).

For every final A2-LD run the certificate history records the bounds after
each stage, so the contribution of each component is read off directly:

  stage 1  L-shaped LP bound (UB_LS) + LP-rounded policy evaluated  -> gap_1
  stage 2  + Lagrangian bound with LP-derived multipliers (UB_lag)  -> gap_2
  stage 3  + CVaR (zeta) threshold refinement of the policy          -> gap_3 (final)

Contribution of the Lagrangian tightening = gap_1 - gap_2; of the zeta
refinement = gap_2 - gap_3 (and its LB gain).  The policy-generation
contribution compares the LP-rounded policy with the other candidates that
were evaluated on the same instances (tables/candidate_quality_seed60.csv).

Early termination (simulated from the history): stop at the first stage whose
certified gap is <= 5 %, plus the audit; the benchmarked rule (run_ld.py
--early-stop) is compared in early_stop_benchmark.csv when available.

    python ablation_from_saved.py   -> tables/ablation_components.csv, tables/early_stop_simulated.csv
"""

import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNS = ["LD_final/seed60_S50"] + ["LD_final/seed%d_S100" % s for s in range(60, 65)] + \
       ["LD/S200"] + ["LD_final/seed%d_S200" % s for s in range(61, 65)]


def stages(rec):
    hist = rec["certificate"]["history"]
    def first(prefix):
        return next((h for h in hist if h["event"].startswith(prefix)), None)
    return first("L-shaped"), first("policy LP-rounded"), first("Lagrangian bound"), first("zeta refinement")


def main():
    rows, early = [], []
    for run in RUNS:
        rec = json.loads((HERE / run / "result.json").read_text())
        ls, pol, lag, ref = stages(rec)
        lb1, ub1 = pol["lb"], pol["ub"]
        ub2 = lag["ub"] if lag else ub1
        lb3 = ref["lb"] if ref else lb1
        g1, g2, g3 = (ub1 - lb1) / lb1, (ub2 - lb1) / lb1, (ub2 - lb3) / lb3
        t = rec["timings"]
        end = t["end_to_end_seconds"]
        rows.append({
            "run": run, "scenarios": rec["instance"]["scenarios"], "seed": rec["instance"]["seed"],
            "ub_lshaped": ub1, "lb_lp_rounded": lb1, "gap_stage1_lp_only": g1, "time_stage1": pol["time"],
            "ub_lagrangian": ub2, "gap_stage2_with_lagrangian": g2, "time_stage2": lag["time"] if lag else None,
            "lb_final": lb3, "gap_stage3_final": g3, "time_final": end,
            "lagrangian_gap_reduction_pts": 100 * (g1 - g2), "lagrangian_ub_tightening_rel": (ub1 - ub2) / lb1,
            "refinement_gap_reduction_pts": 100 * (g2 - g3), "refinement_lb_gain_rel": (lb3 - lb1) / lb1,
            "lshaped_seconds": t["lshaped_seconds"], "recourse_seconds": t["recourse_seconds"],
            "lagrangian_seconds": t.get("lagrangian_seconds"), "refinement_seconds": t.get("zeta_refinement_seconds"),
            "audit_feasible": rec["audit"]["feasible"]})
        # simulated early stop at the first stage with gap <= 5 %
        for name, gap, time in (("after LP-rounded policy", g1, pol["time"]),
                                ("after Lagrangian bound", g2, lag["time"] if lag else None),
                                ("complete", g3, end)):
            if gap <= 0.05 and time is not None:
                early.append({"run": run, "scenarios": rec["instance"]["scenarios"], "stop_stage": name,
                              "simulated_seconds": time + t.get("audit_seconds", 0.0), "simulated_gap": gap,
                              "full_seconds": end, "full_gap": g3,
                              "time_saved_rel": 1 - (time + t.get("audit_seconds", 0.0)) / end,
                              "lb_given_up_rel": (lb3 - (lb1 if name != "complete" else lb3)) / lb3})
                break
    out = HERE / "tables"
    for name, data in (("ablation_components.csv", rows), ("early_stop_simulated.csv", early)):
        with open(out / name, "w", newline="") as handle:
            w = csv.DictWriter(handle, fieldnames=list(data[0]))
            w.writeheader()
            w.writerows(data)
    for r in rows:
        print("%-22s gap LP-only %.2f%%  +Lagrangian %.2f%%  +refinement %.2f%%  (Lag -%.2f pts, refine -%.2f pts)"
              % (r["run"], 100 * r["gap_stage1_lp_only"], 100 * r["gap_stage2_with_lagrangian"],
                 100 * r["gap_stage3_final"], r["lagrangian_gap_reduction_pts"], r["refinement_gap_reduction_pts"]))
    for e in early:
        print("%-22s stop %-24s %.0f s (full %.0f s, -%.0f%%)  gap %.2f%% (full %.2f%%)"
              % (e["run"], e["stop_stage"], e["simulated_seconds"], e["full_seconds"], 100 * e["time_saved_rel"],
                 100 * e["simulated_gap"], 100 * e["full_gap"]))


if __name__ == "__main__":
    main()
