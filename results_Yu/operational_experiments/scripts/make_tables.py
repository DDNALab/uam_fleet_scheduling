"""
Tables 1-5 (+ appendix table A1) of the operational experiments, read from the analysis JSON
files and written as Markdown, LaTeX (booktabs) and rendered PDF/PNG in tables/.

  T1  E1 first-stage plans and out-of-sample values (seed 60, 500 scenarios)
  T2  E1 value measures (VSS, VOP, EVPI, TS-CVaR - TS-RN), seeds 60-62
  T3  E2 risk settings (seed 60, 100 paired screening scenarios)
  T4  E4 value of the preparation levers, seeds 60-62
  T5  E6 misspecification (500 paired scenarios per truth)
  A1  E9 ground inventory and hypothetical stand capacities (seed 60, 500 scenarios)
"""

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import opx_lib as X  # noqa: E402

OPX = X.OPX
TAB = OPX / "tables"


def J(p):
    return json.loads((OPX / p).read_text(encoding="utf-8"))


def n(v, d=0):
    return "N/A" if v is None else "{:,.{d}f}".format(v, d=d)


def iv(a, d=0):
    return "N/A" if a is None or None in a else "[%s, %s]" % (n(a[0], d), n(a[1], d))


def pct(m):
    return "%.2f [%.2f, %.2f]" % (m["pct_point"] if "pct_point" in m else m["pct_of_B_lb"], *m["pct_interval"])


def emit(name, title, head, rows, notes):
    md = ["# %s" % title, "", "| " + " | ".join(head) + " |", "|---" * len(head) + "|"]
    md += ["| " + " | ".join(r) + " |" for r in rows]
    md += [""] + ["- " + x for x in notes]
    (TAB / (name + ".md")).write_text("\n".join(md) + "\n", encoding="utf-8")
    esc = lambda s: (s.replace("\\", "\\textbackslash{}").replace("%", "\\%").replace("_", "\\_")
                     .replace("&", "\\&").replace("#", "\\#").replace("Σ", "$\\Sigma$").replace("θ", "$\\theta$")
                     .replace("α", "$\\alpha$").replace("ω", "$\\omega$").replace("φ", "$\\phi$")
                     .replace("−", "--"))
    tex = ["\\begin{table}[htbp]", "\\centering", "\\scriptsize", "\\caption{%s}" % esc(title),
           "\\label{tab:%s}" % name, "\\begin{tabular}{" + "l" * len(head) + "}", "\\toprule",
           " & ".join(esc(h) for h in head) + " \\\\", "\\midrule"]
    tex += [" & ".join(esc(c) for c in r) + " \\\\" for r in rows]
    tex += ["\\bottomrule", "\\end{tabular}", "\\par\\smallskip\\parbox{\\linewidth}{\\footnotesize " +
            " ".join(esc(x) for x in notes) + "}", "\\end{table}"]
    (TAB / (name + ".tex")).write_text("\n".join(tex) + "\n", encoding="utf-8")
    w = max(6.0, 0.95 * sum(max(len(h), *(len(r[i]) for r in rows)) for i, h in enumerate(head)) / 9.5)
    fig, ax = plt.subplots(figsize=(w, 0.25 * (len(rows) + 1) + 0.35))
    ax.axis("off")
    t = ax.table(cellText=rows, colLabels=head, bbox=[0, 0, 1, 1], cellLoc="left", colLoc="left")
    t.auto_set_font_size(False)
    t.set_fontsize(7.5)
    t.auto_set_column_width(range(len(head)))
    for (i, j), c in t.get_celld().items():
        c.set_edgecolor("#d0d0d0")
        c.set_linewidth(0.4)
        if i == 0:
            c.set_facecolor("#eef3fb")
            c.set_text_props(weight="bold")
    ax.set_title(title, loc="left", fontsize=9)
    ax.text(0, -0.04, "\n".join(notes), transform=ax.transAxes, fontsize=6.5, color="#444444", va="top")
    for ext in ("pdf", "png"):
        fig.savefig(TAB / ("%s.%s" % (name, ext)), bbox_inches="tight", dpi=200)
    plt.close(fig)
    print("wrote", name)


def t1():
    r = J("E1_policy_benchmarks/analysis_seed60_seed60_confirm500.json")
    pols = ["EV", "BO", "TS-RN", "TS-CVaR"]
    cert = r.get("training_certificates", {})
    rows = []
    for p in pols:
        m, c = r["metrics"][p], cert.get(p, {})
        g = c.get("rel_gap", c.get("gap"))
        rows.append([p, iv(r["bounds_rn"][p]), iv(r["bounds_ra"][p]), n(m["E_x0"]), n(m["E_planned_departures"]),
                     n(m["E_reserved_charger_periods"]), n(m["E_added"], 1), n(m["E_cancelled"], 1),
                     n(m["E_emergency_charger_periods"], 1), "%.4f" % m["booked_service_rate"],
                     "%.4f" % m["ondemand_service_rate"], n(m["cvar_0.9"], 1),
                     ("%.2f%%" % (100 * g)) if g is not None else "N/A"])
    ws = r["WS"]
    rows.append(["WS", "[%s, %s]" % (n(ws["combined_lower"]), n(ws["bound_sum"])), "N/A"] + ["-"] * 10)
    emit("Table1_E1_policies", "Table 1. First-stage plans and out-of-sample values (seed 60, 500 identical scenarios)",
         ["plan", "RN value [LB, UB]", "RA value [LB, UB]", "x0", "Σn", "Σb", "added", "cancelled", "emergency",
          "booked rate", "on-demand rate", "CVaR90", "train gap"], rows,
         ["Values in $/day. RN = risk-neutral criterion; RA = (α, θ, ω) = (0.9, 22, (2,1)). [LB, UB] bound the "
          "optimized fixed-policy value: LB from recourse incumbents, UB from recourse dual bounds.",
          "Recourse metrics are those of the best risk-neutral recourse found per scenario.",
          "WS: lower value = per-scenario max(WS incumbent, best policy recourse) = %s; incumbent sum %s is a "
          "feasible value, not an upper bound; upper = sum of per-scenario dual bounds." % (
              n(ws["combined_lower"]), n(ws["incumbent_sum"])),
          "EV train gap = relative MIP gap of its time-limited deterministic solve; the others are A2-LD certificates."])


def t2():
    files = [("60 (500)", "E1_policy_benchmarks/analysis_seed60_seed60_confirm500.json"),
             ("61 (100)", "E1_policy_benchmarks/analysis_seed61_seed61_screen100.json"),
             ("62 (100)", "E1_policy_benchmarks/analysis_seed62_seed62_screen100.json")]
    rows = []
    for seed, f in files:
        for m in J(f)["measures"]:
            rows.append([seed, m["measure"].replace(" (risk-adjusted, ", " RA (").replace(" criterion)", ")"),
                         n(m["point_lb_based"]), iv(m["opt_interval"]), pct(m),
                         iv(m.get("boot_ci")) if m.get("boot_ci") else "N/A",
                         m.get("robust_sign") or ("A>B" if m["opt_interval"][0] > 0 else
                                                  ("A<B" if m["opt_interval"][1] < 0 else "undetermined"))])
    emit("Table2_E1_value_measures", "Table 2. Value of the stochastic solution, of preparation and of perfect "
         "information (paired, identical scenarios)",
         ["seed (scenarios)", "measure", "LB-based point", "optimization interval", "% [interval]",
          "paired bootstrap (LB choices)", "sign"], rows,
         ["VSS = Z(TS-RN) - Z(EV); VOP = Z(TS-RN) - Z(BO); EVPI = Z(WS) - Z(TS-RN); RA rows use TS-CVaR and the "
          "risk-adjusted criterion. Denominator: LB of Z(TS-RN) (RA rows: RA LB of Z(TS-CVaR)).",
          "Optimization interval = [LB_A - UB_B, UB_A - LB_B]; 'undetermined' means it contains 0. The bootstrap "
          "interval reflects sampling only; insignificance is not evidence of equivalence."])


def t3():
    r = J("E2_risk_aversion/analysis_seed60_screen100.json")
    rows = [[x["setting"].replace("theta", "θ").replace("alpha", "α").replace("omega", "ω"), iv([x["rn_lb"], x["rn_ub"]]),
             iv([x["own_lb"], x["own_ub"]]), n(x["base_ref_lb"]), n(x["x0"]), n(x["planned"]), n(x["reserved"]),
             n(x["E_profit"]), n(x["cvar90"], 1), "%.4f" % x["ondemand_rate"]] for x in r["rows"]]
    viol = [c for c in r["monotonicity"] if c["profit_nonincreasing"] == "VIOLATED"]
    emit("Table3_E2_risk", "Table 3. Risk aversion: plans trained at each (α, θ, ω) (seed 60, 100 paired screening "
         "scenarios)", ["setting", "RN value [LB, UB]", "own objective [LB, UB]", "base-ref LB", "x0", "Σn", "Σb",
                        "E profit", "CVaR90", "on-demand rate"], rows,
         ["Base setting (0.9, 22, (2,1)); one parameter varied per row. E profit and CVaR90 are those of the "
          "recourse chosen for the plan's own objective; base-ref LB re-coordinates its recourse candidates at the "
          "base setting.", "Monotonicity along θ was checked, not imposed: %d violation(s) beyond the optimization "
          "bounds." % len(viol)])


def t4():
    r = J("E4_preparation_ablation/analysis_seed60.json")
    lab = {"no_reservation": "charger reservations b", "min_departures": "commitments n (min Σn)",
           "no_fleet": "initial fleet x0", "no_fleet+no_reservation": "x0 and b",
           "min_departures+no_reservation": "n and b"}
    rows = []
    for b in r["blocks"]:
        for c in b["comparisons"]:
            rows.append([b["evaluation"].split(" ")[0], lab[c["B"]], n(c["rn_lb_point"]), iv(c["rn_interval"]),
                         pct(c), iv(c.get("boot_ci")), c["sign"].replace(" by optimization bounds", "")])
    emit("Table4_E4_levers", "Table 4. Value of each preparation lever (full plan minus ablated plan; paired)",
         ["evaluation", "lever removed", "LB-based point", "optimization interval", "% of ablated LB [interval]",
          "paired bootstrap", "sign"], rows,
         ["Full plan = TS-CVaR; ablations retrained with the lever removed (x0 = 0; Σn fixed at its minimum feasible "
          "total; b = 0). Risk-neutral criterion. Denominator: LB of Z(ablated plan)."])


def t5():
    r = J("E6_dependence/analysis_seed60.json")
    rows = []
    for b in r["truths"]:
        own = next(x for x in b["rows"] if x["label"] == b["truth"])
        rows.append([b["truth"], b["truth"] + " (correct)", iv(own["rn"]), "-", "-", "%.4f" % own["metrics"]
                     ["ondemand_service_rate"], n(own["metrics"]["cvar_0.9"], 1)])
        for c in b["comparisons"]:
            x = next(y for y in b["rows"] if y["name"] == c["A"])
            rows.append([b["truth"], c["A"], iv(x["rn"]), iv(c["rn_interval"]), pct(c),
                         "%.4f" % x["metrics"]["ondemand_service_rate"], n(x["metrics"]["cvar_0.9"], 1)])
    emit("Table5_E6_misspecification", "Table 5. Planning under a misspecified dependence model (500 paired "
         "scenarios per truth, risk-neutral criterion)",
         ["truth", "plan trained on", "RN value [LB, UB]", "regret interval", "% of correct LB [interval]",
          "on-demand rate", "CVaR90"], rows,
         ["Regret = Z(plan) - Z(correct plan) on the truth's scenarios. U0r: independent raw inputs (marginals not "
          "matched); U0m: independent, matched marginals; U1: arrival-demand dependence only; U2: full (base); "
          "U3: stronger dependence.", "Evaluated with the risk-neutral criterion only (no risk-adjusted bound)."])


def a1():
    r = J("E9_ground_inventory/inventory_seed60_seed60_confirm500.json")
    caps = r["stand_capacities_hypothetical"]
    rows = []
    for p in ["EV", "BO", "TS-RN", "TS-CVaR"]:
        q = r["policies"][p]
        rows.append([p, n(q["x0"]), n(q["peak"]["mean"], 1), n(q["peak"]["q95"], 1), n(q["end_of_day"]["mean"], 1),
                     n(q["peak_waiting_charge"]["mean"], 1)] +
                    ["%.0f%%" % (100 * q["stand_capacity"][str(k)]["p_exceed"]) for k in caps if k in (100, 150, 200)])
    emit("TableA1_E9_inventory", "Table A1. Ground inventory and hypothetical stand capacities (seed 60, 500 scenarios)",
         ["plan", "x0", "peak mean", "peak q95", "end-of-day mean", "peak awaiting charge", "P(>100)", "P(>150)",
          "P(>200)"], rows,
         ["Inventory before departures = x0 + cumulative arrivals - earlier departures; excess aircraft are not "
          "removed. Stand capacities are hypothetical screening values, not documented capacities of a DFW vertiport.",
          "70%% SoC range check: %.0f kWh at departure, longest one-way leg %.1f miles; covered if the aircraft "
          "uses at most %s kWh/mile at reserves of %s of battery. The model has no flight-energy parameter, so "
          "feasibility depends on the aircraft type and is not established here." % (
              r["soc_range_check"]["departure_energy_kwh"], r["soc_range_check"]["max_destination_miles"],
              "/".join("%.2f" % x["max_supported_kwh_per_mile_at_longest_leg"] for x in r["soc_range_check"]["rows"]),
              "/".join("%.0f%%" % (100 * x["assumed_reserve_share_of_battery"]) for x in r["soc_range_check"]["rows"]))])


if __name__ == "__main__":
    for f in (t1, t2, t3, t4, t5, a1):
        try:
            f()
        except Exception as e:
            print("FAILED", f.__name__, repr(e))
