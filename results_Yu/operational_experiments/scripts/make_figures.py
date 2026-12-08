"""
Figures 1-8 of the operational experiments (PDF + PNG in figures/).  Every value is read from
the analysis JSON files; nothing is typed in.  Optimized fixed-policy values are drawn as
[LB, UB] intervals (never as points that suggest optimality).

  1  E1 policy values (RN and RA criteria, seeds 60-62)
  2  E1 value measures VSS / VOP / EVPI (optimization intervals, % of stated denominator)
  3  E2 risk frontier (expected profit vs CVaR90 along theta, alpha, omega)
  4  E3 booking share x chargers heatmaps
  5  E4 value of each preparation lever (seeds 60-62)
  6  E5 / E7 / E8 sensitivity of the optimized value (intervals)
  7  E6 misspecification cost under two truths
  8  E9 ground inventory over the day with hypothetical stand capacities
"""

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import opx_lib as X  # noqa: E402

OPX = X.OPX
FIG = OPX / "figures"
FIG.mkdir(exist_ok=True)

# reference palette (dataviz skill), light mode; categorical slots in fixed order
C = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
SEQ = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
POLC = {"EV": C[0], "BO": C[1], "TS-RN": C[2], "TS-CVaR": C[6], "WS": INK2}

plt.rcParams.update({"font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
                     "legend.frameon": False, "savefig.dpi": 200, "font.family": "DejaVu Sans"})


def J(p):
    return json.loads((OPX / p).read_text(encoding="utf-8"))


def save(fig, name):
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(FIG / ("%s.%s" % (name, ext)), bbox_inches="tight")
    plt.close(fig)
    print("wrote", name)


def ivl(ax, y, lo, hi, color, label=None, h=0.28):
    """horizontal interval bar with rounded caps"""
    ax.plot([lo, hi], [y, y], color=color, lw=6, solid_capstyle="round", label=label)


# --------------------------------------------------------------------------- 1
def fig1():
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6), sharey=True)
    pols = ["EV", "BO", "TS-RN", "TS-CVaR"]
    evs = [("seed 60 (500 OOS)", "E1_policy_benchmarks/analysis_seed60_seed60_confirm500.json"),
           ("seed 61 (100 screen)", "E1_policy_benchmarks/analysis_seed61_seed61_screen100.json"),
           ("seed 62 (100 screen)", "E1_policy_benchmarks/analysis_seed62_seed62_screen100.json")]
    for ax, key, title in ((axes[0], "bounds_rn", "risk-neutral value"),
                           (axes[1], "bounds_ra", "risk-adjusted value")):
        yt, yl = [], []
        y = 0
        for lab, f in evs:
            if not (OPX / f).exists():
                continue
            r = J(f)
            for p in pols:
                lo, hi = r[key][p]
                ivl(ax, y, lo / 1e3, hi / 1e3, POLC[p], label=p if (lab == evs[0][0] and ax is axes[0]) else None)
                yt.append(y)
                yl.append("%s | %s" % (lab.split(" (")[0], p))
                y += 1
            y += 0.8
        ax.set_yticks(yt, yl)
        ax.invert_yaxis()
        ax.set_xlabel("%s, k$/day [LB, UB]" % title)
        ax.grid(axis="y", visible=False)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=4, fontsize=8,
               bbox_to_anchor=(0.5, -0.06))
    axes[1].set_title("risk setting (α, θ, ω) = (0.9, 22, (2,1))", fontsize=8, loc="left", color=INK2)
    fig.suptitle("Figure 1. Out-of-sample value of each first-stage plan (optimization intervals)", x=0.01,
                 ha="left", fontsize=10, color=INK)
    save(fig, "fig1_E1_policy_values")


# --------------------------------------------------------------------------- 2
def fig2():
    fig, ax = plt.subplots(figsize=(8, 3.4))
    files = [("seed 60, 500", "E1_policy_benchmarks/analysis_seed60_seed60_confirm500.json"),
             ("seed 61, 100", "E1_policy_benchmarks/analysis_seed61_seed61_screen100.json"),
             ("seed 62, 100", "E1_policy_benchmarks/analysis_seed62_seed62_screen100.json")]
    names = ["VSS", "VOP", "EVPI", "TS-CVaR - TS-RN (risk-neutral criterion)"]
    short = {"VSS": "VSS", "VOP": "VOP", "EVPI": "EVPI", names[3]: "TS-CVaR minus TS-RN"}
    yt, yl, y = [], [], 0
    for i, nm in enumerate(names):
        for j, (lab, f) in enumerate(files):
            ms = {m["measure"]: m for m in J(f)["measures"]}
            if nm not in ms:
                continue
            m = ms[nm]
            ivl(ax, y, *m["pct_interval"], C[j], label=lab if i == 0 else None)
            ax.plot(m["pct_point"], y, "o", ms=5, color="white", mec=C[j], mew=1.5)
            yt.append(y)
            yl.append(short[nm])
            y += 1
        y += 0.6
    ax.axvline(0, color=INK2, lw=0.8)
    ax.set_yticks(yt, yl)
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("% of LB of Z(TS-RN); bar = optimization interval, dot = LB-based point")
    ax.legend(loc="lower right", fontsize=8)
    ax.set_title("Figure 2. Value measures, risk-neutral criterion (EVPI: seed 60 only)", loc="left", fontsize=10)
    save(fig, "fig2_E1_value_measures")


# --------------------------------------------------------------------------- 3
def fig3():
    r = J("E2_risk_aversion/analysis_seed60_screen100.json")
    fig, ax = plt.subplots(figsize=(6.4, 4))
    th = [x for x in r["rows"] if x["setting"].startswith("theta")]
    oth = [x for x in r["rows"] if not x["setting"].startswith("theta")]
    # points only: joining them would suggest a frontier shape the bounds cannot resolve
    for x in th:
        ax.plot(x["cvar90"], x["E_profit"] / 1e3, "o", ms=8, color=C[0], mec="white", mew=2, zorder=3)
        ax.annotate(x["setting"].replace("theta", "θ"), (x["cvar90"], x["E_profit"] / 1e3), xytext=(6, 4),
                    textcoords="offset points", fontsize=8, color=INK)
    for i, x in enumerate(oth):
        ax.plot(x["cvar90"], x["E_profit"] / 1e3, "s", ms=7, color=C[1 + i], mec="white", mew=1.5,
                label=x["setting"].replace("alpha", "α").replace("omega", "ω"))
    ax.set_xlabel("CVaR90 of loss 2U_B + U_O (own recourse), passengers")
    ax.set_ylabel("expected net profit, thousand $")
    ax.legend(fontsize=8, loc="lower right")
    tol = max(x["rn_ub"] - x["rn_lb"] for x in r["rows"]) / 1e3
    ax.set_title("Figure 3. Risk frontier (seed 60, 100 paired scenarios)\n"
                 "differences are below the optimization bounds (largest RN gap %.1f k$)" % tol, loc="left",
                 fontsize=10)
    save(fig, "fig3_E2_risk_frontier")


# --------------------------------------------------------------------------- 4
def fig4():
    r = J("E3_booking_charging/analysis_seed60.json")
    phis, ms = [0.0, 0.2, 0.4, 0.6, 0.8], [20, 25, 35, 45]
    grids = {"value LB (k$/day)": lambda x: x["rn"][0] / 1e3,
             "on-demand service rate (%)": lambda x: 100 * x["metrics"]["ondemand_service_rate"],
             "emergency charger-periods": lambda x: x["metrics"]["E_emergency_charger_periods"]}
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.4))
    for ax, (t, fun) in zip(axes, grids.items()):
        M = np.full((len(phis), len(ms)), np.nan)
        for x in r["rows"]:
            M[phis.index(round(x["phi"], 1)), ms.index(int(x["m"]))] = fun(x)
        cmap = matplotlib.colors.LinearSegmentedColormap.from_list("seq", SEQ)
        im = ax.imshow(M, cmap=cmap, aspect="auto", origin="lower")
        for i in range(len(phis)):
            for j in range(len(ms)):
                v = M[i, j]
                txt = "n/a" if np.isnan(v) else ("%.1f" % v)
                dark = not np.isnan(v) and (v - np.nanmin(M)) / max(1e-9, np.nanmax(M) - np.nanmin(M)) > 0.55
                ax.text(j, i, txt, ha="center", va="center", fontsize=8, color="white" if dark else INK)
        ax.set_xticks(range(len(ms)), [str(m) for m in ms])
        ax.set_yticks(range(len(phis)), ["%d%%" % (100 * p) for p in phis])
        ax.set_xlabel("chargers m")
        ax.set_ylabel("booking share φ")
        ax.set_title(t, fontsize=9, loc="left")
        ax.grid(False)
        fig.colorbar(im, ax=ax, shrink=0.8)
    fig.suptitle("Figure 4. Booking share × charging capacity (seed 60, 100 CRN scenarios; all cells structurally "
                 "feasible)", x=0.01, ha="left", fontsize=10)
    save(fig, "fig4_E3_heatmaps")


# --------------------------------------------------------------------------- 5
def fig5():
    r = J("E4_preparation_ablation/analysis_seed60.json")
    fig, ax = plt.subplots(figsize=(8, 3.6))
    yt, yl, y = [], [], 0
    order = ["no_reservation", "min_departures", "no_fleet", "no_fleet+no_reservation", "min_departures+no_reservation"]
    lab = {"no_reservation": "charger reservations b", "min_departures": "departure commitments n (vs min Σn)",
           "no_fleet": "initial fleet x0", "no_fleet+no_reservation": "x0 and b together",
           "min_departures+no_reservation": "n and b together"}
    blocks = r["blocks"]
    for k in order:
        for j, b in enumerate(blocks):
            for c in b["comparisons"]:
                if c["B"] == k:
                    tag = b["evaluation"].split(" ")[0]
                    ivl(ax, y, *c["pct_interval"], C[j % 8], label=tag if k == order[0] else None)
                    ax.plot(c["pct_of_B_lb"], y, "o", ms=5, color="white", mec=C[j % 8], mew=1.5)
                    yt.append(y)
                    yl.append(lab[k])
                    y += 1
        y += 0.6
    ax.axvline(0, color=INK2, lw=0.8)
    ax.set_yticks(yt, yl)
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("value of the lever = Z(full) − Z(ablated), % of LB of Z(ablated)")
    ax.legend(fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=4)
    ax.set_title("Figure 5. Value of each preparation lever (paired, risk-neutral criterion)", loc="left",
                 fontsize=10)
    save(fig, "fig5_E4_levers")


# --------------------------------------------------------------------------- 6
def fig6():
    r5 = J("E5_aircraft_readiness/analysis_seed60.json")
    r7 = J("E7_economic_robustness/analysis_seed60.json")
    r8 = J("E8_temporal_resolution/analysis_seed60.json") if (OPX / "E8_temporal_resolution/analysis_seed60.json").exists() else None
    dropped = []
    fig, ax = plt.subplots(figsize=(8, 4.8))
    rows = [(x["name"], x["rn"], C[0]) for x in r5["rows"]]
    # premium = adjustment unit cost / first-stage unit cost; the base premium is 2x
    plab = lambda n: "%s premium %s (base 2x)" % tuple(n.split("_x")[0:1] + [n.split("_x")[1] + "x"])
    rows += [(plab(x["name"]), x["rn"], C[1]) for x in r7["premiums"]["rows"][1:]]
    if r8:
        # a row without an informative LB (5 min: failed primal recovery) is omitted and named in the title
        rows += [("resolution " + x["name"], x["rn"], C[2]) for x in r8["rows"] if x["rn"][0] > 0]
        dropped = [x["name"] for x in r8["rows"] if x["rn"][0] <= 0]
    for y, (n, (lo, hi), c) in enumerate(rows):
        ivl(ax, y, lo / 1e3, hi / 1e3, c)
    ax.set_yticks(range(len(rows)), [n for n, _, _ in rows])
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("optimized value under its own parameters, k$/day [LB, UB] (risk-neutral)")
    for c, t in ((C[0], "E5 readiness / resources"), (C[1], "E7 adjustment premiums"), (C[2], "E8 time resolution")):
        ax.plot([], [], color=c, lw=6, label=t)
    ax.legend(fontsize=8, loc="lower right")
    note = ("\nomitted: resolution %s (no informative LB; see report §9)" % ", ".join(dropped)) if r8 and dropped else ""
    ax.set_title("Figure 6. Sensitivity of the optimized plan value (each row its own objective)" + note, loc="left",
                 fontsize=10)
    save(fig, "fig6_sensitivity")


# --------------------------------------------------------------------------- 7
def fig7():
    r = J("E6_dependence/analysis_seed60.json")
    fig, ax = plt.subplots(figsize=(8, 3.4))
    yt, yl, y = [], [], 0
    for j, b in enumerate(r["truths"]):
        for c in b["comparisons"]:
            ivl(ax, y, *c["pct_interval"], C[j], label="truth " + b["truth"] if c is b["comparisons"][0] else None)
            ax.plot(c["pct_of_B_lb"], y, "o", ms=5, color="white", mec=C[j], mew=1.5)
            yt.append(y)
            yl.append("plan " + c["A"])
            y += 1
        y += 0.6
    ax.axvline(0, color=INK2, lw=0.8)
    ax.set_yticks(yt, yl)
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Z(misspecified plan) − Z(correct plan), % of LB of Z(correct plan)")
    ax.legend(fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=2)
    ax.set_title("Figure 7. Cost of planning with the wrong dependence model (500 paired scenarios)", loc="left",
                 fontsize=10)
    save(fig, "fig7_E6_misspecification")


# --------------------------------------------------------------------------- 8
def fig8():
    r = J("E9_ground_inventory/inventory_seed60_seed60_confirm500.json")
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.6), gridspec_kw={"width_ratios": [1.6, 1]})
    ax = axes[0]
    hours = 6 + 0.25 * np.arange(56)
    for i, p in enumerate(["TS-CVaR", "EV", "BO"]):
        pr = r["policies"][p]["profiles"]["pre"]
        c = POLC[p]
        ax.plot(hours, pr["mean"], color=c, lw=2, label="%s mean" % p)
        ax.plot(hours, pr["q95"], color=c, lw=1.2, ls="--", label="%s q95" % p)
    for s in (60, 100, 150, 200):
        ax.axhline(s, color=INK2, lw=0.6, ls=":")
        ax.text(10.0, s + 2, "stand cap %d" % s, va="bottom", fontsize=7, color=INK2)
    ax.set_xlabel("hour of day")
    ax.set_ylabel("aircraft on the ground")
    ax.legend(fontsize=7, ncol=3, loc="upper left")
    ax.set_title("aircraft on the ground before departures (x0 + arrivals − earlier departures), 500 OOS",
                 fontsize=9, loc="left")
    ax = axes[1]
    caps = [int(k) for k in r["stand_capacities_hypothetical"]]
    for p in ["TS-CVaR", "EV", "BO"]:
        sc = r["policies"][p]["stand_capacity"]
        ax.plot(caps, [100 * sc[str(k)]["p_exceed"] for k in caps], "-o", ms=4, color=POLC[p], lw=1.6, label=p)
    ax.set_xlabel("hypothetical stand capacity (aircraft)")
    ax.set_ylabel("P(peak exceeds capacity), %")
    ax.legend(fontsize=8)
    ax.set_title("stand screening (not documented DFW capacities)", fontsize=9, loc="left")
    fig.suptitle("Figure 8. Ground inventory and hypothetical stand capacity (seed 60)", x=0.01, ha="left",
                 fontsize=10)
    save(fig, "fig8_E9_inventory")


if __name__ == "__main__":
    for f in (fig1, fig2, fig3, fig4, fig5, fig6, fig7, fig8):
        try:
            f()
        except Exception as e:  # report and continue: a missing input must not stop the others
            print("FAILED", f.__name__, repr(e))
