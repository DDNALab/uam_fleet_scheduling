# Table 1. First-stage plans and out-of-sample values (seed 60, 500 identical scenarios)

| plan | RN value [LB, UB] | RA value [LB, UB] | x0 | Σn | Σb | added | cancelled | emergency | booked rate | on-demand rate | CVaR90 | train gap |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| EV | [85,739, 86,282] | [82,455, 83,034] | 40 | 507 | 650 | 55.0 | 48.7 | 42.2 | 0.9999 | 0.9763 | 153.8 | 0.77% |
| BO | [71,380, 74,342] | [67,199, 70,374] | 0 | 238 | 196 | 274.5 | 8.5 | 528.4 | 0.9986 | 0.9564 | 191.6 | 9.71% |
| TS-RN | [87,574, 88,330] | [84,290, 85,081] | 28 | 442 | 650 | 84.0 | 16.3 | 44.1 | 0.9999 | 0.9755 | 153.5 | 4.83% |
| TS-CVaR | [87,612, 88,422] | [84,337, 85,175] | 31 | 436 | 643 | 88.1 | 14.2 | 44.7 | 0.9999 | 0.9755 | 152.7 | 2.80% |
| WS | [90,636, 93,129] | N/A | - | - | - | - | - | - | - | - | - | - |

- Values in $/day. RN = risk-neutral criterion; RA = (α, θ, ω) = (0.9, 22, (2,1)). [LB, UB] bound the optimized fixed-policy value: LB from recourse incumbents, UB from recourse dual bounds.
- Recourse metrics are those of the best risk-neutral recourse found per scenario.
- WS: lower value = per-scenario max(WS incumbent, best policy recourse) = 90,636; incumbent sum 90,230 is a feasible value, not an upper bound; upper = sum of per-scenario dual bounds.
- EV train gap = relative MIP gap of its time-limited deterministic solve; the others are A2-LD certificates.
