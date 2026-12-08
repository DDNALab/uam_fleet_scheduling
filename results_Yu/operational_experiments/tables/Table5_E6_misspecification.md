# Table 5. Planning under a misspecified dependence model (500 paired scenarios per truth, risk-neutral criterion)

| truth | plan trained on | RN value [LB, UB] | regret interval | % of correct LB [interval] | on-demand rate | CVaR90 |
|---|---|---|---|---|---|---|
| U2_full | U2_full (correct) | [87,864, 88,669] | - | - | 0.9769 | 149.0 |
| U2_full | U0r_independent_raw | [83,581, 84,302] | [-5,088, -3,561] | -4.87 [-5.79, -4.05] | 0.9732 | 154.3 |
| U2_full | U0m_independent_marginal | [85,912, 88,578] | [-2,757, 715] | -2.22 [-3.14, 0.81] | 0.9718 | 266.5 |
| U2_full | U1_arrival_demand_only | [87,509, 88,484] | [-1,160, 620] | -0.40 [-1.32, 0.71] | 0.9764 | 157.3 |
| U2_full | U3_stronger | [85,978, 88,255] | [-2,691, 392] | -2.15 [-3.06, 0.45] | 0.9757 | 232.8 |
| U0m_independent_marginal | U0m_independent_marginal (correct) | [87,036, 87,848] | - | - | 0.9728 | 166.5 |
| U0m_independent_marginal | U0r_independent_raw | [80,996, 81,666] | [-6,852, -5,370] | -6.94 [-7.87, -6.17] | 0.9559 | 228.6 |
| U0m_independent_marginal | U1_arrival_demand_only | [86,215, 87,237] | [-1,632, 200] | -0.94 [-1.88, 0.23] | 0.9690 | 195.8 |
| U0m_independent_marginal | U2_full | [86,970, 87,774] | [-878, 738] | -0.08 [-1.01, 0.85] | 0.9720 | 171.3 |
| U0m_independent_marginal | U3_stronger | [86,598, 87,521] | [-1,249, 485] | -0.50 [-1.44, 0.56] | 0.9749 | 165.5 |

- Regret = Z(plan) - Z(correct plan) on the truth's scenarios. U0r: independent raw inputs (marginals not matched); U0m: independent, matched marginals; U1: arrival-demand dependence only; U2: full (base); U3: stronger dependence.
- Evaluated with the risk-neutral criterion only (no risk-adjusted bound).
