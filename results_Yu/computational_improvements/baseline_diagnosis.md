# Stage 0: diagnosis of the T1–T4 full-scale runs

**Sources** (all in `results_Yu/full_scale_tests/`, read-only):
- the complete HiGHS logs;
- the parsed traces;
- the exported T3 solution;
- the instances, rebuilt from the saved scenario pickles.

The rebuilt T1–T4 instances were checked against those pickles: the raw
fingerprints and the retained ids, probabilities and realizations are identical.
Script: [`stage0_diagnose.py`](stage0_diagnose.py). Data:
[`stage0/diagnosis.json`](stage0/diagnosis.json) and
[`stage0/block_counts.csv`](stage0/block_counts.csv).

## 1. Model dimensions

| | T1 | T2 | T3 | T4 |
|---|---:|---:|---:|---:|
| Scenarios | 4 | 4 | 10 | 50 |
| Variables | 74,672 | 80,152 | 209,433 | 1,086,386 |
| Integer variables | 18,269 | 18,313 | 45,034 | 224,473 |
| Constraints | 13,221 | 13,322 | 32,462 | 161,115 |
| Nonzeros | 167,923 | 178,875 | 465,682 | 2,407,910 |
| Presolved rows | 12,676 | 12,786 | 31,067 | 154,170 |
| Presolved columns | 74,369 | 79,855 | 208,648 | 1,082,518 |
| Presolve time (s) | 3.3 | 8.3 | 3.3 | 5.1 |
| PuLP construction + transfer (s) | 1.6 | 1.7 | 4.5 | 23.6 |

HiGHS presolve removes less than 5% of rows and less than 1% of columns. On T3
it reclassifies the integers as 10,059 binary, 34,364 general integer and 969
implied integer, leaving 163,256 continuous columns.

**Model construction is not a bottleneck.** It takes 4.5 s on T3 and 24 s on
T4, compared with a 3,600 s budget.

## 2. Integer and continuous variables by block (T3)

| Block | Symbol | Integer | Continuous |
|---|---|---:|---:|
| Booked passenger allocation | $y^B$ | 10,740 | |
| On-demand passenger allocation | $y^O$ | 10,001 | |
| Unserved booked | $\eta^B$ | 3,590 | |
| Unserved on-demand | $\eta^O$ | 3,363 | |
| Realized departures | $f$ | 5,040 | |
| Added departures | $v^+$ | 5,040 | |
| Cancelled departures | $v^-$ | 5,040 | |
| Duration-start counts | $w$ | 1,089 | |
| Emergency charging | $b^+$ | 560 | |
| Planned departures (1st stage) | $n$ | 504 | |
| Charger reservation (1st stage) | $b$ | 56 | |
| Deployed initial fleet | $A^0$ | 10 | |
| Initial ready fleet (1st stage) | $x_0$ | 1 | |
| Group-start flow | $\chi$ | | 162,184 |
| Booking protection (1st stage) | $q$ | | 1,074 |
| Completions / departure totals | $C, D$ | | 560 + 560 |
| Loss, CVaR excess, VaR | $L,\rho,\zeta$ | | 10 + 10 + 1 |
| **Total** | | **45,034** | **164,399** |

- **Passenger blocks.** $y$ and $\eta$ make up 61% of the integer variables
  (27,694).
- **Departure adjustments.** $v^\pm$ make up 22% (10,080).
- **Charging-side integers.** The integers that encode the aircraft and charging
  logic, $w$ and $f$, are only 6,129.
- **Group-start flow.** The continuous $\chi$ block dominates the matrix: 77% of
  the columns and about two thirds of the nonzeros. Each aircraft is its own
  charging group because arrival SoC is continuous.

T4 has the same composition, five times larger: 224,473 integers, of which
139,955 are passenger variables.

## 3. Solver behaviour

| | T1 | T2 | T3 | T4 |
|---|---:|---:|---:|---:|
| Root LP objective | 89,510.5 | 86,754.5 | 84,611.7 | 83,690.0 |
| Root LP time (s) | 3.9 | 3.6 | 16.4 | 613.4 |
| Root LP simplex iterations | 23,185 | 23,535 | 68,074 | 540,477 |
| Bound after root cutting | 88,683.5 | 86,415.3 | 83,485.4 | 82,958.6 |
| Final best bound | 88,680.9 | 86,368.4 | 83,485.4 | 82,958.6 |
| Time at root node (s) | 499 | 102 | > 2,000 (3 nodes at 3,600) | 3,600 (never left) |
| First incumbent (s) | 35.8 | 28.2 | 168.3 | none |
| First incumbent objective | −211,974 | −179,328 | −207,691 | – |
| Source of first incumbent | central rounding | central rounding | central rounding | – |
| Later incumbents | 1 (sub-MIP) | 7 (sub-MIP) | 0 | – |
| Final incumbent | 84,584 | 83,925 | −207,691 | – |
| B&B nodes | 2,256 | 9,311 | 3 | 0 |
| Peak private memory (GB) | 8.4 | 11.0 | 2.6 | 6.5 |

**Findings.**

1. **The dual bound is not the limitation.**
   - The bound barely moves after the root. On T1 it is 88,683 after the root
     cuts and 88,681 at the end.
   - Root cutting reduces it by only about 1% (T1: 89,511 → 88,683; T3:
     84,612 → 83,485).
   - On T1 and T2, the 5% gap is reached only when a sub-MIP heuristic finds a
     good incumbent (T1 at 1,152 s).
2. **Primal solution generation is the limitation.** On T1–T3 the first
   incumbent comes from rounding the LP solution ("central rounding") and is
   strongly negative. With the bounds above, a 5% gap requires an incumbent of
   at least about 79,500 on T3 and 79,000 on T4. Neither run gets close.
3. **T3 spends more than 2,000 s at the root node**, repeatedly separating cuts
   (12,000–17,000 cuts per round). It never runs the sub-MIP heuristics that
   eventually rescued T1 and T2, and it processes only 3 nodes.
4. **T4's root LP alone takes 613 s** (540k simplex iterations on 1.08 M
   columns). The cut loop then uses the rest of the hour. No heuristic ever
   produces a feasible point.
5. **Memory is not binding.** The peak is 11 GB of 64 GB.

## 4. Why the T3 incumbent is strongly negative

Exported incumbent, objective −207,690.86:

| Component | Value | Note |
|---|---:|---|
| First-stage fleet $x_0$ | 40 | (T1: 40) |
| Planned departures $\sum n$ | **947** | (T1: 445) |
| Reserved charger-periods $\sum b$ | 630 | (T1: 615) |
| Realized departures per scenario | 436–593 | about half the plan is cancelled |
| Cancellation cost per scenario | 23,840–27,440 | |
| Emergency charging per scenario | 23,520–29,680 | |
| Served share of demand per scenario | 47–50% | |
| Unserved booked per scenario | 363–425 of 800 | |
| Unserved penalties per scenario | 106,550–143,550 | |
| Expected scenario profit | −141,023 | |
| VaR / CVaR of the loss | 1,462 / 1,524 | |
| CVaR penalty $\theta\cdot$CVaR | 33,528 | |

How the objective breaks down:
- **Unserved-passenger penalties dominate.** About half of all passengers are
  unserved in every scenario, which costs about $118k of expected profit and
  about $33.5k through the CVaR term.
- **Departure plan.** The plan has twice as many committed departures as the T1
  policy. About half are cancelled, costing about $25k per scenario plus $19k of
  commitment cost.
- **Charging.** The incumbent also buys about $25k of emergency charging per
  scenario.

**Diagnosis.**
- The negative objective comes from **poor first-stage commitments**: an
  over-committed plan rounded from the LP.
- It also comes from **poor recourse**: half of the demand unserved, although
  the bound (≈83.5k) shows that almost all of it can be served.

Neither is a data or modelling issue. The same model reaches 84k on the
four-scenario instances, and the T1 first stage, with its recourse re-solved,
serves almost all of the T3 demand (Stage 3). The cause is an **optimization issue**: HiGHS never
leaves the root long enough to improve the rounded LP point.

## 5. Implications for the following stages

1. **Primary leverage: better primal solutions, either a MIP start or faster
   heuristics.** The bound is within about 1% of the eventual optima.
2. **Reducing the integer dimension (Stages 1–2) may help HiGHS's heuristics.**
   The rounding and sub-MIP heuristics fix or round integer columns, and
   passenger integers make up 61% of them. Stages 1–2 remove 85% of the
   integers exactly. Whether this changes the root-node behaviour has to be
   measured. The LP relaxation is the same, because the reformulations do not
   change it, so the bound cannot improve from them alone.
3. **The continuous $\chi$ block determines LP size.** It cannot be aggregated
   further without approximating energy costs, which is not done here. Its LP
   cost matters mostly for T4/S50.
4. **Model construction (about 5–25 s) does not need to be rewritten.**
