"""Smoke test of opx_lib (small, fast): fingerprints, reports, CRN, EV, minimum departures."""
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import opx_lib as X  # noqa: E402


def main():
    t0 = time.perf_counter()
    mi, info, raw = X.build(60, 100, X.TRAIN_STREAM(60))
    old = json.loads((X.LSO / "LD_final/seed60_S100/result.json").read_text())
    print("fingerprint matches LD_final/seed60_S100:", info["fingerprint"] == old["instance"]["fingerprint"],
          " booked", info["booked_total"], " E[on-demand]", round(info["expected_ondemand"], 1))
    policy = old["best_policy"]
    from scenario_decomposition import ScenarioModel
    sid = next(iter(mi["scenarios"]))
    m = X.quiet(ScenarioModel, mi, sid)
    r = m.solve("recourse", policy=policy, lam=0.0, time_limit=60, gap=1e-3, heuristic_effort=0.3, detail=True)
    rep = r["report"]
    print("recourse status", r["status"], "P-C1", round(r["profit_minus_c1"], 3),
          "report net profit", round(rep["components"]["net_profit"], 3))
    print("scalars", {k: rep["scalars"][k] for k in ("x0", "deployed_initial", "planned_departures",
                                                     "reserved_charger_periods", "departures", "added",
                                                     "cancelled", "emergency_charger_periods", "arrivals",
                                                     "unserved_booked", "unserved_ondemand", "duration_mix")})
    print("wait hist B/O", rep["wait_booked"], rep["wait_ondemand"])
    inv = X.inventory(rep, rep["scalars"]["x0"])
    print("inventory peak", inv["peak"], "end", inv["end_of_day"])
    # CRN generator
    crn = X.generate_crn(mi["baseline"], 3, 99, mi["parameters"])
    crn_b = X.generate_crn(mi["baseline"], 3, 99, dict(mi["parameters"], aircraft_passenger_ratio=0.35))
    print("CRN aircraft", [len(s.aircraft) for s in crn], "with r=0.35", [len(s.aircraft) for s in crn_b],
          " on-demand", [s.ondemand_total for s in crn])
    shared = all(abs(a.initial_soc - b.initial_soc) < 1e-9 for a, b in zip(crn[0].aircraft, crn_b[0].aircraft)
                 if a.arrival_period == b.arrival_period)
    print("CRN same-index SoC equal where stress unchanged? (expected mostly False)", shared)
    # minimum departures and booking screen
    print("minimum departures", X.minimum_departures(mi), " policy departures",
          sum(v for k, v in policy.items() if k.startswith("PlannedDepartures")))
    scr = X.booking_screen(mi)
    print("booking screen", {k: scr.get(k) for k in ("cut_ok", "exact_ok", "structurally_feasible")})
    # EV
    info_ev = {}
    mev = X.expected_value_input(mi, 60, mc=300, info_out=info_ev)
    print("EV info", info_ev)
    print("elapsed %.0f s" % (time.perf_counter() - t0))


if __name__ == "__main__":
    main()
