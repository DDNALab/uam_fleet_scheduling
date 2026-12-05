# E2 risk aversion (seed 60, seed 60 screening stream, 100 scenarios, identical for all plans)

| plan | setting | own objective [LB, UB] | RN value [LB, UB] | base-ref LB | x0 | sum n | sum b | E profit | CVaR90 | CVaR95 | booked | on-demand | emergency | added | cancelled |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| theta0 (TS-RN) | theta=0 | [86,116.9, 87,080.8] | [86,116.9, 87,080.8] | 81,764.9 | 28 | 442 | 650 | 86,116.9 | 201.6 | 279.6 | 0.9999 | 0.9698 | 45.1 | 83.3 | 17.6 |
| theta10 | theta=10 | [83,925.7, 85,005.5] | [85,924.5, 86,981.4] | 81,537.1 | 28 | 439 | 642 | 85,919.7 | 199.4 | 279.8 | 0.9998 | 0.9699 | 50.1 | 86.3 | 17.9 |
| theta22 (TS-CVaR) | theta=22 | [81,513.7, 82,845.8] | [85,955.3, 87,196.3] | 81,513.7 | 31 | 436 | 643 | 85,933.5 | 200.9 | 283.6 | 0.9995 | 0.9694 | 45.4 | 87.3 | 15.6 |
| theta50 | theta=50 | [76,242.9, 77,478.7] | [86,211.6, 87,327.1] | 81,814.9 | 40 | 438 | 628 | 86,192.9 | 199.0 | 278.6 | 0.9998 | 0.9700 | 42.6 | 86.1 | 16.4 |
| theta100 | theta=100 | [66,097.1, 67,453.0] | [86,001.2, 87,134.8] | 81,612.4 | 40 | 445 | 619 | 85,967.1 | 198.7 | 278.2 | 0.9996 | 0.9699 | 49.0 | 82.2 | 19.6 |
| alpha080 | alpha=0.80 | [82,960.9, 84,152.0] | [86,007.5, 87,131.2] | 81,577.0 | 28 | 437 | 648 | 85,989.2 | 200.9 | 280.6 | 0.9998 | 0.9702 | 47.2 | 87.3 | 16.2 |
| alpha095 | alpha=0.95 | [79,951.3, 81,141.0] | [86,149.3, 87,215.0] | 81,715.2 | 35 | 442 | 637 | 86,137.7 | 203.4 | 281.2 | 0.9998 | 0.9693 | 42.1 | 82.4 | 17.0 |
| omega11 | omega=(1,1) | [81,649.4, 82,799.3] | [86,042.1, 87,146.9] | 81,640.6 | 31 | 442 | 641 | 86,031.8 | 199.2 | 278.4 | 0.9997 | 0.9695 | 45.5 | 82.8 | 17.6 |

Loss = omega_B U_B + omega_O U_O at the plan's own omega (CVaR columns); base-ref LB re-coordinates the plan's recourse candidates at (0.9, 22, (2,1)).

## Monotonicity along theta (checked, not imposed)

| from | to | d E profit | d CVaR90 | profit | CVaR |
|---|---|---|---|---|---|
| theta0 (TS-RN) | theta10 | -197.2 | -2.2 | yes | yes |
| theta10 | theta22 (TS-CVaR) | 13.8 | 1.5 | within bounds | no (reported as observed) |
| theta22 (TS-CVaR) | theta50 | 259.4 | -1.9 | within bounds | yes |
| theta50 | theta100 | -225.8 | -0.3000 | yes | yes |
