# E1 policy benchmarks: seed 60, seed60_confirm500 (500 scenarios, identical scenarios for all policies (paired))

| quantity | EV | BO | TS-RN | TS-CVaR |
|---|---|---|---|---|
| RN value [LB, UB] | [85,739.3, 86,281.6] | [71,380.5, 74,341.9] | [87,573.8, 88,329.9] | [87,612.4, 88,421.9] |
| RA value (0.9, 22, (2,1)) [LB, UB] | [82,454.8, 83,034.0] | [67,199.3, 70,374.3] | [84,290.4, 85,081.0] | [84,337.1, 85,174.7] |
| *first stage* | | | | |
| initial fleet x0 | 40.00 | 0.00 | 28.00 | 31.00 |
| planned departures sum n | 507.00 | 238.00 | 442.00 | 436.00 |
| reserved charger-periods sum b | 650.00 | 196.00 | 650.00 | 643.00 |
| *recourse* | | | | |
| departures | 513.27 | 503.96 | 509.76 | 509.89 |
| added flights | 55.00 | 274.47 | 84.04 | 88.13 |
| cancelled flights | 48.73 | 8.51 | 16.28 | 14.24 |
| emergency charger-periods | 42.24 | 528.40 | 44.06 | 44.67 |
| charging sessions | 473.27 | 503.96 | 481.76 | 478.89 |
| charged energy (kWh) | 13,492.88 | 14,603.90 | 13,657.82 | 13,543.96 |
| *service* | | | | |
| booked service rate | 0.9999 | 0.9986 | 0.9999 | 0.9999 |
| on-demand service rate | 0.9763 | 0.9564 | 0.9755 | 0.9755 |
| E unserved booked | 0.0580 | 1.12 | 0.0600 | 0.0660 |
| E unserved on-demand | 28.60 | 52.67 | 29.56 | 29.54 |
| P(any booked failure) | 0.0460 | 0.5320 | 0.0480 | 0.0460 |
| P(any on-demand failure) | 0.7800 | 1.00 | 0.8280 | 0.8140 |
| mean wait booked (periods) | 0.9881 | 1.09 | 1.00 | 1.01 |
| mean wait on-demand (periods) | 0.9976 | 1.09 | 1.02 | 1.02 |
| *tail (loss = 2 U_B + U_O)* | | | | |
| VaR 0.90 | 83.00 | 123.00 | 87.00 | 84.00 |
| CVaR 0.90 | 153.84 | 191.56 | 153.52 | 152.74 |
| CVaR 0.95 | 204.52 | 237.68 | 203.16 | 203.32 |
| q95 unserved total | 124.15 | 170.05 | 122.20 | 124.10 |
| *objective decomposition (expected)* | | | | |
| revenue booked | 61,023.19 | 60,939.56 | 61,023.42 | 61,022.76 |
| revenue on-demand | 90,063.60 | 88,640.27 | 90,013.83 | 90,006.53 |
| charging cost | 2,229.24 | 2,433.89 | 2,300.18 | 2,281.22 |
| operating cost | 29,670.50 | 29,196.47 | 29,462.51 | 29,470.22 |
| emergency charging cost | 1,689.60 | 21,135.92 | 1,762.56 | 1,786.80 |
| added-flight cost | 2,200.08 | 10,978.64 | 3,361.68 | 3,525.12 |
| cancellation cost | 1,949.20 | 340.24 | 651.36 | 569.60 |
| penalty booked | 8.70 | 167.40 | 9.00 | 9.90 |
| penalty on-demand | 2,860.20 | 5,266.80 | 2,956.20 | 2,954.00 |
| fleet cost | 1,600.00 | 0.00 | 1,120.00 | 1,240.00 |
| reservation cost | 13,000.00 | 3,920.00 | 13,000.00 | 12,860.00 |
| commitment cost | 10,140.00 | 4,760.00 | 8,840.00 | 8,720.00 |
| net profit (reconciled) | 85,739.27 | 71,380.47 | 87,573.76 | 87,612.44 |

Metrics are those of the best risk-neutral recourse found per scenario (LB choice).

## Value measures (paired, identical scenarios)

| measure | criterion | LB-based point | optimization interval | % of denominator | denominator | paired bootstrap of LB choices | gap-widened interval (heuristic) | sign |
|---|---|---|---|---|---|---|---|---|
| VSS | risk-neutral | 1,834.5 | [1,292.1, 2,590.6] | 2.09 [1.48, 2.96] | 87,573.8 (LB of Z_TS-RN) | [1,728.2, 1,940.6] | [1,185.8, 2,696.7] | A>B |
| VSS (risk-adjusted, TS-CVaR vs EV) | risk-adjusted (0.9, 22, (2,1)) | 1,882.4 | [1,303.1, 2,720.0] | 2.23 [1.55, 3.23] | 84,337.1 (LB of Z_TS-CVaR (risk-adjusted)) | [1,760.7, 2,000.8] | [1,181.4, 2,838.4] | A>B |
| VOP | risk-neutral | 16,193.3 | [13,231.9, 16,949.4] | 18.49 [15.11, 19.35] | 87,573.8 (LB of Z_TS-RN) | [15,872.2, 16,538.3] | [12,910.8, 17,294.4] | A>B |
| VOP (risk-adjusted, TS-CVaR vs BO) | risk-adjusted (0.9, 22, (2,1)) | 17,137.8 | [13,962.8, 17,975.4] | 20.32 [16.56, 21.31] | 84,337.1 (LB of Z_TS-CVaR (risk-adjusted)) | [16,701.9, 17,561.1] | [13,526.9, 18,398.7] | A>B |
| TS-CVaR - TS-RN (risk-neutral criterion) | risk-neutral | 38.7 | [-717.4, 848.2] | 0.04 [-0.82, 0.97] | 87,573.8 (LB of Z_TS-RN) | [0.8582, 76.5] | [-755.2, 886.0] | undetermined by optimization bounds |
| TS-CVaR - TS-RN (risk-adjusted criterion) | risk-adjusted (0.9, 22, (2,1)) | 46.8 | [-743.8, 884.4] | 0.06 [-0.88, 1.05] | 84,337.1 (LB of Z_TS-CVaR (risk-adjusted)) | [-2.0, 89.8] | [-792.6, 927.4] | undetermined by optimization bounds |
| EVPI | risk-neutral | 3,062.2 | [2,306.1, 5,555.0] | 3.50 [2.63, 6.34] | 87,573.8 (LB of Z_TS-RN) | N/A | N/A | A>B |

WS: incumbent sum 90,230.5 (feasible value, not a bound); combined lower value 90,636.0 (14 scenarios improved by policy recourse); bound sum (valid upper bound) 93,128.7.

The gap-widened interval is the paired bootstrap interval widened by the residual optimization gaps; it is a heuristic, not a rigorous 95% interval.
