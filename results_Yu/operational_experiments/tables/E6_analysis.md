# E6 dependence structures and misspecification (seed 60)

Coupling: own-truth screens: CRN family; confirmation: all five plans on identical 500 scenarios of each truth (paired), risk-neutral criterion.


## Each plan on scenarios of its own dependence model (100, CRN)

| plan | RN value [LB, UB] | RA value [LB, UB] | train gap | x0 | sum n | sum b | departures | added | cancelled | emergency | booked rate | on-demand rate | CVaR90 | limited |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| U0r_independent_raw | [97,132.4, 97,785.2] | [96,975.3, 97,762.3] | 3.76% | 12 | 481 | 493 | 518.2 | 56.4 | 19.1 | 17.0 | 1.0000 | 0.9986 | 7.8 | 98% |
| U0m_independent_marginal | [87,833.1, 89,000.7] | [85,672.6, 86,896.2] | 2.85% | 40 | 452 | 624 | 509.1 | 77.8 | 20.7 | 44.2 | 0.9999 | 0.9836 | 98.3 | 100% |
| U1_arrival_demand_only | [87,814.1, 89,102.3] | [85,282.3, 86,989.4] | 4.34% | 30 | 450 | 644 | 508.1 | 78.5 | 20.5 | 38.9 | 0.9991 | 0.9831 | 117.3 | 98% |
| U2_full | [88,232.1, 89,213.4] | [86,222.3, 87,218.5] | 2.83% | 37 | 452 | 632 | 509.4 | 77.0 | 19.6 | 42.1 | 1.0000 | 0.9850 | 93.6 | 96% |
| U3_stronger | [80,722.5, 82,037.7] | [76,293.0, 77,617.0] | 3.97% | 40 | 423 | 731 | 500.2 | 95.7 | 18.5 | 56.2 | 0.9996 | 0.9637 | 203.3 | 99% |

## Truth U2_full (500 scenarios, all plans paired)

| plan | RN value [LB, UB] | RA value [LB, UB] | train gap | x0 | sum n | sum b | departures | added | cancelled | emergency | booked rate | on-demand rate | CVaR90 | limited |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| U0r_independent_raw | [83,581.1, 84,302.4] | [80,187.4, N/A] | 3.76% | 12 | 481 | 493 | 507.1 | 58.5 | 32.5 | 215.5 | 0.9999 | 0.9732 | 154.3 | 98% |
| U0m_independent_marginal | [85,912.1, 88,578.4] | [80,049.5, N/A] | 2.85% | 40 | 452 | 624 | 508.4 | 78.9 | 22.5 | 44.0 | 0.9957 | 0.9718 | 266.5 | 96% |
| U1_arrival_demand_only | [87,508.7, 88,484.1] | [84,047.2, N/A] | 4.34% | 30 | 450 | 644 | 510.0 | 79.7 | 19.7 | 44.3 | 0.9995 | 0.9764 | 157.3 | 94% |
| U2_full | [87,863.7, 88,669.1] | [84,586.5, N/A] | 2.83% | 37 | 452 | 632 | 510.2 | 77.3 | 19.1 | 42.0 | 0.9999 | 0.9769 | 149.0 | 94% |
| U3_stronger | [85,978.4, 88,255.4] | [80,856.0, N/A] | 3.97% | 40 | 423 | 731 | 513.7 | 102.9 | 12.2 | 7.8 | 0.9968 | 0.9757 | 232.8 | 95% |

| comparison | coupling | LB-based point | optimization interval | % of B's LB | paired bootstrap | gap-widened (heuristic) | sign |
|---|---|---|---|---|---|---|---|
| misspecification: U0r_independent_raw - U2_full (truth U2_full) | paired (identical scenarios) | -4,282.5 | [-5,087.9, -3,561.2] | -4.87 [-5.79, -4.05] | [-4,459.3, -4,096.8] | [-5,264.7, -3,375.4] | A<B |
| misspecification: U0m_independent_marginal - U2_full (truth U2_full) | paired (identical scenarios) | -1,951.6 | [-2,757.0, 714.7] | -2.22 [-3.14, 0.81] | [-4,346.9, -290.7] | [-5,152.3, 2,375.7] | undetermined by optimization bounds |
| misspecification: U1_arrival_demand_only - U2_full (truth U2_full) | paired (identical scenarios) | -355.0 | [-1,160.4, 620.4] | -0.40 [-1.32, 0.71] | [-669.7, -85.9] | [-1,475.1, 889.4] | undetermined by optimization bounds |
| misspecification: U3_stronger - U2_full (truth U2_full) | paired (identical scenarios) | -1,885.2 | [-2,690.6, 391.7] | -2.15 [-3.06, 0.45] | [-3,963.6, -487.8] | [-4,769.0, 1,789.1] | undetermined by optimization bounds |

## Truth U0m_independent_marginal (500 scenarios, all plans paired)

| plan | RN value [LB, UB] | RA value [LB, UB] | train gap | x0 | sum n | sum b | departures | added | cancelled | emergency | booked rate | on-demand rate | CVaR90 | limited |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| U0r_independent_raw | [80,995.7, 81,666.0] | [75,966.1, N/A] | 3.76% | 12 | 481 | 493 | 501.0 | 54.4 | 34.4 | 203.2 | 0.9997 | 0.9559 | 228.6 | 96% |
| U0m_independent_marginal | [87,036.5, 87,847.5] | [83,373.5, N/A] | 2.85% | 40 | 452 | 624 | 508.7 | 76.4 | 19.7 | 45.5 | 0.9999 | 0.9728 | 166.5 | 95% |
| U1_arrival_demand_only | [86,215.1, 87,236.6] | [81,908.0, N/A] | 4.34% | 30 | 450 | 644 | 507.4 | 76.8 | 19.3 | 44.9 | 0.9993 | 0.9690 | 195.8 | 92% |
| U2_full | [86,970.0, 87,774.2] | [83,200.9, N/A] | 2.83% | 37 | 452 | 632 | 508.4 | 75.6 | 19.2 | 43.3 | 0.9998 | 0.9720 | 171.3 | 95% |
| U3_stronger | [86,598.1, 87,521.2] | [82,957.6, N/A] | 3.97% | 40 | 423 | 731 | 512.5 | 100.7 | 11.1 | 7.7 | 0.9998 | 0.9749 | 165.5 | 96% |

| comparison | coupling | LB-based point | optimization interval | % of B's LB | paired bootstrap | gap-widened (heuristic) | sign |
|---|---|---|---|---|---|---|---|
| misspecification: U0r_independent_raw - U0m_independent_marginal (truth U0m_independent_marginal) | paired (identical scenarios) | -6,040.8 | [-6,851.8, -5,370.4] | -6.94 [-7.87, -6.17] | [-6,475.9, -5,634.2] | [-7,286.9, -4,963.9] | A<B |
| misspecification: U1_arrival_demand_only - U0m_independent_marginal (truth U0m_independent_marginal) | paired (identical scenarios) | -821.3 | [-1,632.4, 200.1] | -0.94 [-1.88, 0.23] | [-1,485.0, -430.5] | [-2,296.1, 591.0] | undetermined by optimization bounds |
| misspecification: U2_full - U0m_independent_marginal (truth U0m_independent_marginal) | paired (identical scenarios) | -66.5 | [-877.6, 737.7] | -0.08 [-1.01, 0.85] | [-240.2, 55.1] | [-1,051.2, 859.3] | undetermined by optimization bounds |
| misspecification: U3_stronger - U0m_independent_marginal (truth U0m_independent_marginal) | paired (identical scenarios) | -438.3 | [-1,249.4, 484.7] | -0.50 [-1.44, 0.56] | [-707.3, -223.4] | [-1,518.3, 699.6] | undetermined by optimization bounds |

RN = risk-neutral criterion; RA = plan's own risk-adjusted criterion. Metrics are those of the best risk-neutral recourse found per scenario. 'limited' = share of recourse solves stopped by the time limit (their values enter only through the [LB, UB] bounds). The gap-widened interval is a heuristic, not a rigorous 95% interval.
