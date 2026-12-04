# Large-scenario optimization with a certified gap: final report

Full-scale, risk-averse two-stage UAM model.
- Model scale: 14 h horizon, 15-minute steps, 2,000 passengers, 9 vertiports.
- Risk measure: CVaR with α = 0.9 and θ = 22.
- Scenarios are unreduced and equally likely.
- Solver: HiGHS 1.16 (highspy) only.
- Machine: 16 cores, 24 logical processors, 64 GB of memory.

Every number below comes from a file in this folder. The tables are in
`tables/` and the figures in `figures/`. The proofs are in
[`mathematical_propositions.md`](mathematical_propositions.md).

## 1. Summary

**Target met on every run.** The algorithm **A2-LD** certifies a gap of at
most 5% within 3,600 s end to end at 50, 100 and 200 unreduced scenarios, on
all five seeds (60–64). It never builds or solves the extensive form (EF).

| Scenarios | Runs | Certified gap | End-to-end time | Plans feasible in the full model |
|---|---|---|---|---|
| 50 | 1 (seed 60) | 3.03% | 892 s | 1 / 1 |
| 100 | 5 (seeds 60–64) | mean 3.02%, max 3.79% | mean 1,600 s, max 1,669 s | 5 / 5 |
| 200 | 5 (seeds 60–64) | mean 2.94%, max 3.08% | mean 2,869 s, max 2,961 s | 5 / 5 |

- **Gap definition:** (UB − LB)/LB, where LB is the objective of an audited
  feasible plan and UB is a proven upper bound.
- **Headroom:** the slowest 200-scenario run took 2,961 s. That leaves about
  11 minutes inside the hour on this machine.
- **Previous best method (A1):** the EF with a consensus warm start.
  - At 50 scenarios it certified 4.45% in 2,352 s.
  - At 100 scenarios it produced **no upper bound**. After 1,801 s HiGHS was
    still in the root LP, and the run took 5,045 s in all.

![Multi-seed robustness](figures/fig10_multiseed_robustness.png)

## 2. Algorithm A2-LD

Write the problem as max over z of Σ_s π_s V_s(z). The first-stage vector
z = (x0, n, b, ζ) has 562 components:
- x0: initial fleet;
- n: planned departures;
- b: charging reservations;
- ζ: the VaR threshold of the CVaR term.

Booking protection is also a first-stage variable. It appears only in
first-stage rows, so it lives in the master problem. Each scenario
subproblem has 27,688 variables.

1. **Persistent scenario workers.**
   - 16 processes, each with 1 HiGHS thread.
   - Each builds its scenario models once and keeps them in memory: 9–17 s in
     total.
   - Later steps change only bounds or objective coefficients and re-solve.
     LP re-solves are hot-started, about 0.02 s instead of 0.3 s cold.
2. **L-shaped bound on the LP relaxation** (Proposition 6).
   - Multi-cut Benders over z.
   - At each iteration, every scenario LP is solved at the master's point and
     returns one cut. The cut comes from its value and from the reduced costs
     of the fixed columns.
   - Speed-ups:
     - a box trust region;
     - the full master is solved every 5 iterations;
     - inactive cuts are pruned every 10 iterations.
   - The master value is a valid bound at every iteration, also after
     pruning.
   - Cost: 36–51 iterations; 18 s at 50 scenarios, 35–56 s at 100 and
     69–117 s at 200.
3. **Rounded LP plan.**
   - x0 and b are rounded, and n is repaired by a small LP.
   - The plan is evaluated by solving every scenario's recourse MILP in
     parallel (60 s limit, 0.2% gap).
   - LB = expected profit − C1 − θ·CVaR, computed from those solutions.
4. **Lagrangian bound with LP-derived multipliers** (Proposition 7).
   - Each scenario gets its own copy of z, with zero-mean prices
     μ_s = g_s − Σπ g. Here g_s is the cut-dual-weighted average of scenario
     s's cut gradients at the final L-shaped master.
   - Each priced scenario is solved as a MILP once (90 s), and HiGHS's
     *dual bound* is used.
   - The bound is valid for any zero-mean μ and for subproblems stopped at a
     time limit. No subgradient iterations are run.
5. **ζ refinement.** With ζ fixed at the current VaR, each scenario's recourse
   is re-solved with the CVaR penalty in its objective. For each scenario the
   better solution is kept, and the VaR is recomputed. This step never lowers
   LB.
6. **Audit.** The final plan and recourse are checked row by row against the
   original model.

Driver: [`run_ld.py`](run_ld.py). Implementation:
[`src/lagrangian_decomposition.py`](../../src/lagrangian_decomposition.py),
[`src/scenario_decomposition.py`](../../src/scenario_decomposition.py).

## 3. Correctness checks

- **L-shaped bound against the directly solved EF LP**
  (`validation/ld_check_S*.json`):

  | Scenarios | Direct EF LP | L-shaped bound | Difference | Note |
  |---|---|---|---|---|
  | 8 | 83,378.0 | 83,548.4 | +0.20% | |
  | 50 | 85,005.4 | 85,115.7 | +0.13% | the direct EF LP took 3,342 s; the L-shaped bound took 18 s |

  Both differences are within the 0.3% stopping tolerance.
- **Lagrangian bound below the LP bound**, as the theory requires.
  - 50 scenarios: 82,976 against 85,116. Every subproblem hit its time limit,
    so only dual bounds were used.
  - 8 scenarios: 81,367 against 83,548.
- **A1 versus A2-LD.** A1's EF bound and plans agree with A2-LD's
  certificates:
  - A1 plans: 80,121 at 50 scenarios and 83,159 at 100. Both are below A2-LD's
    UBs of 82,963 and 85,792.
  - A2-LD plans: 80,523 at 50 scenarios, which is below A1's EF bound of
    83,690.
- **Audits:** every A2-LD plan passed the full-model audit.
- **HiGHS 1.16 MIP-start defect (found during this work).**
  - A start passed with `setSolution` can be scored with a wrong objective in
    the presolved space. HiGHS then reports "Optimal" with an invalid dual
    bound. Observed: 58,805 with the start against −6,846 without, on the same
    subproblem.
  - All bound-producing solves now run without starts (section 8c of the
    propositions).
  - The A2 bound of the first 50-scenario run (86,146, in `A2/S50`) came from
    such solves and is **not used**. The rerun without starts
    (`A2_rerun/S50`) gave 86,141, so in this case the defect barely changed
    the value.
  - A1's EF solves also take a start. Their logs show the start scored at its
    true objective (−80,121.47 and −83,158.66), so the defect did not occur
    there.
- **Numerical fix at 200 scenarios.**
  - The master's point violated first-stage rows by up to 2.4·10⁻⁷, more than
    the scenario LPs' 10⁻⁷ tolerance, so every scenario LP was reported
    infeasible.
  - Those rows are now left free in the scenario LPs, since the master
    already imposes them. This leaves V_s unchanged on the master's feasible
    set (section 8a). Both failed logs are kept in `LD/`.

## 4. Scaling

| Scenarios | Model build | L-shaped | Plan evaluation | Lagrangian | ζ refinement | Total |
|---|---|---|---|---|---|---|
| 50 (seed 60) | 9 s | 18 s | 213 s | 362 s | 286 s | 892 s |
| 100 (mean of 5) | 10 s | 43 s | 410 s | 725 s | 408 s | 1,600 s |
| 200 (mean of 5) | 15 s | 90 s | 780 s | 1,274 s | 705 s | 2,869 s |

- **Time grows linearly with the scenario count.** Every phase except the
  L-shaped bound is one pass of scenario MILPs with a fixed time limit (60, 90
  or 40 s). With 16 workers its time is about ⌈S/16⌉ × limit.
- **The Lagrangian pass is the largest share.** All of its subproblems
  (1,550 of 1,550 across the 11 runs) stopped at the 90 s limit.
- **Memory** (`fig02`): the 16 workers peak at 20–25 GB combined, against
  5–9 GB for A1's single solver process. That is well within 64 GB.

![Runtime breakdown](figures/fig08_runtime_breakdown.png)

### Parallel speedup

Fixed-plan recourse on the 50 scenarios of seed 60
(`stageB/S50_scaling.csv`):

| Workers | 1 | 2 | 4 | 8 | 16 | 24 |
|---|---|---|---|---|---|---|
| Wall time (s) | 2,636 | 1,373 | 718 | 388 | 213 | 180 |
| Speedup | 1.0 | 1.9 | 3.7 | 6.8 | 12.4 | 14.6 |
| Efficiency | 100% | 96% | 92% | 85% | 77% | 61% |

- Past the 16 physical cores, hyperthreading adds little.
- **Caveat:** 38–44 of the 50 solves hit their 60 s limit at every worker
  count. A capped solve takes the same time whatever the number of workers, so
  these figures measure the parallel layer on a near-fixed workload. They are
  not a speedup of the whole algorithm.

## 5. Comparison of methods (seed 60)

| Method | Scenarios | Plan (LB) | UB | Certified gap | Time |
|---|---|---|---|---|---|
| A1: EF + consensus warm start | 50 | 80,121 | 83,690 | 4.45% | 2,352 s |
| A2: consensus plan + independent-scenario bounds | 50 | 79,740 | 86,141 | 8.03% | 1,538 s |
| **A2-LD** | 50 | 80,523 | 82,963 | **3.03%** | **892 s** |
| A1 | 100 | 83,159 | none | not certified | 5,045 s |
| **A2-LD** | 100 | 83,457 | 85,792 | **2.80%** | **1,637 s** |
| **A2-LD** | 200 | 83,291 | 85,707 | **2.90%** | **2,961 s** |

Three other methods named in the specification were not run:
- **A0** (cold EF): it was evaluated in the computational-improvements stage
  (`../computational_improvements/`). A1 is the stronger EF baseline and still
  failed at 100 scenarios.
- **A1-P**: A1's warm start is already parallel.
- **A3** (bundles): A2-LD met the target with independent scenarios, so
  bundles, progressive hedging and adaptive bundle refinement were not needed.
  This follows section 17 of the specification.

![A1 vs A2-LD](figures/fig01_runtime_vs_scenarios.png)

### Upper-bound strength (seed 60, `fig06`)

Gap between each bound and the best plan:

| Bound | 50 | 100 | 200 |
|---|---|---|---|
| Independent scenarios, CVaR-dual (A2; no nonanticipativity) | 6.98% | – | – |
| L-shaped LP | 5.70% | 5.28% | 5.45% |
| EF LP (direct, reference) | 5.57% | – | – |
| A1 EF root bound | 3.93% | none | – |
| **Lagrangian with LP multipliers** | **3.03%** | **2.80%** | **2.90%** |

- **The LP bound alone would just miss the target.** It ends 5.3–5.7% above
  the best plan.
- **The single Lagrangian pass closes about half of that.** It tightens the
  bound by 2.3–2.7% of the plan objective, across all 11 runs. This step is
  what makes the certificate work.

## 6. Why it works (mechanism analysis)

- **Little coupling.** Only 562 variables link the scenarios, against about
  27,700 per scenario and 2.2 million in the 100-scenario EF. The L-shaped
  master stays small, and its cost grows with the number of cuts, not with the
  scenario models.
- **The LP relaxation is close.** The EF LP is about 5.5% above the best plan.
  The integrality gap that remains sits mostly *inside* each scenario, not in
  the coupling. Pricing nonanticipativity with the LP duals and then enforcing
  integrality scenario by scenario recovers about half of it.
- **The LP supplies three things at once:**
  - the bound;
  - the multipliers;
  - a first-stage point that rounds to the best plan.

  The rounded LP plan was always the best candidate (`fig05`):
  - it came within 3.1–3.6% of the best UB before ζ refinement, and
    2.8–3.0% after;
  - the A1 warm start (mean of wait-and-see plans) came within 3.1–3.5%;
  - the mean of the Lagrangian plans was worst: 4.9–6.5%.
- **The scenario plans disagree widely, so averaging them fails.**
  - In every run, 78–82% of the first-stage variables take different values
    across the Lagrangian scenario plans (`fig09`). The mean standard
    deviation is 1.5–1.9 departures or reservations per variable. The fleet
    size x0 ranges from 32 to 40.
  - This disagreement does not shrink as scenarios are added.
  - Averaging scenario plans is a heuristic with no optimality guarantee, and
    here it gives the weakest candidate. The certificate comes from the bound,
    not from any consensus.
  - Since disagreement is nearly constant across seeds and sizes, these runs
    give no evidence that plan disagreement *predicts* how hard an instance
    is. The specification's hypothesis (section 14) is neither supported nor
    refuted.
- **Time limits are part of the design.**
  - Every Lagrangian subproblem stops at 90 s and most recourse solves at
    60 s. Validity does not depend on finishing, because dual bounds are used
    on one side and feasible solutions on the other.
  - The price is slack on both sides. Part of the 3% gap is incomplete
    recourse solves (LB too low) and incomplete subproblems (UB too high),
    not plan suboptimality.

![Bound trajectories](figures/fig03_bound_trajectories.png)

## 7. Out-of-sample evaluation (500 independent scenarios)

How it works:
- Each plan is fixed and evaluated on 500 scenarios drawn from an independent
  random stream (seed 1,000,000 + instance seed).
- Every scenario's recourse is solved separately, and the objective uses the
  empirical CVaR of the 500 losses.
- No 500-scenario MILP is built. Details: `tables/out_of_sample.csv`.

| Plan | Optimized on | In-sample | Out-of-sample | SE (mean profit) |
|---|---|---|---|---|
| A2-LD, seed 60 | 50 | 80,523 | 83,837 | 268 |
| A2-LD, seed 60 | 100 | 83,457 | 83,879 | 275 |
| A2-LD, seed 60 | 200 | 83,291 | 83,400 | 330 |
| A1, seed 60 | 50 | 80,121 | 83,067 | 349 |
| A1, seed 60 | 100 | 83,159 | 83,754 | 294 |
| A2-LD, seed 61 | 200 | 85,479 | 85,035 | 237 |
| A2-LD, seed 62 | 200 | 83,708 | 84,411 | 268 |
| A2-LD, seed 63 | 200 | 85,323 | 83,374 | 545 |
| A2-LD, seed 64 | 200 | 85,173 | 84,774 | 285 |

**These values are conservative estimates, and they cannot rank the plans.**
The seed-60, 200-scenario plan was evaluated a second time, with every
scenario's solver details recorded (`oos_diag/LD_S200_gap_analysis.json`):
- 460 of the 500 recourse solves stopped at the 60 s limit.
- The median MIP gap was 0.93%. Nine scenarios ended more than 10% from their
  bound; the worst was a solution of −24,142 against a bound of 94,676.
- The mean distance from solution to bound was about 1,700, roughly 2%.
- The repeated evaluation gave 83,321, against 83,400 the first time.

The differences between the seed-60 plans (at most about 800) are smaller than
this evaluation uncertainty, so **the plans cannot be ranked
out-of-sample**. In particular, these results give **no evidence** that 200
scenarios produce a better plan than 50 or 100. Statistical adequacy of a
scenario count is therefore **not** established here, and computational
tractability does not establish it either.

The large in-sample/out-of-sample difference of the 50-scenario plans (about
+3,000) shows that their in-sample objective is pessimistic. A few heavy-loss
scenarios dominate the CVaR term of a 50-scenario sample.

A firmer comparison would need tighter recourse solves. For example:
- re-solve scenarios whose gap exceeds 1% with a longer limit;
- use common random numbers and paired differences between plans.

That was not done here.

![Out-of-sample](figures/fig11_out_of_sample.png)

## 8. Limitations

- **One machine.** The 1-hour result holds on this 16-core machine with about
  11 minutes of headroom at 200 scenarios. Time scales as ⌈S/workers⌉ ×
  limits, so fewer cores need proportionally more time or shorter limits.
- **One configuration.** The time limits (60/90/40 s) and tolerances were set
  once and used for every seed. They were not tuned per seed. Shorter
  Lagrangian limits would loosen the UB. That trade-off was not explored.
- **The 50-scenario size was run for seed 60 only.** The other seeds were run
  at 100 and 200.
- **The small-instance validation predates the start fix.** `validate_small.py`
  (12 pilot cases; A2 bounds against exact EF optima) ran before the MIP-start
  defect was found, so A2's bound solves there used starts. All 12 bounds were
  still at or above the exact optimum, so no invalid bound appeared there. It
  was not rerun.
- **A1 at 200 scenarios was not run.** At 100 scenarios it did not finish the
  root LP in 1,800 s.

## 9. Manuscript assessment (section 16)

**Recommendation: Option 2.** That is the exact duration-aggregated
formulation combined with a standalone parallel decomposition algorithm with
valid optimality bounds. Concretely, it is A2-LD:
- an L-shaped LP bound;
- one Lagrangian pass with LP-derived multipliers;
- a rounded LP plan with ζ refinement.

It is the simplest approach that met the target robustly.

- **Option 1** (EF with a consensus warm start) does not scale. At 100
  scenarios the EF root LP alone exceeds the budget, and there is no bound.
- **Option 3** (iterative decomposition, progressive hedging, adaptive
  bundles) was not needed. One Lagrangian pass already gives about 3%.

**What is established, and not new:**
- the L-shaped method (Van Slyke & Wets, 1969);
- Lagrangian dual decomposition for stochastic integer programs (Carøe &
  Schultz, 1999);
- LP-based rounding;
- the CVaR linearization (Rockafellar & Uryasev, 2000);
- using LP duals as Lagrangian multipliers.

The combination of these alone is not a novelty claim.

**Adaptations to the UAM problem** (defensible as methodological
contributions of the paper, not as new theory):
- **ζ as a coupling variable.**
  - The VaR threshold is treated as a first-stage variable with bounds
    [0, L_max] (Lemma 1). This makes the CVaR objective decomposable.
  - ζ refinement is a cheap block-coordinate improvement that never lowers the
    objective.
- **First-stage commitments in the master.** Booking protection, which
  appears only in first-stage rows, is kept in the master. These rows are left
  free in the scenario LPs, which makes the L-shaped cuts numerically robust.
- **Rounding repair.** The departure-capacity repair turns the fractional LP
  point into a feasible commitment plan every time.
- **An inexpensive certificate.** A single Lagrangian pass with LP-derived
  multipliers, using time-limited dual bounds. This is the "computationally
  inexpensive optimality certification" asked for in section 16.

**Not supported by the results:**
- consensus or averaging as the source of plan quality: it gave the weakest
  candidate;
- scenario grouping by plan disagreement: disagreement is uniformly high;
- any claim about the statistically adequate scenario count (section 7).

**Scenario reduction in the manuscript.**
- **Removing it is justified:** A2-LD handles 200 unreduced scenarios within
  an hour with a certified gap, so reduction is no longer needed for
  tractability.
- **But the scenario count needs its own justification:** the choice of 100
  or 200 should rest on statistical evidence, such as out-of-sample
  confidence intervals with tighter recourse solves. These runs do not yet
  provide it.

## 10. Reproduction

From `results_Yu/large_scenario_optimization/`, with the repository's
`.venv`:

```powershell
python run_ld.py --name LD_final/seed60_S200 --seed 60 --scenarios 200 --no-consensus-candidate   # one A2-LD run
.\run_ld_seeds.ps1                       # all final-configuration runs (seeds 60-64, 50/100/200)
python validate_ld.py --scenarios 50     # EF LP vs L-shaped vs Lagrangian bound check
.\run_stageB_oos.ps1                     # parallel scaling + 500-scenario out-of-sample
python run_a2.py --name A2_rerun/S50 --scenarios 50                                               # consensus A2
python make_figures.py                   # figures/ and tables/
```

A1 runs use `../computational_improvements/run_full.py` with
`--raw S --retained S --no-reduction --min-solve 1800 --warm-start consensus-mean --ws-subset-time 300 --ws-subset-gap 0.01 --ws-recourse-time 120 --ws-recourse-gap 0.002 --ws-parallel`.
The exact command lines are stored in each run's `argv` field.
