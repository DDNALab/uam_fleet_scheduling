# Table 2. Value of the stochastic solution, of preparation and of perfect information (paired, identical scenarios)

| seed (scenarios) | measure | LB-based point | optimization interval | % [interval] | paired bootstrap (LB choices) | sign |
|---|---|---|---|---|---|---|
| 60 (500) | VSS | 1,834 | [1,292, 2,591] | 2.09 [1.48, 2.96] | [1,728, 1,941] | A>B |
| 60 (500) | VSS RA (TS-CVaR vs EV) | 1,882 | [1,303, 2,720] | 2.23 [1.55, 3.23] | [1,761, 2,001] | A>B |
| 60 (500) | VOP | 16,193 | [13,232, 16,949] | 18.49 [15.11, 19.35] | [15,872, 16,538] | A>B |
| 60 (500) | VOP RA (TS-CVaR vs BO) | 17,138 | [13,963, 17,975] | 20.32 [16.56, 21.31] | [16,702, 17,561] | A>B |
| 60 (500) | TS-CVaR - TS-RN (risk-neutral) | 39 | [-717, 848] | 0.04 [-0.82, 0.97] | [1, 77] | undetermined by optimization bounds |
| 60 (500) | TS-CVaR - TS-RN (risk-adjusted) | 47 | [-744, 884] | 0.06 [-0.88, 1.05] | [-2, 90] | undetermined by optimization bounds |
| 60 (500) | EVPI | 3,062 | [2,306, 5,555] | 3.50 [2.63, 6.34] | N/A | A>B |
| 61 (100) | VSS | 1,410 | [696, 2,507] | 1.60 [0.79, 2.85] | [1,167, 1,660] | A>B |
| 61 (100) | VSS RA (TS-CVaR vs EV) | 1,267 | [516, 2,576] | 1.48 [0.60, 3.01] | [999, 1,544] | A>B |
| 61 (100) | VOP | 15,602 | [12,187, 16,699] | 17.75 [13.86, 19.00] | [14,983, 16,273] | A>B |
| 61 (100) | VOP RA (TS-CVaR vs BO) | 16,124 | [12,428, 17,433] | 18.83 [14.51, 20.36] | [15,492, 16,828] | A>B |
| 61 (100) | TS-CVaR - TS-RN (risk-neutral) | -10 | [-1,107, 1,136] | -0.01 [-1.26, 1.29] | [-158, 146] | undetermined by optimization bounds |
| 61 (100) | TS-CVaR - TS-RN (risk-adjusted) | -66 | [-1,273, 1,242] | -0.08 [-1.49, 1.45] | [-294, 180] | undetermined by optimization bounds |
| 62 (100) | VSS | 1,485 | [771, 2,546] | 1.72 [0.89, 2.95] | [1,211, 1,757] | A>B |
| 62 (100) | VSS RA (TS-CVaR vs EV) | 139 | [-573, 2,686] | 0.17 [-0.71, 3.33] | [-2,614, 1,669] | undetermined by optimization bounds |
| 62 (100) | VOP | 16,133 | [12,335, 17,194] | 18.71 [14.30, 19.94] | [15,476, 16,873] | A>B |
| 62 (100) | VOP RA (TS-CVaR vs BO) | 15,450 | [11,313, 17,997] | 19.15 [14.02, 22.31] | [12,402, 17,429] | A>B |
| 62 (100) | TS-CVaR - TS-RN (risk-neutral) | -647 | [-1,708, 1,194] | -0.75 [-1.98, 1.38] | [-1,910, 54] | undetermined by optimization bounds |
| 62 (100) | TS-CVaR - TS-RN (risk-adjusted) | -1,304 | [-2,414, 1,242] | -1.62 [-2.99, 1.54] | [-4,051, 94] | undetermined by optimization bounds |

- VSS = Z(TS-RN) - Z(EV); VOP = Z(TS-RN) - Z(BO); EVPI = Z(WS) - Z(TS-RN); RA rows use TS-CVaR and the risk-adjusted criterion. Denominator: LB of Z(TS-RN) (RA rows: RA LB of Z(TS-CVaR)).
- Optimization interval = [LB_A - UB_B, UB_A - LB_B]; 'undetermined' means it contains 0. The bootstrap interval reflects sampling only; insignificance is not evidence of equivalence.
