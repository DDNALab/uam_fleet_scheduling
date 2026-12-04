"""Write configs/base_config.json and compare the effective base configuration with the
values stated in the experiment plan (discrepancies are reported, never overridden)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import opx_lib as X  # noqa: E402

STATED = {
    "horizon start (min)": (360, lambda p, m: p["horizon"]["start"]),
    "horizon end (min)": (1200, lambda p, m: p["horizon"]["end"]),
    "period length (min)": (15, lambda p, m: p["bin_size"]),
    "periods": (56, lambda p, m: len(m["periods"])),
    "expected passengers": (2000, lambda p, m: p["total_passengers"]),
    "booking share": (0.40, lambda p, m: p["booking_share"]),
    "known booked passengers": (800, lambda p, m: sum(m["booked_demand"].values())),
    "expected on-demand": (1200, lambda p, m: round(sum(m["baseline"]["ondemand_rate"].values()), 6)),
    "destinations": (9, lambda p, m: len(m["destinations"])),
    "expected incoming aircraft": (600, lambda p, m: p["expected_incoming_aircraft"]),
    "max initial fleet": (40, lambda p, m: p["max_initial_fleet"]),
    "initial allocation cost": (40, lambda p, m: p["initial_aircraft_cost"]),
    "charging capacity": (35, lambda p, m: p["charging_facilities"]),
    "max departures per period": (17, lambda p, m: p["max_departures"]),
    "aircraft seats": (4, lambda p, m: p["evtol_capacity"]),
    "battery kWh": (110, lambda p, m: p["battery_capacity"]),
    "charging power kW": (120, lambda p, m: p["charging_rate"]),
    "required departure SoC %": (70, lambda p, m: p["soc_min"]),
    "arrival SoC min %": (20, lambda p, m: p["soc"]["min"]),
    "arrival SoC max %": (60, lambda p, m: p["soc"]["max"]),
    "max wait (periods of 15 min)": (2, lambda p, m: p["los_periods"]),
    "reservation cost": (20, lambda p, m: p["costs"]["charging_reservation"]),
    "commitment cost": (20, lambda p, m: p["costs"]["commitment"]),
    "added departure cost": (40, lambda p, m: p["costs"]["added_departure"]),
    "cancelled departure cost": (40, lambda p, m: p["costs"]["cancelled_departure"]),
    "emergency capacity cost": (40, lambda p, m: p["costs"]["emergency_capacity"]),
    "unserved booked penalty": (150, lambda p, m: p["unserved_booked"]),
    "unserved on-demand penalty": (100, lambda p, m: p["unserved_ondemand"]),
    "CVaR alpha": (0.90, lambda p, m: p["cvar"]["alpha"]),
    "CVaR weight": (22, lambda p, m: p["cvar"]["weight"]),
    "omega_B": (2, lambda p, m: p["cvar"]["weight_booked"]),
    "omega_O": (1, lambda p, m: p["cvar"]["weight_ondemand"]),
    "demand factor loading": (0.35, lambda p, m: p["correlation"]["demand_beta"]),
    "arrival factor loading": (0.35, lambda p, m: p["correlation"]["arrival_beta"]),
    "factor std": (1.0, lambda p, m: p["correlation"]["factor_std"]),
    "SoC stress coefficient": (8, lambda p, m: p["soc"]["stress_coefficient"]),
    "SoC factor coefficient": (3, lambda p, m: p["soc"]["factor_coefficient"]),
    "SoC std": (6, lambda p, m: p["soc"]["std"]),
    "SoC intercept": (50, lambda p, m: p["soc"]["intercept"]),
}


def main():
    mi, info, raw = X.build(60, 1, 60)
    p = mi["parameters"]
    rows, bad = [], 0
    for k, (stated, f) in STATED.items():
        actual = f(p, mi)
        ok = abs(float(actual) - float(stated)) <= 1e-6 * max(1.0, abs(float(stated)))
        bad += not ok
        rows.append({"parameter": k, "stated": stated, "actual": actual, "match": ok})
    extra = {k: p[k] for k in ("destination_fares", "destination_distances", "destination_flight_cost",
                               "base_price", "peak_multiplier", "shoulder_multiplier", "off_multiplier",
                               "peak_hour_windows", "flight_cost_base", "flight_cost_per_mile")}
    X.write_json(X.OPX / "configs" / "base_config.json",
                 {"check": rows, "mismatches": bad, "economics": extra,
                  "parameters": {k: v for k, v in p.items() if k not in ("vertiports",)}})
    for r in rows:
        print("%-32s stated %-8s actual %-10s %s" % (r["parameter"], r["stated"], r["actual"],
                                                      "" if r["match"] else "<-- MISMATCH"))
    print("mismatches:", bad)


if __name__ == "__main__":
    main()
