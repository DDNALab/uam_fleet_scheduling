"""
E9 -- ground inventory and vertiport-capacity diagnostics (re-uses saved solutions only).

    python analyze_E9.py <seed> <eval-name>      e.g. 60 seed60_confirm500

For every policy evaluated in E1_policy_benchmarks/eval/<eval-name> (best recourse
per scenario, risk-neutral choice) and for the in-sample training solutions:
    I^-_t  aircraft on the ground at the start of period t (before departures)
    I^+_t  after departures;  end-of-day aircraft = I^+_T
    charger occupancy, charged-and-waiting aircraft, aircraft waiting for a charge.
Stand capacities K are HYPOTHETICAL screening values, not documented capacities of
any existing vertiport.  Excess incoming aircraft are NOT removed: the end-of-day
inventory is reported as produced by the model (aircraft that are not dispatched
remain on the ground).
The 70 % departure SoC is checked parametrically against the destination distances
(miles): the model has no flight-energy parameter, so the check reports the largest
energy intensity (kWh / mile) the departure energy supports under assumed reserves.
"""

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import opx_lib as X  # noqa: E402

OPX = X.OPX
STANDS = [40, 60, 80, 100, 120, 150, 200, 250]
QS = [50, 90, 95, 99, 100]


def per_scenario(reports, x0):
    rows, prof = [], {k: [] for k in ("pre", "post", "occupancy", "ready_waiting", "waiting_charge")}
    for r in reports:
        inv = X.inventory(r, x0)
        sc = r["scalars"]
        rows.append({"peak": inv["peak"], "peak_period": int(np.argmax(inv["pre"])) + 1,
                     "end_of_day": inv["end_of_day"], "peak_occupancy": float(inv["occupancy"].max()),
                     "peak_ready_waiting": float(inv["ready_waiting"].max()),
                     "peak_waiting_charge": float(inv["waiting_charge"].max()),
                     "arrivals": sc["arrivals"], "departures": sc["departures"],
                     "net_inflow": sc["arrivals"] - sc["departures"],
                     **{"overflow_K%d" % k: float(np.maximum(inv["pre"] - k, 0).sum()) for k in STANDS}})
        for k in prof:
            prof[k].append(np.asarray(inv[k], float))
    return rows, {k: np.vstack(v) for k, v in prof.items()}


def summarize(rows, prof, p):
    p = np.asarray(p, float) / np.sum(p)
    out = {}
    for key in ("peak", "end_of_day", "peak_occupancy", "peak_ready_waiting", "peak_waiting_charge",
                "arrivals", "departures", "net_inflow"):
        v = np.array([r[key] for r in rows])
        out[key] = {"mean": float(p @ v), **{"q%d" % q: float(np.percentile(v, q)) for q in QS}}
    out["peak_period_mode"] = int(np.bincount([r["peak_period"] for r in rows]).argmax())
    out["stand_capacity"] = {str(k): {"p_exceed": float(p @ np.array([r["peak"] > k for r in rows], float)),
                                      "E_overflow_aircraft_periods": float(p @ np.array([r["overflow_K%d" % k]
                                                                                       for r in rows]))}
                             for k in STANDS}
    out["profiles"] = {k: {"mean": (p @ v).tolist(), "q95": np.percentile(v, 95, axis=0).tolist(),
                           "max": v.max(axis=0).tolist()} for k, v in prof.items()}
    return out


def soc_range_check(params):
    e_dep = params["battery_capacity"] * params["soc_min"] / 100.0
    dist = params["destination_distances"]
    dmax = max(dist.values())
    res = {"departure_energy_kwh": e_dep, "max_destination_miles": dmax,
           "destinations": dist, "rows": []}
    for reserve in (0.0, 0.10, 0.20, 0.30):
        usable = e_dep - reserve * params["battery_capacity"]
        res["rows"].append({"assumed_reserve_share_of_battery": reserve, "usable_kwh": usable,
                            "max_supported_kwh_per_mile_at_longest_leg": usable / dmax,
                            "max_supported_kwh_per_mile_at_mean_leg": usable / np.mean(list(dist.values()))})
    res["note"] = ("The model contains no flight-energy parameter; the rows give the largest energy intensity "
                   "(kWh/mile) for which a 70 % departure SoC covers the longest one-way leg with the assumed "
                   "reserve. Whether this holds depends on the aircraft type and is not established here.")
    return res


def main(seed, ev_name):
    folder = OPX / "E1_policy_benchmarks/eval" / ev_name
    meta = X.read_json(folder / "meta.json")
    res = {"seed": seed, "evaluation": ev_name, "stand_capacities_hypothetical": STANDS,
           "note": "hypothetical stand capacities; excess incoming aircraft are not removed", "policies": {}}
    for pol_dir in sorted(p for p in folder.iterdir() if (p / "per_scenario.json.gz").exists()):
        pol = pol_dir.name
        if pol == "WS":
            continue
        per = X.read_json(pol_dir / "per_scenario.json.gz")
        reps = per["rn"]["report"]
        x0 = reps[0]["scalars"]["x0"]
        rows, prof = per_scenario(reps, x0)
        res["policies"][pol] = dict(summarize(rows, prof, per["p"]), x0=x0, source="out-of-sample " + ev_name)
    tr = OPX / ("E1_policy_benchmarks/train/seed%d" % seed)
    for pol_dir in sorted(p for p in tr.iterdir() if (p / "insample_reports.json.gz").exists()):
        reps = X.read_json(pol_dir / "insample_reports.json.gz")
        reps = [reps[k] for k in sorted(reps, key=int)]
        x0 = reps[0]["scalars"]["x0"]
        rows, prof = per_scenario(reps, x0)
        res["policies"]["%s (in-sample)" % pol_dir.name] = dict(summarize(rows, prof, np.ones(len(rows))), x0=x0,
                                                               source="training scenarios")
    mi, _, _ = X.build(seed, 1, X.TRAIN_STREAM(seed))
    res["soc_range_check"] = soc_range_check(mi["parameters"])
    out = OPX / "E9_ground_inventory"
    out.mkdir(exist_ok=True)
    X.write_json(out / ("inventory_seed%d_%s.json" % (seed, ev_name)), res)
    (OPX / "tables").mkdir(exist_ok=True)
    md = markdown(res)
    (OPX / "tables" / ("E9_seed%d_%s.md" % (seed, ev_name))).write_text(md, encoding="utf-8")
    print(md)


def markdown(r):
    pols = list(r["policies"])
    L = ["# E9 ground inventory: seed %d, %s" % (r["seed"], r["evaluation"]), "",
         "Stand capacities are hypothetical screening values; excess aircraft are not removed.", "",
         "| quantity | " + " | ".join(pols) + " |", "|---|" + "---|" * len(pols)]
    L.append("| x0 | " + " | ".join("%.0f" % r["policies"][p]["x0"] for p in pols) + " |")
    for key in ("peak", "end_of_day", "peak_occupancy", "peak_ready_waiting", "peak_waiting_charge",
                "arrivals", "departures", "net_inflow"):
        for s in ("mean", "q50", "q95", "q100"):
            L.append("| %s %s | " % (key, s) + " | ".join("%.1f" % r["policies"][p][key][s] for p in pols) + " |")
    L.append("| modal peak period | " + " | ".join(str(r["policies"][p]["peak_period_mode"]) for p in pols) + " |")
    for k in r["stand_capacities_hypothetical"]:
        L.append("| P(peak > %d stands) | " % k + " | ".join(
            "%.3f" % r["policies"][p]["stand_capacity"][str(k)]["p_exceed"] for p in pols) + " |")
    for k in r["stand_capacities_hypothetical"]:
        L.append("| E overflow aircraft-periods, K=%d | " % k + " | ".join(
            "%.1f" % r["policies"][p]["stand_capacity"][str(k)]["E_overflow_aircraft_periods"] for p in pols) + " |")
    c = r["soc_range_check"]
    L += ["", "## Departure SoC check (parametric)", "",
          "Departure energy %.1f kWh; longest leg %.1f miles." % (c["departure_energy_kwh"],
                                                                  c["max_destination_miles"]), "",
          "| assumed reserve (share of battery) | usable kWh | max kWh/mile, longest leg | max kWh/mile, mean leg |",
          "|---|---|---|---|"]
    for row in c["rows"]:
        L.append("| %.0f%% | %.1f | %.2f | %.2f |" % (100 * row["assumed_reserve_share_of_battery"],
                                                     row["usable_kwh"],
                                                     row["max_supported_kwh_per_mile_at_longest_leg"],
                                                     row["max_supported_kwh_per_mile_at_mean_leg"]))
    L += ["", c["note"]]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main(int(sys.argv[1]), sys.argv[2])
