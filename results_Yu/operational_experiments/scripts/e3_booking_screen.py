"""
E3 booking feasibility screen for every (booking share phi, charging capacity m):
necessary interval inequalities (Eq. (10) data cut) and the exact first-stage MILP
(src/feasibility.screen_booking_share).  Booking demand is first-stage data, so the
screen needs only one scenario of the CRN family.  Writes
E3_booking_charging/booking_feasibility_seed60.json.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import opx_lib as X  # noqa: E402

OPX = X.OPX


def main(seed=60):
    rows = []
    for phi in (0.0, 0.2, 0.4, 0.6, 0.8):
        for m in (20, 25, 35, 45):
            mi, info, _ = X.build(seed, 1, X.TRAIN_STREAM(seed), {"booking_share": phi, "charging_facilities": m},
                                  "crn")
            if info["booked_total"] == 0:
                r = {"structurally_feasible": True, "note": "no booked demand (phi = 0): booked rate N/A"}
            else:
                r = X.booking_screen(mi)
            row = {"phi": phi, "m": m, "booked_total": info["booked_total"],
                   "expected_ondemand": info.get("expected_ondemand"),
                   "cut_ok": r.get("cut_ok"), "exact_ok": r.get("exact_ok"),
                   "structurally_feasible": r["structurally_feasible"],
                   "cut_violations": len(r.get("cut_violations") or []),
                   "exact_detail": {k: v for k, v in (r.get("exact_detail") or {}).items()
                                    if isinstance(v, (int, float, str, bool, type(None)))},
                   "note": r.get("note")}
            rows.append(row)
            print(phi, m, row["booked_total"], row["cut_ok"], row["exact_ok"], row["structurally_feasible"],
                  flush=True)
    X.write_json(OPX / "E3_booking_charging" / ("booking_feasibility_seed%d.json" % seed), rows)


if __name__ == "__main__":
    main()
