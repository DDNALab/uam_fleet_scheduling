# E7 economic profiles and adjustment premiums (seed 60, screen 100)

Coupling: cost changes consume no random numbers: identical scenarios (paired).


## Profile low

| plan | RN value [LB, UB] | RA value [LB, UB] | train gap | x0 | sum n | sum b | departures | added | cancelled | emergency | booked rate | on-demand rate | CVaR90 | limited |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| EV | [96,020.8, 97,297.5] | [91,279.8, 92,631.0] | N/A | 0 | 503 | 722 | 505.4 | 67.9 | 65.6 | 69.9 | 0.9990 | 0.9576 | 215.5 | 99% |
| BO | [90,191.6, 93,396.5] | [85,250.4, 88,747.0] | 4.58% | 0 | 232 | 203 | 504.0 | 281.2 | 9.1 | 524.5 | 0.9976 | 0.9510 | 224.6 | 100% |
| TS-RN | [99,496.5, 100,927.2] | [95,111.9, 96,598.6] | 3.72% | 21 | 442 | 668 | 509.9 | 92.0 | 24.1 | 50.5 | 0.9996 | 0.9703 | 199.3 | 99% |
| TS-CVaR | [99,634.5, 100,987.3] | [95,236.4, 96,648.9] | 3.82% | 22 | 435 | 663 | 509.9 | 96.1 | 21.2 | 51.3 | 0.9996 | 0.9706 | 200.0 | 99% |

| comparison | coupling | LB-based point | optimization interval | % of B's LB | paired bootstrap | gap-widened (heuristic) | sign |
|---|---|---|---|---|---|---|---|
| VSS = TS-RN - EV | paired (identical scenarios) | 3,475.8 | [2,199.0, 4,906.5] | 3.62 [2.29, 5.11] | [2,829.6, 4,176.1] | [1,552.8, 5,606.8] | A>B |
| VOP = TS-RN - BO | paired (identical scenarios) | 9,304.9 | [6,100.1, 10,735.6] | 10.32 [6.76, 11.90] | [8,739.9, 9,926.0] | [5,535.1, 11,356.8] | A>B |
| TS-CVaR - TS-RN | paired (identical scenarios) | 138.0 | [-1,292.7, 1,490.8] | 0.14 [-1.30, 1.50] | [-42.3, 311.1] | [-1,473.0, 1,663.8] | undetermined by optimization bounds |

## Profile high

| plan | RN value [LB, UB] | RA value [LB, UB] | train gap | x0 | sum n | sum b | departures | added | cancelled | emergency | booked rate | on-demand rate | CVaR90 | limited |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| EV | [43,472.6, 43,964.7] | [38,760.7, 39,372.8] | N/A | 40 | 502 | 640 | 506.2 | 34.6 | 30.4 | 31.7 | 0.9999 | 0.9551 | 230.8 | 87% |
| BO | [16,463.5, 20,071.8] | [11,534.6, 15,482.3] | 38.48% | 40 | 246 | 160 | 495.7 | 251.0 | 1.3 | 471.2 | 0.9989 | 0.9465 | 236.7 | 100% |
| TS-RN | [47,180.7, 48,245.4] | [42,480.3, 43,624.4] | 6.64% | 40 | 438 | 630 | 503.5 | 71.6 | 6.1 | 25.3 | 0.9997 | 0.9573 | 230.6 | 98% |
| TS-CVaR | [46,833.1, 47,959.0] | [42,188.7, 43,343.9] | 9.18% | 40 | 434 | 627 | 502.9 | 75.1 | 6.2 | 26.6 | 0.9998 | 0.9560 | 234.6 | 99% |

| comparison | coupling | LB-based point | optimization interval | % of B's LB | paired bootstrap | gap-widened (heuristic) | sign |
|---|---|---|---|---|---|---|---|
| VSS = TS-RN - EV | paired (identical scenarios) | 3,708.1 | [3,216.1, 4,772.8] | 8.53 [7.40, 10.98] | [3,219.0, 4,178.1] | [2,726.9, 5,242.8] | A>B |
| VOP = TS-RN - BO | paired (identical scenarios) | 30,717.2 | [27,108.9, 31,781.9] | 186.58 [164.66, 193.04] | [29,888.4, 31,541.0] | [26,280.1, 32,605.7] | A>B |
| TS-CVaR - TS-RN | paired (identical scenarios) | -347.7 | [-1,412.3, 778.2] | -0.74 [-2.99, 1.65] | [-493.2, -205.0] | [-1,557.9, 921.0] | undetermined by optimization bounds |

## Adjustment premiums

each premium plan is evaluated under its own costs; the base plan's value under those costs was not evaluated, so plans are compared by their first-stage response and by value intervals of different objectives (not a paired value difference).

| plan | RN value [LB, UB] | RA value [LB, UB] | train gap | x0 | sum n | sum b | departures | added | cancelled | emergency | booked rate | on-demand rate | CVaR90 | limited |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| base (TS-CVaR) | [85,955.3, 87,196.3] | [81,513.7, 82,845.8] | 2.80% | 31 | 436 | 643 | 506.9 | 86.5 | 15.6 | 43.9 | 0.9995 | 0.9688 | 207.1 | 96% |
| emergency_x1.5 | [86,587.3, 87,568.1] | [82,244.4, 83,232.0] | 2.75% | 32 | 442 | 623 | 511.1 | 86.5 | 17.4 | 65.0 | 0.9999 | 0.9729 | 197.5 | 98% |
| emergency_x4 | [85,600.3, 86,795.2] | [81,092.4, 82,396.8] | 3.18% | 40 | 435 | 663 | 505.7 | 86.1 | 15.5 | 17.0 | 0.9998 | 0.9678 | 213.7 | 98% |
| adjust_x1.5 | [87,025.4, 88,375.5] | [82,620.3, 84,045.8] | 28.84% | 35 | 429 | 638 | 510.1 | 96.9 | 15.8 | 47.7 | 0.9997 | 0.9713 | 201.2 | 100% |
| adjust_x4 | [82,757.8, 83,481.7] | [78,332.5, 79,088.1] | 4.17% | 29 | 456 | 657 | 508.8 | 67.8 | 15.0 | 32.3 | 1.0000 | 0.9667 | 211.0 | 89% |

RN = risk-neutral criterion; RA = plan's own risk-adjusted criterion. Metrics are those of the best risk-neutral recourse found per scenario. 'limited' = share of recourse solves stopped by the time limit (their values enter only through the [LB, UB] bounds). The gap-widened interval is a heuristic, not a rigorous 95% interval.
