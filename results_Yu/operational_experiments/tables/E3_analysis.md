# E3 booking share x charging capacity (CRN family, seed 60, screen 100)

Coupling: CRN: identical underlying random numbers; scenarios identical across m at fixed phi.

| plan | phi | m | RN value [LB, UB] | RA value [LB, UB] | train gap | x0 | sum n | sum b | departures | added | cancelled | emergency | booked rate | on-demand rate | CVaR90 | limited |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| phi00_m20 | 0.0 | 20.0 | [80,699.8, 81,761.6] | [75,418.9, 76,492.9] | 3.53% | 40 | 372 | 588 | 499.0 | 146.4 | 19.3 | 64.3 | N/A | 0.9726 | 244.9 | 93% |
| phi00_m25 | 0.0 | 25.0 | [81,442.1, 81,930.7] | [76,414.2, 76,901.2] | 3.03% | 40 | 370 | 596 | 498.6 | 147.5 | 18.9 | 57.2 | N/A | 0.9742 | 236.7 | 83% |
| phi00_m35 | 0.0 | 35.0 | [80,616.9, 81,828.9] | [75,562.2, 76,787.2] | 3.54% | 31 | 370 | 605 | 499.6 | 151.5 | 21.9 | 67.0 | N/A | 0.9735 | 233.3 | 92% |
| phi00_m45 | 0.0 | 45.0 | [81,279.7, 81,773.5] | [76,232.7, 76,742.5] | 3.28% | 27 | 380 | 616 | 498.1 | 138.7 | 20.7 | 62.6 | N/A | 0.9739 | 237.6 | 78% |
| phi20_m20 | 0.2000 | 20.0 | [84,811.9, 85,480.9] | [81,050.6, 81,739.6] | 2.73% | 40 | 402 | 609 | 503.1 | 117.3 | 16.2 | 49.3 | 1.0 | 0.9776 | 176.8 | 90% |
| phi20_m25 | 0.2000 | 25.0 | [84,981.7, 85,547.3] | [81,474.0, 82,042.7] | 2.84% | 35 | 408 | 631 | 504.1 | 114.5 | 18.3 | 43.1 | 1.0 | 0.9789 | 165.5 | 88% |
| phi20_m35 | 0.2000 | 35.0 | [84,270.9, 85,627.5] | [80,708.5, 82,124.2] | 3.29% | 36 | 405 | 624 | 505.0 | 117.5 | 17.5 | 48.8 | 0.9997 | 0.9772 | 164.6 | 99% |
| phi20_m45 | 0.2000 | 45.0 | [84,937.5, 85,530.9] | [81,423.4, 82,029.7] | 2.83% | 33 | 405 | 625 | 503.4 | 115.7 | 17.3 | 48.6 | 1.0 | 0.9785 | 167.0 | 90% |
| phi40_m20 | 0.4000 | 20.0 | [87,797.3, 88,977.5] | [85,451.3, 86,704.7] | 3.00% | 40 | 448 | 621 | 507.1 | 79.1 | 20.0 | 42.3 | 0.9998 | 0.9819 | 107.0 | 100% |
| phi40_m25 | 0.4000 | 25.0 | [88,027.1, 89,262.0] | [85,990.8, 87,273.0] | 2.97% | 39 | 444 | 630 | 508.9 | 82.6 | 17.7 | 40.1 | 0.9997 | 0.9837 | 93.3 | 99% |
| phi40_m35 | 0.4000 | 35.0 | [88,232.1, 89,213.4] | [86,222.3, 87,218.5] | 2.83% | 37 | 452 | 632 | 509.4 | 77.0 | 19.6 | 42.1 | 1.0000 | 0.9850 | 93.6 | 96% |
| phi40_m45 | 0.4000 | 45.0 | [88,144.8, 89,184.4] | [86,093.3, 87,162.9] | 2.95% | 33 | 446 | 641 | 508.8 | 81.5 | 18.6 | 41.0 | 0.9999 | 0.9846 | 96.9 | 99% |
| phi60_m20 | 0.6000 | 20.0 | [91,168.2, 91,623.9] | [90,153.0, 90,673.1] | 4.44% | 40 | 485 | 636 | 510.0 | 46.0 | 21.0 | 28.5 | 0.9999 | 0.9914 | 49.3 | 86% |
| phi60_m25 | 0.6000 | 25.0 | [91,403.2, 91,942.0] | [90,747.7, 91,332.0] | 4.26% | 35 | 473 | 645 | 510.9 | 54.7 | 16.8 | 30.9 | 1.0000 | 0.9936 | 34.1 | 94% |
| phi60_m35 | 0.6000 | 35.0 | [90,964.5, 91,891.3] | [90,194.2, 91,222.5] | 4.62% | 31 | 475 | 652 | 511.0 | 53.8 | 17.8 | 33.1 | 0.9999 | 0.9917 | 37.6 | 100% |
| phi60_m45 | 0.6000 | 45.0 | [91,287.6, 91,831.4] | [90,602.6, 91,185.8] | 4.37% | 32 | 473 | 653 | 511.3 | 55.3 | 17.0 | 30.1 | 0.9999 | 0.9934 | 33.6 | 94% |
| phi80_m20 | 0.8000 | 20.0 | [92,354.4, 92,759.4] | [91,593.6, 92,064.8] | 4.07% | 40 | 494 | 638 | 511.6 | 34.1 | 16.5 | 26.0 | 0.9998 | 0.9897 | 35.2 | 83% |
| phi80_m25 | 0.8000 | 25.0 | [92,663.3, 93,056.4] | [92,239.9, 92,688.5] | 3.84% | 36 | 493 | 645 | 511.4 | 33.2 | 14.8 | 25.6 | 0.9999 | 0.9917 | 22.8 | 85% |
| phi80_m35 | 0.8000 | 35.0 | [92,390.0, 93,175.2] | [91,816.1, 92,762.4] | 3.99% | 33 | 492 | 653 | 512.1 | 33.4 | 13.3 | 26.4 | 0.9997 | 0.9899 | 26.7 | 96% |
| phi80_m45 | 0.8000 | 45.0 | [92,571.9, 93,012.1] | [92,085.4, 92,584.7] | 3.89% | 33 | 491 | 651 | 511.8 | 34.9 | 14.1 | 26.0 | 0.9999 | 0.9913 | 24.0 | 96% |

| comparison | coupling | LB-based point | optimization interval | % of B's LB | paired bootstrap | gap-widened (heuristic) | sign |
|---|---|---|---|---|---|---|---|
| phi00_m20 - phi00_m35 (chargers, same booking share) | paired (identical scenarios) | 82.8 | [-1,129.1, 1,144.7] | 0.10 [-1.40, 1.42] | [-431.1, 858.9] | [-1,643.0, 1,920.8] | undetermined by optimization bounds |
| phi00_m25 - phi00_m35 (chargers, same booking share) | paired (identical scenarios) | 825.2 | [-386.8, 1,313.7] | 1.02 [-0.48, 1.63] | [426.0, 1,508.5] | [-786.0, 1,997.0] | undetermined by optimization bounds |
| phi00_m45 - phi00_m35 (chargers, same booking share) | paired (identical scenarios) | 662.8 | [-549.2, 1,156.5] | 0.82 [-0.68, 1.43] | [257.7, 1,337.6] | [-954.2, 1,831.4] | undetermined by optimization bounds |
| phi20_m20 - phi20_m35 (chargers, same booking share) | paired (identical scenarios) | 541.1 | [-815.5, 1,210.1] | 0.64 [-0.97, 1.44] | [263.7, 785.8] | [-1,092.9, 1,454.7] | undetermined by optimization bounds |
| phi20_m25 - phi20_m35 (chargers, same booking share) | paired (identical scenarios) | 710.9 | [-645.7, 1,276.5] | 0.84 [-0.77, 1.51] | [530.5, 906.6] | [-826.1, 1,472.2] | undetermined by optimization bounds |
| phi20_m45 - phi20_m35 (chargers, same booking share) | paired (identical scenarios) | 666.7 | [-689.9, 1,260.0] | 0.79 [-0.82, 1.50] | [506.1, 848.6] | [-850.5, 1,441.9] | undetermined by optimization bounds |
| phi40_m20 - phi40_m35 (chargers, same booking share) | paired (identical scenarios) | -434.9 | [-1,416.1, 745.4] | -0.49 [-1.60, 0.84] | [-682.3, -213.6] | [-1,663.5, 966.6] | undetermined by optimization bounds |
| phi40_m25 - phi40_m35 (chargers, same booking share) | paired (identical scenarios) | -205.1 | [-1,186.3, 1,029.9] | -0.23 [-1.34, 1.17] | [-324.0, -83.7] | [-1,305.2, 1,151.2] | undetermined by optimization bounds |
| phi40_m45 - phi40_m35 (chargers, same booking share) | paired (identical scenarios) | -87.4 | [-1,068.6, 952.2] | -0.10 [-1.21, 1.08] | [-213.0, 33.8] | [-1,194.3, 1,073.5] | undetermined by optimization bounds |
| phi60_m20 - phi60_m35 (chargers, same booking share) | paired (identical scenarios) | 203.7 | [-723.1, 659.5] | 0.22 [-0.79, 0.72] | [-57.5, 430.6] | [-984.3, 886.3] | undetermined by optimization bounds |
| phi60_m25 - phi60_m35 (chargers, same booking share) | paired (identical scenarios) | 438.7 | [-488.1, 977.5] | 0.48 [-0.54, 1.07] | [325.3, 552.4] | [-601.5, 1,091.2] | undetermined by optimization bounds |
| phi60_m45 - phi60_m35 (chargers, same booking share) | paired (identical scenarios) | 323.1 | [-603.7, 866.9] | 0.36 [-0.66, 0.95] | [227.7, 427.3] | [-699.1, 971.1] | undetermined by optimization bounds |
| phi80_m20 - phi80_m35 (chargers, same booking share) | paired (identical scenarios) | -35.5 | [-820.7, 369.4] | -0.04 [-0.89, 0.40] | [-312.1, 188.6] | [-1,097.3, 593.6] | undetermined by optimization bounds |
| phi80_m25 - phi80_m35 (chargers, same booking share) | paired (identical scenarios) | 273.3 | [-511.9, 666.4] | 0.30 [-0.55, 0.72] | [156.2, 394.1] | [-629.0, 787.1] | undetermined by optimization bounds |
| phi80_m45 - phi80_m35 (chargers, same booking share) | paired (identical scenarios) | 181.9 | [-603.3, 622.2] | 0.20 [-0.65, 0.67] | [92.8, 277.2] | [-692.4, 717.4] | undetermined by optimization bounds |

RN = risk-neutral criterion; RA = plan's own risk-adjusted criterion. Metrics are those of the best risk-neutral recourse found per scenario. 'limited' = share of recourse solves stopped by the time limit (their values enter only through the [LB, UB] bounds). The gap-widened interval is a heuristic, not a rigorous 95% interval.
