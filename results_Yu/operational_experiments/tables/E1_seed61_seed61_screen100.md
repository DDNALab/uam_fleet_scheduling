# E1 policy benchmarks: seed 61, seed61_screen100 (100 scenarios, identical scenarios for all policies (paired))

| quantity | EV | BO | TS-RN | TS-CVaR |
|---|---|---|---|---|
| RN value [LB, UB] | [86,492.7, 87,206.8] | [72,300.6, 75,715.8] | [87,902.7, 89,000.0] | [87,892.8, 89,038.5] |
| RA value (0.9, 22, (2,1)) [LB, UB] | [84,366.0, 85,117.5] | [69,509.1, 73,205.2] | [85,699.3, 86,906.0] | [85,633.3, 86,941.7] |
| *first stage* | | | | |
| initial fleet x0 | 40.00 | 0.00 | 30.00 | 32.00 |
| planned departures sum n | 507.00 | 238.00 | 453.00 | 451.00 |
| reserved charger-periods sum b | 651.00 | 200.00 | 648.00 | 646.00 |
| *recourse* | | | | |
| departures | 512.22 | 501.62 | 508.86 | 508.50 |
| added flights | 53.24 | 270.92 | 76.41 | 78.23 |
| cancelled flights | 48.02 | 7.30 | 20.55 | 20.73 |
| emergency charger-periods | 34.92 | 516.08 | 38.77 | 36.89 |
| charging sessions | 472.22 | 501.62 | 478.86 | 476.50 |
| charged energy (kWh) | 13,380.01 | 14,442.10 | 13,456.79 | 13,385.98 |
| *service* | | | | |
| booked service rate | 0.9999 | 0.9982 | 0.9998 | 0.9996 |
| on-demand service rate | 0.9840 | 0.9637 | 0.9826 | 0.9825 |
| E unserved booked | 0.1000 | 1.40 | 0.1900 | 0.2900 |
| E unserved on-demand | 19.01 | 43.15 | 20.68 | 20.84 |
| P(any booked failure) | 0.0800 | 0.5700 | 0.1300 | 0.1500 |
| P(any on-demand failure) | 0.7800 | 0.9900 | 0.8200 | 0.8100 |
| mean wait booked (periods) | 0.9981 | 1.08 | 1.02 | 1.02 |
| mean wait on-demand (periods) | 0.9954 | 1.08 | 1.01 | 1.01 |
| *tail (loss = 2 U_B + U_O)* | | | | |
| VaR 0.90 | 66.00 | 103.00 | 64.00 | 73.00 |
| CVaR 0.90 | 99.50 | 128.70 | 103.20 | 103.30 |
| CVaR 0.95 | 111.40 | 140.00 | 114.40 | 115.40 |
| q95 unserved total | 99.35 | 124.40 | 100.30 | 103.20 |
| *objective decomposition (expected)* | | | | |
| revenue booked | 61,020.37 | 60,918.71 | 61,013.49 | 61,004.62 |
| revenue on-demand | 89,431.43 | 87,892.54 | 89,340.38 | 89,333.81 |
| charging cost | 2,209.73 | 2,403.85 | 2,276.89 | 2,258.53 |
| operating cost | 29,626.16 | 29,049.81 | 29,428.59 | 29,405.57 |
| emergency charging cost | 1,396.80 | 20,643.20 | 1,550.80 | 1,475.60 |
| added-flight cost | 2,129.60 | 10,836.80 | 3,056.40 | 3,129.20 |
| cancellation cost | 1,920.80 | 292.00 | 822.00 | 829.20 |
| penalty booked | 15.00 | 210.00 | 28.50 | 43.50 |
| penalty on-demand | 1,901.00 | 4,315.00 | 2,068.00 | 2,084.00 |
| fleet cost | 1,600.00 | 0.00 | 1,200.00 | 1,280.00 |
| reservation cost | 13,020.00 | 4,000.00 | 12,960.00 | 12,920.00 |
| commitment cost | 10,140.00 | 4,760.00 | 9,060.00 | 9,020.00 |
| net profit (reconciled) | 86,492.71 | 72,300.60 | 87,902.69 | 87,892.83 |

Metrics are those of the best risk-neutral recourse found per scenario (LB choice).

## Value measures (paired, identical scenarios)

| measure | criterion | LB-based point | optimization interval | % of denominator | denominator | paired bootstrap of LB choices | gap-widened interval (heuristic) | sign |
|---|---|---|---|---|---|---|---|---|
| VSS | risk-neutral | 1,410.0 | [695.9, 2,507.3] | 1.60 [0.79, 2.85] | 87,902.7 (LB of Z_TS-RN) | [1,166.9, 1,659.6] | [452.8, 2,757.0] | A>B |
| VSS (risk-adjusted, TS-CVaR vs EV) | risk-adjusted (0.9, 22, (2,1)) | 1,267.3 | [515.8, 2,575.7] | 1.48 [0.60, 3.01] | 85,633.3 (LB of Z_TS-CVaR (risk-adjusted)) | [998.9, 1,544.2] | [247.5, 2,852.6] | A>B |
| VOP | risk-neutral | 15,602.1 | [12,186.9, 16,699.4] | 17.75 [13.86, 19.00] | 87,902.7 (LB of Z_TS-RN) | [14,983.2, 16,273.1] | [11,568.0, 17,370.5] | A>B |
| VOP (risk-adjusted, TS-CVaR vs BO) | risk-adjusted (0.9, 22, (2,1)) | 16,124.2 | [12,428.1, 17,432.7] | 18.83 [14.51, 20.36] | 85,633.3 (LB of Z_TS-CVaR (risk-adjusted)) | [15,492.4, 16,827.9] | [11,796.3, 18,136.3] | A>B |
| TS-CVaR - TS-RN (risk-neutral criterion) | risk-neutral | -9.9 | [-1,107.2, 1,135.8] | -0.01 [-1.26, 1.29] | 87,902.7 (LB of Z_TS-RN) | [-157.6, 146.5] | [-1,254.9, 1,292.1] | undetermined by optimization bounds |
| TS-CVaR - TS-RN (risk-adjusted criterion) | risk-adjusted (0.9, 22, (2,1)) | -66.0 | [-1,272.7, 1,242.5] | -0.08 [-1.49, 1.45] | 85,633.3 (LB of Z_TS-CVaR (risk-adjusted)) | [-293.7, 179.5] | [-1,500.5, 1,487.9] | undetermined by optimization bounds |

The gap-widened interval is the paired bootstrap interval widened by the residual optimization gaps; it is a heuristic, not a rigorous 95% interval.
