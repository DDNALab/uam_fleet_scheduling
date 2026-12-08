# E5 aircraft readiness and resources (seed 60, screen 100)

Coupling: fleet cap / fleet cost: identical scenarios (paired to base); charging power: same arrivals and SoC, durations recomputed (scenario fingerprint identical, recourse problem differs); r_EP: CRN family.

| plan | RN value [LB, UB] | RA value [LB, UB] | train gap | x0 | sum n | sum b | departures | added | cancelled | emergency | booked rate | on-demand rate | CVaR90 | limited |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| base (TS-CVaR) | [85,955.3, 87,196.3] | [81,513.7, 82,845.8] | 2.80% | 31 | 436 | 643 | 506.9 | 86.5 | 15.6 | 43.9 | 0.9995 | 0.9688 | 207.1 | 96% |
| base CRN (ratio 0.30) | [88,232.1, 89,213.4] | [86,222.3, 87,218.5] | 2.83% | 37 | 452 | 632 | 509.4 | 77.0 | 19.6 | 42.1 | 1.0000 | 0.9850 | 93.6 | 96% |
| fleetcap20 | [85,345.8, 86,776.6] | [80,927.6, 82,442.8] | 3.12% | 19 | 438 | 667 | 506.9 | 85.9 | 17.0 | 46.2 | 0.9996 | 0.9671 | 203.4 | 99% |
| fleetcap60 | [86,129.7, 87,286.8] | [81,707.3, 82,945.4] | 35.94% | 48 | 441 | 608 | 507.7 | 84.0 | 17.3 | 44.7 | 0.9997 | 0.9697 | 203.2 | 99% |
| fleetcost20 | [86,659.1, 87,887.6] | [81,940.9, 83,532.2] | 3.30% | 36 | 445 | 632 | 507.1 | 81.3 | 19.1 | 44.4 | 0.9994 | 0.9692 | 217.9 | 98% |
| fleetcost80 | [83,235.5, 86,118.3] | [77,230.1, 81,776.3] | 9.19% | 19 | 431 | 667 | 507.2 | 92.3 | 16.1 | 54.2 | 0.9969 | 0.9650 | 273.9 | 100% |
| fleetcost160 | [83,650.0, 84,942.1] | [79,240.8, 80,606.9] | 3.65% | 11 | 444 | 688 | 505.8 | 82.1 | 20.3 | 42.5 | 0.9996 | 0.9653 | 202.9 | 99% |
| power90 | [82,254.2, 83,303.8] | [77,897.3, 78,957.3] | 4.28% | 40 | 437 | 824 | 507.0 | 86.3 | 16.3 | 43.5 | 0.9999 | 0.9697 | 200.4 | 99% |
| power180 | [90,777.4, 91,658.8] | [86,411.5, 87,327.1] | 4.86% | 14 | 443 | 481 | 510.3 | 84.5 | 17.2 | 26.3 | 0.9998 | 0.9718 | 198.9 | 94% |
| ratio025 | [84,154.3, 85,541.1] | [81,043.0, 82,478.5] | 3.84% | 40 | 445 | 701 | 502.0 | 77.9 | 20.9 | 45.0 | 0.9994 | 0.9722 | 142.1 | 99% |
| ratio035 | [90,002.4, 91,073.0] | [87,966.9, 89,056.0] | 3.28% | 23 | 450 | 573 | 508.1 | 77.7 | 19.7 | 40.8 | 0.9998 | 0.9840 | 94.8 | 97% |

| comparison | coupling | LB-based point | optimization interval | % of B's LB | paired bootstrap | gap-widened (heuristic) | sign |
|---|---|---|---|---|---|---|---|
| fleetcap20 - base (TS-CVaR) | paired (identical scenarios) | -609.4 | [-1,850.4, 821.4] | -0.71 [-2.15, 0.96] | [-848.1, -380.5] | [-2,089.1, 1,050.3] | undetermined by optimization bounds |
| fleetcap60 - base (TS-CVaR) | paired (identical scenarios) | 174.5 | [-1,066.5, 1,331.6] | 0.20 [-1.24, 1.55] | [-11.8, 367.7] | [-1,252.8, 1,524.8] | undetermined by optimization bounds |
| fleetcost20 - base (TS-CVaR) | paired (identical scenarios) | 703.8 | [-537.2, 1,932.4] | 0.82 [-0.62, 2.25] | [-173.3, 1,220.2] | [-1,414.3, 2,448.8] | undetermined by optimization bounds |
| fleetcost80 - base (TS-CVaR) | paired (identical scenarios) | -2,719.8 | [-3,960.8, 163.0] | -3.16 [-4.61, 0.19] | [-5,996.2, -969.7] | [-7,237.2, 1,913.1] | undetermined by optimization bounds |
| fleetcost160 - base (TS-CVaR) | paired (identical scenarios) | -2,305.2 | [-3,546.2, -1,013.2] | -2.68 [-4.13, -1.18] | [-2,697.9, -1,956.9] | [-3,938.9, -664.9] | A<B |
| power90 - base (TS-CVaR) | paired (identical scenarios) | -3,701.1 | [-4,942.1, -2,651.5] | -4.31 [-5.75, -3.08] | [-3,920.2, -3,481.3] | [-5,161.3, -2,431.7] | A<B |
| power180 - base (TS-CVaR) | paired (identical scenarios) | 4,822.2 | [3,581.2, 5,703.6] | 5.61 [4.17, 6.64] | [4,492.8, 5,155.2] | [3,251.7, 6,036.6] | A>B |
| ratio025 - base CRN (ratio 0.30) | not paired (different scenario sets) | -4,077.9 | [-5,059.1, -2,691.1] | -4.62 [-5.73, -3.05] | N/A | N/A | A<B |
| ratio035 - base CRN (ratio 0.30) | not paired (different scenario sets) | 1,770.3 | [789.1, 2,840.8] | 2.01 [0.89, 3.22] | N/A | N/A | A>B |

RN = risk-neutral criterion; RA = plan's own risk-adjusted criterion. Metrics are those of the best risk-neutral recourse found per scenario. 'limited' = share of recourse solves stopped by the time limit (their values enter only through the [LB, UB] bounds). The gap-widened interval is a heuristic, not a rigorous 95% interval.
