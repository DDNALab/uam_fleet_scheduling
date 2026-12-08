# E1 policy benchmarks: seed 62, seed62_screen100 (100 scenarios, identical scenarios for all policies (paired))

| quantity | EV | BO | TS-RN | TS-CVaR |
|---|---|---|---|---|
| RN value [LB, UB] | [84,761.8, 85,475.5] | [70,113.7, 73,911.7] | [86,246.5, 87,307.5] | [85,599.5, 87,440.1] |
| RA value (0.9, 22, (2,1)) [LB, UB] | [80,544.8, 81,257.3] | [65,233.9, 69,371.1] | [81,988.3, 83,098.1] | [80,684.1, 83,230.6] |
| *first stage* | | | | |
| initial fleet x0 | 40.00 | 1.00 | 29.00 | 33.00 |
| planned departures sum n | 507.00 | 245.00 | 443.00 | 448.00 |
| reserved charger-periods sum b | 651.00 | 194.00 | 648.00 | 637.00 |
| *recourse* | | | | |
| departures | 509.64 | 500.36 | 507.17 | 507.15 |
| added flights | 50.79 | 262.93 | 82.68 | 77.92 |
| cancelled flights | 48.15 | 7.57 | 18.51 | 18.77 |
| emergency charger-periods | 35.44 | 521.57 | 38.02 | 40.29 |
| charging sessions | 469.64 | 499.36 | 478.17 | 474.15 |
| charged energy (kWh) | 13,365.43 | 14,449.10 | 13,499.62 | 13,355.52 |
| *service* | | | | |
| booked service rate | 0.9999 | 0.9975 | 0.9999 | 0.9984 |
| on-demand service rate | 0.9719 | 0.9504 | 0.9709 | 0.9688 |
| E unserved booked | 0.1100 | 1.97 | 0.0900 | 1.27 |
| E unserved on-demand | 33.67 | 59.39 | 34.81 | 37.38 |
| P(any booked failure) | 0.0900 | 0.6800 | 0.0800 | 0.1700 |
| P(any on-demand failure) | 0.8000 | 1.00 | 0.8200 | 0.8900 |
| mean wait booked (periods) | 1.01 | 1.07 | 1.02 | 1.01 |
| mean wait on-demand (periods) | 1.02 | 1.06 | 1.03 | 1.02 |
| *tail (loss = 2 U_B + U_O)* | | | | |
| VaR 0.90 | 89.00 | 124.00 | 95.00 | 98.00 |
| CVaR 0.90 | 193.20 | 224.90 | 195.70 | 224.80 |
| CVaR 0.95 | 262.40 | 288.80 | 264.80 | 308.60 |
| q95 unserved total | 173.25 | 193.15 | 173.25 | 179.75 |
| *objective decomposition (expected)* | | | | |
| revenue booked | 61,019.48 | 60,866.28 | 61,020.22 | 60,936.08 |
| revenue on-demand | 88,927.55 | 87,386.68 | 88,869.55 | 88,663.74 |
| charging cost | 2,204.77 | 2,405.20 | 2,283.50 | 2,259.07 |
| operating cost | 29,461.81 | 28,996.76 | 29,316.82 | 29,313.51 |
| emergency charging cost | 1,417.60 | 20,862.80 | 1,520.80 | 1,611.60 |
| added-flight cost | 2,031.60 | 10,517.20 | 3,307.20 | 3,116.80 |
| cancellation cost | 1,926.00 | 302.80 | 740.40 | 750.80 |
| penalty booked | 16.50 | 295.50 | 13.50 | 190.50 |
| penalty on-demand | 3,367.00 | 5,939.00 | 3,481.00 | 3,738.00 |
| fleet cost | 1,600.00 | 40.00 | 1,160.00 | 1,320.00 |
| reservation cost | 13,020.00 | 3,880.00 | 12,960.00 | 12,740.00 |
| commitment cost | 10,140.00 | 4,900.00 | 8,860.00 | 8,960.00 |
| net profit (reconciled) | 84,761.76 | 70,113.71 | 86,246.54 | 85,599.54 |

Metrics are those of the best risk-neutral recourse found per scenario (LB choice).

## Value measures (paired, identical scenarios)

| measure | criterion | LB-based point | optimization interval | % of denominator | denominator | paired bootstrap of LB choices | gap-widened interval (heuristic) | sign |
|---|---|---|---|---|---|---|---|---|
| VSS | risk-neutral | 1,484.8 | [771.1, 2,545.7] | 1.72 [0.89, 2.95] | 86,246.5 (LB of Z_TS-RN) | [1,211.2, 1,756.7] | [497.5, 2,817.6] | A>B |
| VSS (risk-adjusted, TS-CVaR vs EV) | risk-adjusted (0.9, 22, (2,1)) | 139.3 | [-573.2, 2,685.7] | 0.17 [-0.71, 3.33] | 80,684.1 (LB of Z_TS-CVaR (risk-adjusted)) | [-2,613.9, 1,669.0] | [-3,326.4, 4,215.4] | undetermined by optimization bounds |
| VOP | risk-neutral | 16,132.8 | [12,334.8, 17,193.8] | 18.71 [14.30, 19.94] | 86,246.5 (LB of Z_TS-RN) | [15,475.7, 16,873.0] | [11,677.7, 17,934.0] | A>B |
| VOP (risk-adjusted, TS-CVaR vs BO) | risk-adjusted (0.9, 22, (2,1)) | 15,450.3 | [11,313.1, 17,996.7] | 19.15 [14.02, 22.31] | 80,684.1 (LB of Z_TS-CVaR (risk-adjusted)) | [12,402.4, 17,429.3] | [8,265.2, 19,975.7] | A>B |
| TS-CVaR - TS-RN (risk-neutral criterion) | risk-neutral | -647.0 | [-1,708.0, 1,193.5] | -0.75 [-1.98, 1.38] | 86,246.5 (LB of Z_TS-RN) | [-1,910.1, 54.3] | [-2,971.1, 1,894.9] | undetermined by optimization bounds |
| TS-CVaR - TS-RN (risk-adjusted criterion) | risk-adjusted (0.9, 22, (2,1)) | -1,304.1 | [-2,413.9, 1,242.3] | -1.62 [-2.99, 1.54] | 80,684.1 (LB of Z_TS-CVaR (risk-adjusted)) | [-4,050.6, 93.7] | [-5,160.4, 2,640.1] | undetermined by optimization bounds |

The gap-widened interval is the paired bootstrap interval widened by the residual optimization gaps; it is a heuristic, not a rigorous 95% interval.
