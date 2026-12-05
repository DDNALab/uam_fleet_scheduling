"""
E2 -- risk aversion: profit-CVaR frontier (theta), CVaR level (alpha), loss weights (omega).

All E2 screening evaluations use the SAME 100 screening scenarios (seed 60, stream
2,000,060) as E1 seed60_screen100, so the comparisons are paired.
  * theta = 0  : TS-RN; two valid evaluations of the same policy on the same scenarios
                 exist (E1 screen and the theta0 run); LB = max of LBs, UB = min of UBs.
  * theta = 22 : TS-CVaR (base), from E1 seed60_screen100.
Every plan is reported at its own objective and at the common base reference
(alpha 0.9, theta 22, omega (2,1)) via re-coordination (ref_base).  Expected profit and
CVaR are those of the recourse chosen for the plan's own objective.  Monotonicity is
CHECKED, not imposed: a violation smaller than the optimization gaps is reported as
'within bounds'.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import opx_lib as X  # noqa: E402

OPX = X.OPX
E1 = "E1_policy_benchmarks/eval/seed60_screen100"
E2 = "E2_risk_aversion/eval/seed60_screen100_"
TR = {"theta0": "E1_policy_benchmarks/train/seed60/TS-RN", "theta22": "E1_policy_benchmarks/train/seed60/TS-CVaR"}


def load(folder, label):
    return X.read_json(OPX / folder / label / "summary.json")


def row(name, setting, s, extra=None):
    own = s["metrics"]["ra"] if s.get("ra") else s["metrics"]["rn"]
    ref = s["metrics"].get("ref_base", {})
    r = {"plan": name, "setting": setting,
         "own_lb": (s.get("ra") or s["rn"])["lb"], "own_ub": (s.get("ra") or s["rn"])["ub"],
         "rn_lb": s["rn"]["lb"], "rn_ub": s["rn"]["ub"],
         "base_ref_lb": s["ref"]["base"]["lb"] if s.get("ref") else None,
         "x0": own["E_x0"], "planned": own["E_planned_departures"], "reserved": own["E_reserved_charger_periods"],
         "E_profit": own["expected_net_profit"], "cvar90": own["cvar_0.9"], "cvar95": own["cvar_0.95"],
         "booked_rate": own["booked_service_rate"], "ondemand_rate": own["ondemand_service_rate"],
         "E_emergency": own["E_emergency_charger_periods"], "E_added": own["E_added"],
         "E_cancelled": own["E_cancelled"], "base_ref_profit": ref.get("expected_net_profit"),
         "base_ref_cvar90": ref.get("cvar_0.9")}
    r.update(extra or {})
    return r


def main():
    rows = []
    a, b = load(E1, "TS-RN"), load(E2 + "theta0", "theta0")
    s0 = a if a["rn"]["lb"] >= b["rn"]["lb"] else b
    r0 = row("theta0 (TS-RN)", "theta=0", s0)
    r0.update(rn_lb=max(a["rn"]["lb"], b["rn"]["lb"]), rn_ub=min(a["rn"]["ub"], b["rn"]["ub"]))
    r0.update(own_lb=r0["rn_lb"], own_ub=r0["rn_ub"],
              note="best of two valid evaluations of the same policy on identical scenarios")
    # at theta = 0 the own-objective recourse is the risk-neutral choice
    m = s0["metrics"]["rn"]
    r0.update(E_profit=m["expected_net_profit"], cvar90=m["cvar_0.9"], cvar95=m["cvar_0.95"],
              booked_rate=m["booked_service_rate"], ondemand_rate=m["ondemand_service_rate"])
    rows.append(r0)
    for k, th in (("theta10", 10), ("theta22", 22), ("theta50", 50), ("theta100", 100)):
        s = load(E1, "TS-CVaR") if k == "theta22" else load(E2 + k, k)
        rows.append(row(k + (" (TS-CVaR)" if k == "theta22" else ""), "theta=%d" % th, s))
    frontier = list(rows)
    for k, st in (("alpha080", "alpha=0.80"), ("alpha095", "alpha=0.95"), ("omega11", "omega=(1,1)"),
                  ("omega41", "omega=(4,1)")):
        f = OPX / (E2 + k) / k / "summary.json"
        if f.exists():
            rows.append(row(k, st, X.read_json(f)))
    checks = []
    for x, y in zip(frontier, frontier[1:]):
        dp = y["E_profit"] - x["E_profit"]
        dc = y["cvar90"] - x["cvar90"]
        tol = (x["rn_ub"] - x["rn_lb"]) + (y["rn_ub"] - y["rn_lb"])
        checks.append({"from": x["plan"], "to": y["plan"], "d_E_profit": dp, "d_cvar90": dc,
                       "profit_nonincreasing": "yes" if dp <= 0 else ("within bounds" if dp <= tol else "VIOLATED"),
                       "cvar_nonincreasing": "yes" if dc <= 0 else "no (reported as observed)"})
    res = {"scenarios": "seed 60 screening stream, 100 scenarios, identical for all plans", "rows": rows,
           "monotonicity": checks}
    out = OPX / "E2_risk_aversion"
    X.write_json(out / "analysis_seed60_screen100.json", res)
    md = markdown(res)
    (OPX / "tables" / "E2_seed60_screen100.md").write_text(md, encoding="utf-8")
    print(md)


def f(v, d=1):
    return "N/A" if v is None else ("%.4f" % v if abs(v) < 1 and v else "{:,.{d}f}".format(v, d=d))


def markdown(r):
    L = ["# E2 risk aversion (seed 60, %s)" % r["scenarios"], "",
         "| plan | setting | own objective [LB, UB] | RN value [LB, UB] | base-ref LB | x0 | sum n | sum b "
         "| E profit | CVaR90 | CVaR95 | booked | on-demand | emergency | added | cancelled |",
         "|---" * 16 + "|"]
    for x in r["rows"]:
        L.append("| %s | %s | [%s, %s] | [%s, %s] | %s | %.0f | %.0f | %.0f | %s | %s | %s | %s | %s | %s | %s | %s |"
                 % (x["plan"], x["setting"], f(x["own_lb"]), f(x["own_ub"]), f(x["rn_lb"]), f(x["rn_ub"]),
                    f(x["base_ref_lb"]), x["x0"], x["planned"], x["reserved"], f(x["E_profit"]), f(x["cvar90"]),
                    f(x["cvar95"]), f(x["booked_rate"]), f(x["ondemand_rate"]), f(x["E_emergency"]),
                    f(x["E_added"]), f(x["E_cancelled"])))
    L += ["", "Loss = omega_B U_B + omega_O U_O at the plan's own omega (CVaR columns); base-ref LB re-coordinates "
              "the plan's recourse candidates at (0.9, 22, (2,1)).", "", "## Monotonicity along theta (checked, "
              "not imposed)", "", "| from | to | d E profit | d CVaR90 | profit | CVaR |", "|---|---|---|---|---|---|"]
    for c in r["monotonicity"]:
        L.append("| %s | %s | %s | %s | %s | %s |" % (c["from"], c["to"], f(c["d_E_profit"]), f(c["d_cvar90"]),
                                                      c["profit_nonincreasing"], c["cvar_nonincreasing"]))
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
