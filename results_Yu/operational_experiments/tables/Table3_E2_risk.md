# Table 3. Risk aversion: plans trained at each (α, θ, ω) (seed 60, 100 paired screening scenarios)

| setting | RN value [LB, UB] | own objective [LB, UB] | base-ref LB | x0 | Σn | Σb | E profit | CVaR90 | on-demand rate |
|---|---|---|---|---|---|---|---|---|---|
| θ=0 | [86,117, 87,081] | [86,117, 87,081] | 81,765 | 28 | 442 | 650 | 86,117 | 201.6 | 0.9698 |
| θ=10 | [85,924, 86,981] | [83,926, 85,006] | 81,537 | 28 | 439 | 642 | 85,920 | 199.4 | 0.9699 |
| θ=22 | [85,955, 87,196] | [81,514, 82,846] | 81,514 | 31 | 436 | 643 | 85,934 | 200.9 | 0.9694 |
| θ=50 | [86,212, 87,327] | [76,243, 77,479] | 81,815 | 40 | 438 | 628 | 86,193 | 199.0 | 0.9700 |
| θ=100 | [86,001, 87,135] | [66,097, 67,453] | 81,612 | 40 | 445 | 619 | 85,967 | 198.7 | 0.9699 |
| α=0.80 | [86,007, 87,131] | [82,961, 84,152] | 81,577 | 28 | 437 | 648 | 85,989 | 200.9 | 0.9702 |
| α=0.95 | [86,149, 87,215] | [79,951, 81,141] | 81,715 | 35 | 442 | 637 | 86,138 | 203.4 | 0.9693 |
| ω=(1,1) | [86,042, 87,147] | [81,649, 82,799] | 81,641 | 31 | 442 | 641 | 86,032 | 199.2 | 0.9695 |
| ω=(4,1) | [86,201, 86,987] | [81,836, 82,632] | 81,838 | 29 | 442 | 642 | 86,188 | 197.8 | 0.9708 |

- Base setting (0.9, 22, (2,1)); one parameter varied per row. E profit and CVaR90 are those of the recourse chosen for the plan's own objective; base-ref LB re-coordinates its recourse candidates at the base setting.
- Monotonicity along θ was checked, not imposed: 0 violation(s) beyond the optimization bounds.
