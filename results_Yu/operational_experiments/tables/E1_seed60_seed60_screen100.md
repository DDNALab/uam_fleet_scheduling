# E1 policy benchmarks: seed 60, seed60_screen100 (100 scenarios, identical scenarios for all policies (paired))

| quantity | EV | BO | TS-RN | TS-CVaR |
|---|---|---|---|---|
| RN value [LB, UB] | [84,129.0, 84,847.4] | [69,572.7, 73,052.1] | [86,116.9, 87,089.5] | [85,955.3, 87,196.3] |
| RA value (0.9, 22, (2,1)) [LB, UB] | [79,726.6, 80,500.7] | [64,681.4, 68,382.2] | [81,764.9, 82,736.8] | [81,513.7, 82,845.8] |
| *first stage* | | | | |
| initial fleet x0 | 40.00 | 0.00 | 28.00 | 31.00 |
| planned departures sum n | 507.00 | 238.00 | 442.00 | 436.00 |
| reserved charger-periods sum b | 650.00 | 196.00 | 650.00 | 643.00 |
| *recourse* | | | | |
| departures | 510.48 | 500.02 | 507.27 | 506.90 |
| added flights | 55.09 | 269.89 | 82.83 | 86.45 |
| cancelled flights | 51.61 | 7.87 | 17.56 | 15.55 |
| emergency charger-periods | 45.68 | 523.23 | 44.24 | 43.90 |
| charging sessions | 470.48 | 500.02 | 479.27 | 475.90 |
| charged energy (kWh) | 13,407.27 | 14,478.43 | 13,603.81 | 13,470.99 |
| *service* | | | | |
| booked service rate | 0.9999 | 0.9978 | 0.9999 | 0.9995 |
| on-demand service rate | 0.9710 | 0.9470 | 0.9698 | 0.9688 |
| E unserved booked | 0.0600 | 1.76 | 0.0800 | 0.4200 |
| E unserved on-demand | 34.87 | 63.64 | 36.21 | 37.45 |
| P(any booked failure) | 0.0500 | 0.6700 | 0.0600 | 0.1400 |
| P(any on-demand failure) | 0.8100 | 1.00 | 0.8400 | 0.8900 |
| mean wait booked (periods) | 0.9879 | 1.10 | 1.02 | 1.02 |
| mean wait on-demand (periods) | 1.01 | 1.10 | 1.02 | 1.03 |
| *tail (loss = 2 U_B + U_O)* | | | | |
| VaR 0.90 | 110.00 | 131.00 | 109.00 | 114.00 |
| CVaR 0.90 | 201.60 | 223.70 | 201.60 | 207.10 |
| CVaR 0.95 | 279.20 | 297.20 | 279.60 | 287.60 |
| q95 unserved total | 153.15 | 156.35 | 150.30 | 144.30 |
| *objective decomposition (expected)* | | | | |
| revenue booked | 61,023.06 | 60,894.97 | 61,021.14 | 60,996.46 |
| revenue on-demand | 89,174.26 | 87,431.82 | 89,092.78 | 89,003.31 |
| charging cost | 2,221.37 | 2,423.11 | 2,294.27 | 2,271.60 |
| operating cost | 29,515.71 | 28,983.41 | 29,324.51 | 29,308.90 |
| emergency charging cost | 1,827.20 | 20,929.20 | 1,769.60 | 1,756.00 |
| added-flight cost | 2,203.60 | 10,795.60 | 3,313.20 | 3,458.00 |
| cancellation cost | 2,064.40 | 314.80 | 702.40 | 622.00 |
| penalty booked | 9.00 | 264.00 | 12.00 | 63.00 |
| penalty on-demand | 3,487.00 | 6,364.00 | 3,621.00 | 3,745.00 |
| fleet cost | 1,600.00 | 0.00 | 1,120.00 | 1,240.00 |
| reservation cost | 13,000.00 | 3,920.00 | 13,000.00 | 12,860.00 |
| commitment cost | 10,140.00 | 4,760.00 | 8,840.00 | 8,720.00 |
| net profit (reconciled) | 84,129.04 | 69,572.67 | 86,116.95 | 85,955.27 |

Metrics are those of the best risk-neutral recourse found per scenario (LB choice).

## Value measures (paired, identical scenarios)

| measure | criterion | LB-based point | optimization interval | % of denominator | denominator | paired bootstrap of LB choices | gap-widened interval (heuristic) | sign |
|---|---|---|---|---|---|---|---|---|
| VSS | risk-neutral | 1,987.9 | [1,269.5, 2,960.4] | 2.31 [1.47, 3.44] | 86,116.9 (LB of Z_TS-RN) | [1,723.9, 2,253.8] | [1,005.5, 3,226.3] | A>B |
| VSS (risk-adjusted, TS-CVaR vs EV) | risk-adjusted (0.9, 22, (2,1)) | 1,787.1 | [1,013.0, 3,119.2] | 2.19 [1.24, 3.83] | 81,513.7 (LB of Z_TS-CVaR (risk-adjusted)) | [1,383.1, 2,189.7] | [609.0, 3,521.9] | A>B |
| VOP | risk-neutral | 16,544.3 | [13,064.8, 17,516.8] | 19.21 [15.17, 20.34] | 86,116.9 (LB of Z_TS-RN) | [15,888.5, 17,217.7] | [12,409.0, 18,190.2] | A>B |
| VOP (risk-adjusted, TS-CVaR vs BO) | risk-adjusted (0.9, 22, (2,1)) | 16,832.3 | [13,131.6, 18,164.4] | 20.65 [16.11, 22.28] | 81,513.7 (LB of Z_TS-CVaR (risk-adjusted)) | [16,080.6, 17,689.2] | [12,379.9, 19,021.3] | A>B |
| TS-CVaR - TS-RN (risk-neutral criterion) | risk-neutral | -161.7 | [-1,134.2, 1,079.3] | -0.19 [-1.32, 1.25] | 86,116.9 (LB of Z_TS-RN) | [-336.9, -5.6] | [-1,309.4, 1,235.4] | undetermined by optimization bounds |
| TS-CVaR - TS-RN (risk-adjusted criterion) | risk-adjusted (0.9, 22, (2,1)) | -251.2 | [-1,223.1, 1,081.0] | -0.31 [-1.50, 1.33] | 81,513.7 (LB of Z_TS-CVaR (risk-adjusted)) | [-517.5, -33.7] | [-1,489.5, 1,298.4] | undetermined by optimization bounds |

The gap-widened interval is the paired bootstrap interval widened by the residual optimization gaps; it is a heuristic, not a rigorous 95% interval.
