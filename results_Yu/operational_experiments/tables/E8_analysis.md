# E8 temporal resolution (seed 60, screen 100)

Coupling: independent: the generator re-bins demand and arrivals at each resolution; hourly takeoff capacity and per-charger-hour costs held fixed; no paired comparison.

| plan | bin | RN value [LB, UB] | RA value [LB, UB] | train gap | x0 | sum n | sum b | departures | added | cancelled | emergency | booked rate | on-demand rate | CVaR90 | limited |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 15 min (base TS-CVaR) | 15.0 | [85,955.3, 87,196.3] | [81,513.7, 82,845.8] | 2.80% | 31 | 436 | 643 | 506.9 | 86.5 | 15.6 | 43.9 | 0.9995 | 0.9688 | 207.1 | 96% |
| 10 min | 10.0 | [88,643.1, 90,214.0] | [85,820.8, 87,493.3] | 3.78% | 24 | 454 | 904 | 517.2 | 89.7 | 26.4 | 47.2 | 0.9998 | 0.9802 | 128.5 | 100% |
| 5 min | 5.0 | [-145,182.7, 90,091.8] | [-207,617.2, 87,964.2] | N/A | 18 | 372 | 1,572 | 391.8 | 148.8 | 129.0 | 1,146.1 | 0.3865 | 0.4522 | 2,847.5 | 100% |

RN = risk-neutral criterion; RA = plan's own risk-adjusted criterion. Metrics are those of the best risk-neutral recourse found per scenario. 'limited' = share of recourse solves stopped by the time limit (their values enter only through the [LB, UB] bounds). The gap-widened interval is a heuristic, not a rigorous 95% interval.
