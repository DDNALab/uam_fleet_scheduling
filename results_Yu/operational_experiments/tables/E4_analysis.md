# E4 preparation ablation

Coupling: identical scenarios within each evaluation.


## seed60_screen100

| plan | RN value [LB, UB] | RA value [LB, UB] | train gap | x0 | sum n | sum b | departures | added | cancelled | emergency | booked rate | on-demand rate | CVaR90 | limited |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| full | [86,079.9, 87,195.9] | [81,696.1, 82,846.4] | 2.80% | 31 | 436 | 643 | 507.3 | 86.8 | 15.5 | 44.8 | 0.9998 | 0.9695 | 203.6 | 96% |
| no_fleet | [82,910.4, 84,256.9] | [78,146.0, 79,576.2] | 4.29% | 0 | 437 | 695 | 501.7 | 85.3 | 20.6 | 50.3 | 0.9990 | 0.9546 | 219.4 | 99% |
| min_departures | [80,084.0, 84,648.7] | [74,936.1, 80,303.6] | 6.27% | 40 | 217 | 632 | 508.4 | 299.7 | 8.4 | 43.5 | 0.9971 | 0.9615 | 249.9 | 100% |
| no_reservation | [74,516.8, 75,466.1] | [70,143.5, 71,121.3] | 3.23% | 40 | 442 | 0 | 504.9 | 80.3 | 17.3 | 649.1 | 0.9998 | 0.9687 | 203.9 | 98% |
| no_fleet+no_reservation | [70,060.0, 71,398.0] | [65,301.0, 66,725.1] | 3.95% | 0 | 434 | 0 | 499.2 | 85.2 | 20.0 | 717.6 | 0.9991 | 0.9530 | 220.4 | 99% |
| min_departures+no_reservation | [69,609.7, 72,873.0] | [65,079.8, 68,531.2] | 6.26% | 40 | 217 | 0 | 504.9 | 292.7 | 4.8 | 649.1 | 0.9990 | 0.9620 | 206.9 | 100% |

| comparison | coupling | LB-based point | optimization interval | % of B's LB | paired bootstrap | gap-widened (heuristic) | sign |
|---|---|---|---|---|---|---|---|
| value of the lever(s) removed in no_fleet = full - no_fleet | paired (identical scenarios) | 3,169.6 | [1,823.1, 4,285.5] | 3.82 [2.20, 5.17] | [2,564.1, 3,839.6] | [1,217.6, 4,955.6] | A>B |
| value of the lever(s) removed in min_departures = full - min_departures | paired (identical scenarios) | 5,996.0 | [1,431.2, 7,111.9] | 7.49 [1.79, 8.88] | [4,762.4, 7,911.9] | [197.7, 9,027.9] | A>B |
| value of the lever(s) removed in no_reservation = full - no_reservation | paired (identical scenarios) | 11,563.2 | [10,613.8, 12,679.1] | 15.52 [14.24, 17.02] | [11,370.9, 11,751.9] | [10,421.6, 12,867.9] | A>B |
| value of the lever(s) removed in no_fleet+no_reservation = full - no_fleet+no_reservation | paired (identical scenarios) | 16,019.9 | [14,682.0, 17,135.9] | 22.87 [20.96, 24.46] | [15,458.7, 16,632.9] | [14,120.7, 17,748.8] | A>B |
| value of the lever(s) removed in min_departures+no_reservation = full - min_departures+no_reservation | paired (identical scenarios) | 16,470.3 | [13,206.9, 17,586.3] | 23.66 [18.97, 25.26] | [16,048.6, 16,996.0] | [12,785.3, 18,112.0] | A>B |

## seed61_screen100

| plan | RN value [LB, UB] | RA value [LB, UB] | train gap | x0 | sum n | sum b | departures | added | cancelled | emergency | booked rate | on-demand rate | CVaR90 | limited |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| full | [87,574.2, 89,038.9] | [85,012.5, 86,942.2] | 2.93% | 32 | 451 | 646 | 508.5 | 78.4 | 20.9 | 37.1 | 0.9990 | 0.9816 | 117.1 | 99% |
| no_fleet | [85,782.6, 87,018.2] | [83,205.0, 84,507.8] | 3.30% | 0 | 443 | 705 | 505.7 | 83.7 | 21.0 | 43.7 | 0.9995 | 0.9733 | 120.6 | 99% |
| min_departures | [82,885.1, 86,490.3] | [80,494.1, 84,394.2] | 7.43% | 40 | 217 | 635 | 508.5 | 295.7 | 4.2 | 34.4 | 0.9984 | 0.9749 | 109.9 | 100% |
| no_reservation | [76,251.6, 77,145.6] | [74,122.3, 75,050.4] | 4.63% | 40 | 459 | 0 | 506.0 | 70.2 | 23.2 | 644.9 | 0.9999 | 0.9813 | 101.9 | 99% |

| comparison | coupling | LB-based point | optimization interval | % of B's LB | paired bootstrap | gap-widened (heuristic) | sign |
|---|---|---|---|---|---|---|---|
| value of the lever(s) removed in no_fleet = full - no_fleet | paired (identical scenarios) | 1,791.6 | [556.0, 3,256.3] | 2.09 [0.65, 3.80] | [958.6, 2,459.3] | [-277.0, 3,924.1] | A>B |
| value of the lever(s) removed in min_departures = full - min_departures | paired (identical scenarios) | 4,689.1 | [1,083.9, 6,153.9] | 5.66 [1.31, 7.42] | [3,868.4, 5,455.8] | [263.1, 6,920.6] | A>B |
| value of the lever(s) removed in no_reservation = full - no_reservation | paired (identical scenarios) | 11,322.6 | [10,428.6, 12,787.4] | 14.85 [13.68, 16.77] | [10,645.7, 11,764.3] | [9,751.6, 13,229.1] | A>B |

## seed62_screen100

| plan | RN value [LB, UB] | RA value [LB, UB] | train gap | x0 | sum n | sum b | departures | added | cancelled | emergency | booked rate | on-demand rate | CVaR90 | limited |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| full | [86,225.7, 87,441.1] | [81,977.5, 83,231.6] | 3.79% | 33 | 448 | 637 | 507.3 | 77.7 | 18.4 | 40.5 | 0.9996 | 0.9707 | 195.2 | 99% |
| no_fleet | [83,714.2, 85,015.9] | [79,100.7, 80,425.1] | 3.65% | 0 | 440 | 711 | 503.0 | 83.8 | 20.8 | 37.0 | 0.9992 | 0.9590 | 210.7 | 98% |
| min_departures | [80,208.5, 84,877.9] | [74,751.8, 80,664.2] | 10.65% | 40 | 217 | 623 | 505.2 | 291.2 | 2.9 | 46.7 | 0.9961 | 0.9604 | 248.5 | 100% |
| no_reservation | [74,562.9, 75,563.2] | [70,343.7, 71,351.0] | 4.02% | 40 | 434 | 0 | 504.8 | 87.8 | 17.0 | 646.4 | 0.9999 | 0.9701 | 195.5 | 99% |

| comparison | coupling | LB-based point | optimization interval | % of B's LB | paired bootstrap | gap-widened (heuristic) | sign |
|---|---|---|---|---|---|---|---|
| value of the lever(s) removed in no_fleet = full - no_fleet | paired (identical scenarios) | 2,511.5 | [1,209.8, 3,726.9] | 3.00 [1.45, 4.45] | [1,892.4, 3,204.9] | [590.6, 4,420.4] | A>B |
| value of the lever(s) removed in min_departures = full - min_departures | paired (identical scenarios) | 6,017.2 | [1,347.8, 7,232.7] | 7.50 [1.68, 9.02] | [4,844.2, 8,047.4] | [174.8, 9,262.9] | A>B |
| value of the lever(s) removed in no_reservation = full - no_reservation | paired (identical scenarios) | 11,662.8 | [10,662.4, 12,878.2] | 15.64 [14.30, 17.27] | [11,444.3, 11,877.8] | [10,444.0, 13,093.2] | A>B |

## seed60_confirm500 (full = E1 TS-CVaR on the same 500 scenarios)

| plan | RN value [LB, UB] | RA value [LB, UB] | train gap | x0 | sum n | sum b | departures | added | cancelled | emergency | booked rate | on-demand rate | CVaR90 | limited |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| full | [87,612.4, 88,421.9] | [84,337.1, 85,174.7] | 2.80% | 31 | 436 | 643 | 509.9 | 88.1 | 14.2 | 44.7 | 0.9999 | 0.9755 | 152.7 | 95% |
| no_fleet | [84,854.3, 85,874.3] | [80,841.4, 81,897.5] | 4.29% | 0 | 437 | 695 | 505.7 | 88.3 | 19.7 | 51.3 | 0.9994 | 0.9635 | 185.8 | 97% |
| min_departures | [82,440.3, 85,804.1] | [78,976.1, 82,565.1] | 6.27% | 40 | 217 | 632 | 511.2 | 301.5 | 7.3 | 42.5 | 0.9992 | 0.9697 | 159.5 | 100% |
| no_reservation | [75,840.8, 76,589.5] | [72,572.0, 73,348.9] | 3.23% | 40 | 442 | 0 | 507.6 | 81.5 | 15.8 | 651.7 | 1.0000 | 0.9742 | 154.1 | 95% |

| comparison | coupling | LB-based point | optimization interval | % of B's LB | paired bootstrap | gap-widened (heuristic) | sign |
|---|---|---|---|---|---|---|---|
| full - no_fleet | paired (identical scenarios) | 2,758.2 | [1,738.1, 3,567.6] | 3.25 [2.05, 4.20] | [2,445.9, 3,101.9] | [1,425.9, 3,911.4] | A>B |
| full - min_departures | paired (identical scenarios) | 5,172.1 | [1,808.3, 5,981.6] | 6.27 [2.19, 7.26] | [4,864.1, 5,497.1] | [1,500.3, 6,306.5] | A>B |
| full - no_reservation | paired (identical scenarios) | 11,771.7 | [11,022.9, 12,581.1] | 15.52 [14.53, 16.59] | [11,687.0, 11,856.3] | [10,938.3, 12,665.7] | A>B |

RN = risk-neutral criterion; RA = plan's own risk-adjusted criterion. Metrics are those of the best risk-neutral recourse found per scenario. 'limited' = share of recourse solves stopped by the time limit (their values enter only through the [LB, UB] bounds). The gap-widened interval is a heuristic, not a rigorous 95% interval.
