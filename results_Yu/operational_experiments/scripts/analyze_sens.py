"""
Sensitivity / ablation analyses E3, E4, E5, E6, E7, E8 (operational experiments).

    python analyze_sens.py [E3 E4 E5 E6 E7 E8]      (default: all)

Every row reports the evaluated plan's optimized fixed-policy value as [LB, UB] under the
risk-neutral criterion (RN) and, where the evaluation computed it, under the plan's own
risk-adjusted criterion (RA), together with the training certificate of the plan and the
first-stage / recourse / service metrics of the best risk-neutral recourse found.

Comparisons A - B are PAIRED only when both evaluations used identical scenarios (same
fingerprint and ids); the difference then lies in [LB_A - UB_B, UB_A - LB_B] and a paired
bootstrap of the LB choices is added (the gap-widened 'combined' interval is a heuristic).
Comparisons across different scenario sets (CRN family with changed parameters, or a
re-binned time grid) report only the two value intervals, never a paired test.
Signs are never forced; 'undetermined' means the optimization interval contains 0.
"""

import gzip
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analysis_lib as A  # noqa: E402
import opx_lib as X  # noqa: E402
import specs as S  # noqa: E402

OPX = X.OPX
TAB = OPX / "tables"
KEYS = ["E_x0", "E_planned_departures", "E_reserved_charger_periods", "E_departures", "E_added", "E_cancelled",
        "E_emergency_charger_periods", "booked_service_rate", "ondemand_service_rate", "expected_unserved_booked",
        "expected_unserved_ondemand", "cvar_0.9", "expected_net_profit", "E_arrivals", "E_booked_requests",
        "E_ondemand_requests"]


def _meta(folder):
    f = OPX / folder / "meta.json"
    return X.read_json(f) if f.exists() else {}


def train_cert(folder, label):
    folder = S.ALIAS.get(folder, folder)
    spec = S.EVAL.get(folder, {})
    src = spec.get("policies", {}).get(label, "")
    if not src.startswith("train:"):
        return None
    path = src[6:]
    path = S.ALIAS.get(path, path)
    reuse = S.REUSE.get(path)
    for cand in ([OPX / path] + ([OPX.parent / "large_scenario_optimization" / reuse] if reuse else [])):
        c = cand / "certificate.json"
        if c.exists():
            d = json.loads(c.read_text())
            return {k: d.get(k) for k in ("lb", "ub", "rel_gap", "status")}
    return None


def ev_row(folder, label, name=None, **extra):
    """one evaluated plan"""
    real = S.ALIAS.get(folder, folder)
    if real != folder and not (OPX / real / label / "summary.json").exists():
        # alias of an E3 cell to the E6 base point: the label is that of the E6 policy
        label = "U2_full"
    summ, per = A.load(real, label)
    m = summ["metrics"]["rn"]
    r = {"name": name or label, "folder": real, "label": label, "scenarios": len(per["ids"]),
         "fingerprint": _meta(real).get("fingerprint"), "rn": list(A.eval_bounds(summ, "rn")),
         "ra": list(A.eval_bounds(summ, "ra")) if summ.get("ra") else None,
         "ra_setting": {k: summ["ra"].get(k) for k in ("alpha", "theta")} if summ.get("ra") else None,
         "base_ref_lb": (summ.get("ref") or {}).get("base", {}).get("lb"),
         "time_limited_share": sum(p["time_limited"] for p in summ["passes"]) / max(1, sum(p["solves"] for p in summ["passes"])),
         "training": train_cert(folder, label), "metrics": {k: m.get(k) for k in KEYS}}
    r.update(extra)
    return r, per


def compare(name, a, pa, b, pb):
    """A - B; paired only on identical scenarios"""
    out = {"comparison": name, "A": a["name"], "B": b["name"]}
    lo, hi = a["rn"][0] - b["rn"][1], a["rn"][1] - b["rn"][0]
    out["rn_interval"] = [lo, hi]
    out["rn_lb_point"] = a["rn"][0] - b["rn"][0]
    out["pct_of_B_lb"] = 100 * out["rn_lb_point"] / abs(b["rn"][0])
    out["pct_interval"] = [100 * lo / abs(b["rn"][0]), 100 * hi / abs(b["rn"][0])]
    out["sign"] = "A>B" if lo > 0 else ("A<B" if hi < 0 else "undetermined by optimization bounds")
    same = pa["ids"] == pb["ids"] and a["fingerprint"] and a["fingerprint"] == b["fingerprint"]
    out["coupling"] = "paired (identical scenarios)" if same else "not paired (different scenario sets)"
    if same:
        p = A.paired(pa, pb, "rn", tuple(a["rn"]), tuple(b["rn"]), theta=0.0)
        out.update({k: p.get(k) for k in ("boot_ci", "combined", "cvar_diff", "cvar_diff_boot",
                                         "ondemand_rate_diff_boot", "booked_rate_diff_boot")})
    return out


# --------------------------------------------------------------------------- experiments
def e3():
    rows, per, cmp = [], {}, []
    for phi in (0, 20, 40, 60, 80):
        for m in (20, 25, 35, 45):
            k = "phi%02d_m%d" % (phi, m)
            f = "E3_booking_charging/eval/seed60_screen100_" + k
            lab = "U2_full" if f in S.ALIAS else k
            if not (OPX / S.ALIAS.get(f, f) / lab / "summary.json").exists():
                continue
            r, p = ev_row(f, k, k, phi=phi / 100, m=m)
            rows.append(r)
            per[k] = (r, p)
    for phi in (0, 20, 40, 60, 80):
        ref = "phi%02d_m35" % phi
        for m in (20, 25, 45):
            k = "phi%02d_m%d" % (phi, m)
            if ref in per and k in per:
                cmp.append(compare("%s - %s (chargers, same booking share)" % (k, ref), *per[k], *per[ref]))
    feas = OPX / "E3_booking_charging" / "booking_feasibility_seed60.json"
    return {"experiment": "E3 booking share x charging capacity (CRN family, seed 60, screen 100)",
            "coupling": "CRN: identical underlying random numbers; scenarios identical across m at fixed phi",
            "rows": rows, "comparisons": cmp,
            "feasibility": X.read_json(feas) if feas.exists() else None}


def e4():
    out = {"experiment": "E4 preparation ablation", "coupling": "identical scenarios within each evaluation",
           "blocks": []}
    for s in (60, 61, 62):
        f = "E4_preparation_ablation/eval/seed%d_screen100" % s
        if not (OPX / f / "full" / "summary.json").exists():
            continue
        R = {k: ev_row(f, k) for k in ("full", "no_fleet", "min_departures", "no_reservation")
             if (OPX / f / k / "summary.json").exists()}
        if s == 60:
            for k in ("no_fleet+no_reservation", "min_departures+no_reservation"):
                g = "E4_preparation_ablation/eval/seed60_screen100_" + k
                if (OPX / g / k / "summary.json").exists():
                    R[k] = ev_row(g, k)
        blk = {"evaluation": "seed%d_screen100" % s, "rows": [v[0] for v in R.values()], "comparisons": []}
        for k in R:
            if k != "full":
                blk["comparisons"].append(compare("value of the lever(s) removed in %s = full - %s" % (k, k),
                                                  *R["full"], *R[k]))
        out["blocks"].append(blk)
    f = "E4_preparation_ablation/eval/seed60_confirm500"
    if (OPX / f).exists():
        R = {"full": ev_row("E1_policy_benchmarks/eval/seed60_confirm500", "TS-CVaR", "full")}
        for k in ("no_fleet", "min_departures", "no_reservation"):
            if (OPX / f / k / "summary.json").exists():
                R[k] = ev_row(f, k)
        blk = {"evaluation": "seed60_confirm500 (full = E1 TS-CVaR on the same 500 scenarios)",
               "rows": [v[0] for v in R.values()], "comparisons": []}
        for k in R:
            if k != "full":
                blk["comparisons"].append(compare("full - %s" % k, *R["full"], *R[k]))
        out["blocks"].append(blk)
    return out


def e5():
    base = ev_row("E1_policy_benchmarks/eval/seed60_screen100", "TS-CVaR", "base (TS-CVaR)")
    crn_base = ev_row("E6_dependence/eval/seed60_screen100_own_U2_full", "U2_full", "base CRN (ratio 0.30)")
    rows, cmp = [base[0], crn_base[0]], []
    for k in ("fleetcap20", "fleetcap60", "fleetcost20", "fleetcost80", "fleetcost160", "power90", "power180",
              "ratio025", "ratio035"):
        f = "E5_aircraft_readiness/eval/seed60_screen100_" + k
        if not (OPX / f / k / "summary.json").exists():
            continue
        r = ev_row(f, k)
        rows.append(r[0])
        ref = crn_base if k.startswith("ratio") else base
        cmp.append(compare("%s - %s" % (k, ref[0]["name"]), *r, *ref))
    return {"experiment": "E5 aircraft readiness and resources (seed 60, screen 100)",
            "coupling": "fleet cap / fleet cost: identical scenarios (paired to base); charging power: same arrivals "
                        "and SoC, durations recomputed (scenario fingerprint identical, recourse problem differs); "
                        "r_EP: CRN family", "rows": rows, "comparisons": cmp}


def e6():
    out = {"experiment": "E6 dependence structures and misspecification (seed 60)",
           "coupling": "own-truth screens: CRN family; confirmation: all five plans on identical 500 scenarios of "
                       "each truth (paired), risk-neutral criterion", "own": [], "truths": []}
    for k in S.DEP:
        f = "E6_dependence/eval/seed60_screen100_own_" + k
        if (OPX / f / k / "summary.json").exists():
            out["own"].append(ev_row(f, k)[0])
    for truth in ("U2_full", "U0m_independent_marginal"):
        f = "E6_dependence/eval/seed60_confirm500_truth_" + truth
        R = {k: ev_row(f, k) for k in S.DEP if (OPX / f / k / "summary.json").exists()}
        if truth not in R:
            continue
        blk = {"truth": truth, "rows": [v[0] for v in R.values()], "comparisons": []}
        for k in R:
            if k != truth:
                blk["comparisons"].append(compare("misspecification: %s - %s (truth %s)" % (k, truth, truth),
                                                  *R[k], *R[truth]))
        out["truths"].append(blk)
    return out


def e7():
    out = {"experiment": "E7 economic profiles and adjustment premiums (seed 60, screen 100)",
           "coupling": "cost changes consume no random numbers: identical scenarios (paired)", "profiles": []}
    for prof in ("low", "high"):
        f = "E7_economic_robustness/eval/seed60_screen100_" + prof
        R = {k: ev_row(f, k) for k in ("EV", "BO", "TS-RN", "TS-CVaR") if (OPX / f / k / "summary.json").exists()}
        blk = {"profile": prof, "rows": [v[0] for v in R.values()], "comparisons": []}
        if "TS-RN" in R:
            for k, nm in (("EV", "VSS"), ("BO", "VOP")):
                if k in R:
                    blk["comparisons"].append(compare("%s = TS-RN - %s" % (nm, k), *R["TS-RN"], *R[k]))
            if "TS-CVaR" in R:
                blk["comparisons"].append(compare("TS-CVaR - TS-RN", *R["TS-CVaR"], *R["TS-RN"]))
        out["profiles"].append(blk)
    base = ev_row("E1_policy_benchmarks/eval/seed60_screen100", "TS-CVaR", "base (TS-CVaR)")
    prem = {"rows": [base[0]], "comparisons": [],
            "note": "each premium plan is evaluated under its own costs; the base plan's value under those costs "
                    "was not evaluated, so plans are compared by their first-stage response and by value intervals "
                    "of different objectives (not a paired value difference)"}
    for k in ("emergency_x1.5", "emergency_x4", "adjust_x1.5", "adjust_x4"):
        f = "E7_economic_robustness/eval/seed60_screen100_premium_" + k
        if (OPX / f / k / "summary.json").exists():
            prem["rows"].append(ev_row(f, k)[0])
    out["premiums"] = prem
    return out


def e8():
    rows = [ev_row("E1_policy_benchmarks/eval/seed60_screen100", "TS-CVaR", "15 min (base TS-CVaR)", bin=15)[0]]
    for b in (10, 5):
        k = "res%02d" % b
        f = "E8_temporal_resolution/eval/seed60_screen100_" + k
        if (OPX / f / k / "summary.json").exists():
            rows.append(ev_row(f, k, "%d min" % b, bin=b)[0])
    return {"experiment": "E8 temporal resolution (seed 60, screen 100)",
            "coupling": "independent: the generator re-bins demand and arrivals at each resolution; hourly takeoff "
                        "capacity and per-charger-hour costs held fixed; no paired comparison",
            "rows": rows, "comparisons": []}


# --------------------------------------------------------------------------- markdown
def f(v, d=1):
    if v is None:
        return "N/A"
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(f(x, d) for x in v) + "]"
    if isinstance(v, str):
        return v
    if abs(v) < 1 and v != 0:
        return "%.4f" % v
    return "{:,.{d}f}".format(v, d=d)


def table_rows(rows, extra=()):
    head = ["plan"] + list(extra) + ["RN value [LB, UB]", "RA value [LB, UB]", "train gap", "x0", "sum n", "sum b",
                                     "departures", "added", "cancelled", "emergency", "booked rate", "on-demand rate",
                                     "CVaR90", "limited"]
    L = ["| " + " | ".join(head) + " |", "|---" * len(head) + "|"]
    for r in rows:
        m, t = r["metrics"], r["training"] or {}
        L.append("| " + " | ".join([r["name"]] + [f(r.get(e)) for e in extra] + [
            f(r["rn"]), f(r["ra"]), ("%.2f%%" % (100 * t["rel_gap"])) if t.get("rel_gap") is not None else "N/A",
            f(m["E_x0"], 0), f(m["E_planned_departures"], 0), f(m["E_reserved_charger_periods"], 0),
            f(m["E_departures"]), f(m["E_added"]), f(m["E_cancelled"]), f(m["E_emergency_charger_periods"]),
            f(m["booked_service_rate"]), f(m["ondemand_service_rate"]), f(m["cvar_0.9"]),
            "%.0f%%" % (100 * r["time_limited_share"])]) + " |")
    return L


def table_cmp(cmps):
    if not cmps:
        return []
    L = ["", "| comparison | coupling | LB-based point | optimization interval | % of B's LB | paired bootstrap "
             "| gap-widened (heuristic) | sign |", "|---|---|---|---|---|---|---|---|"]
    for c in cmps:
        L.append("| %s | %s | %s | %s | %.2f [%.2f, %.2f] | %s | %s | %s |" % (
            c["comparison"], c["coupling"], f(c["rn_lb_point"]), f(c["rn_interval"]), c["pct_of_B_lb"],
            c["pct_interval"][0], c["pct_interval"][1], f(c.get("boot_ci")), f(c.get("combined")), c["sign"]))
    return L


def md(name, r):
    L = ["# %s" % r["experiment"], "", "Coupling: %s." % r["coupling"], ""]
    if "rows" in r:
        L += table_rows(r["rows"], ("phi", "m") if name == "E3" else (("bin",) if name == "E8" else ()))
        L += table_cmp(r.get("comparisons"))
    for b in r.get("blocks", []):
        L += ["", "## %s" % b["evaluation"], ""] + table_rows(b["rows"]) + table_cmp(b["comparisons"])
    if r.get("own"):
        L += ["", "## Each plan on scenarios of its own dependence model (100, CRN)", ""] + table_rows(r["own"])
    for b in r.get("truths", []):
        L += ["", "## Truth %s (500 scenarios, all plans paired)" % b["truth"], ""] + table_rows(b["rows"]) + \
             table_cmp(b["comparisons"])
    for b in r.get("profiles", []):
        L += ["", "## Profile %s" % b["profile"], ""] + table_rows(b["rows"]) + table_cmp(b["comparisons"])
    if r.get("premiums"):
        L += ["", "## Adjustment premiums", "", r["premiums"]["note"] + ".", ""] + table_rows(r["premiums"]["rows"])
    L += ["", "RN = risk-neutral criterion; RA = plan's own risk-adjusted criterion. Metrics are those of the best "
              "risk-neutral recourse found per scenario. 'limited' = share of recourse solves stopped by the time "
              "limit (their values enter only through the [LB, UB] bounds). The gap-widened interval is a heuristic, "
              "not a rigorous 95% interval."]
    return "\n".join(L) + "\n"


EXPS = {"E3": (e3, "E3_booking_charging"), "E4": (e4, "E4_preparation_ablation"), "E5": (e5, "E5_aircraft_readiness"),
        "E6": (e6, "E6_dependence"), "E7": (e7, "E7_economic_robustness"), "E8": (e8, "E8_temporal_resolution")}

if __name__ == "__main__":
    TAB.mkdir(exist_ok=True)
    for name in (sys.argv[1:] or list(EXPS)):
        fun, folder = EXPS[name]
        res = fun()
        X.write_json(OPX / folder / "analysis_seed60.json", res)
        text = md(name, res)
        (TAB / ("%s_analysis.md" % name)).write_text(text, encoding="utf-8")
        print(text)
