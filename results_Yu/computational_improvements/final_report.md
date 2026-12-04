# Final report: computational improvements for the full-scale stochastic UAM model

## Setup

- **Solver:** HiGHS 1.16 (highspy) only.
- **Machine:** 16 cores (24 logical), 16 solver threads.
- **Budget:** 3,600 s **end-to-end**, covering instance and model construction, warm-start generation, the solve, and integral recovery.
- **Target:** a certified relative gap of at most 5%. HiGHS computes it as (bound − incumbent) / incumbent, for maximization.
- **Primary instance:** T3, which is seed 60 with 50 raw scenarios reduced to 10.
- **Problem unchanged:** the optimization problem is the same as in the original runs. Every final solution was re-checked in the **original formulation F0**: bounds, integrality, every row, and the objective recomputed with the empirical VaR/CVaR.

## Result in one table (T3, seed 60)

| Run | Formulation | Start | Status | Incumbent | Bound | Rel. gap | Abs. gap | Solver s | End-to-end s | 5% met |
|---|---|---|---|---:|---:|---:|---:|---:|---:|:-:|
| E0 (original T3) | F0, 45,034 int | none | TimeLimit | −207,691 | 83,485 | 140% | 291,176 | 3,600 | 3,609 | no |
| E1 | F1, 34,384 int | none | NoSolution | – | 83,526 | – | – | 3,559 | 3,574 | no |
| E2 | F2, 6,710 int | none | NoSolution | – | 83,550 | – | – | 3,558 | 3,573 | no |
| E3 | F2 | single-scenario policy | TimeLimit | 78,895 | 83,560 | 5.91% | 4,665 | 2,621 | 3,576 | no |
| E4 | F3 | single-scenario policy, parallel recourse | TimeLimit | 78,856 | 83,547 | 5.95% | 4,691 | 3,128 | 3,575 | no |
| E5 | F3 + `heuristic_high` | same as E4 | TimeLimit | 78,856 | 83,544 | 5.94% | 4,687 | 3,126 | 3,574 | no |
| **E3_consensus** | **F2** | **consensus (mean)** | **GapReached** | **80,409** | **84,046** | **4.52%** | **3,637** | **59** | **501** | **yes** |
| ablation F0 | F0 | consensus (mean) | GapReached | 81,075 | 84,612 | 4.36% | 3,536 | 16 | 447 | yes |
| ablation F1 | F1 | consensus (mean) | GapReached | 80,838 | 84,612 | 4.67% | 3,773 | 16 | 451 | yes |

F0 + consensus, the recommended configuration, was then validated on seeds
61–64 (question 10).

- **Status means a certified gap, not optimality.** "GapReached" means HiGHS stopped because the certified gap fell below 5%. None of these solutions is claimed to be optimal.
- **The bound is the binding limit:** in every run the bound sits 4–5% above the incumbent.
- **The start is what HiGHS reports.** HiGHS accepted every submitted MIP start in full (source "J" in the log, at 3–5 s). It never found a better incumbent in any run.

Full metrics for every run are in the CSV files:
- **Computational summary** ([`computational_summary.csv`](computational_summary.csv)): presolved dimensions, presolve time, root LP time and objective, first-incumbent time, nodes and memory.
- **Ablation** ([`ablation_summary.csv`](ablation_summary.csv)).
- **Multi-seed validation** ([`multiseed_validation.csv`](multiseed_validation.csv)).
- **Scenario scalability** ([`scenario_scalability.csv`](scenario_scalability.csv)).

## Answers to the 14 questions

### 1. What caused the poor performance of T3 and T4?

**The primal side.** HiGHS did not find good feasible solutions. The dual bound was not the problem.

**The bound was already good at the root.** The T3 root LP bound is 84,612, and cuts lower it to about 83,500. Every good solution found later lies within 4–6% of the root LP bound.

**T3 never got a usable incumbent.**
- It spent more than 2,000 s in the root cut loop, separating 12,000–17,000 cuts per round.
- Its only incumbent came from rounding the LP solution: −207,691. That solution commits twice the sensible number of departures and leaves half of all passengers unserved.
- HiGHS never ran the sub-MIP heuristics that rescued T1 and T2.

**T4 never got any incumbent.** Its root LP alone took 613 s, on 1.08 M columns and 540k simplex iterations.

Model construction (5–25 s) and memory (11 GB at most, of 64 GB) were not limiting. Full details are in [`baseline_diagnosis.md`](baseline_diagnosis.md).

### 2. Which integer blocks were the largest burdens?

**By count:** passenger allocation and unserved variables ($y^B, y^O, \eta^B, \eta^O$) make up 27,694 of the 45,034 integers (61%). The departure adjustments $v^\pm$ make up 10,080 (22%).

**By LP size:** the continuous group-start flow $\chi$ makes up 77% of the columns and about two thirds of the nonzeros. It drives the root LP time.

**Removing the passenger integers exactly (E2) did not change the outcome.** The burden was therefore not the integer count itself. It was the failure of HiGHS's root heuristics to construct a coherent first-stage plan with matching recourse.

### 3. Were redundant integrality declarations materially affecting performance?

**No measurable benefit from removing them.**
- **F1:** declaring the implied and recoverable integers continuous removes 10,650 integer variables (45,034 → 34,384). The bound and solve behaviour stayed the same.
- **Cold runs:** E1 found no incumbent at all in 3,600 s, while E0 at least found the poor rounded one.
- **Warm-started ablation:** F0 and F1 both reach the target at the root, in about 16 s of solve time each.

### 4. Is the passenger-flow reformulation mathematically exact?

**Yes, as stated in Proposition 7 of [`mathematical_reformulations.md`](mathematical_reformulations.md).** F2 keeps the per-scenario integer class totals $U^B_s, U^O_s$ as integer variables. With those totals fixed, the remaining passenger allocation is a bipartite transportation problem with integral data. Its constraint matrix is totally unimodular, so an integral allocation with the same objective always exists.

**Why the integer totals are needed.** Without integer totals, the CVaR row $\rho_s \ge \omega_B U^B_s + \omega_O U^O_s - \zeta$, with $\omega_B \ne \omega_O$, can reward a fractional mix of the two classes. Section 4.4 explains why. Keeping the totals integral is what makes the reformulation exact under CVaR.

**Recovery.** After the solve, the integral allocation is recovered by a single min-cost-flow LP per scenario:
- it takes 0.3–0.4 s on T3;
- it does not use independent rounding;
- the recovered solution is checked for feasibility in F0.

**Numerical validation** ([`exactness_validation.csv`](exactness_validation.csv)):
- 12 small instances, each solved to proven optimality in F0, F1, F2 and F3, covering scarce resources, high demand, risk-neutral and different CVaR α/θ settings.
- Optimal objectives agree to within 1.5·10⁻⁶ in absolute terms.
- Fixed-first-stage objectives agree to within 7·10⁻¹⁰.
- Every recovered solution is feasible in F0 with the same objective.

**Novelty.** The integrality argument is the standard network-flow / TU result. What this work contributes is its application to the CVaR-coupled two-stage UAM model, together with the observation that the class totals must stay integral. It is not a new theoretical result.

### 5. How many integer variables does it eliminate?

| Formulation | Integer variables | After presolve |
|---|---:|---:|
| F0 | 45,034 | 44,423 |
| F1 | 34,384 | 34,343 |
| F2 | 6,710 | 6,709 |

The reduction from F0 to F2 is 38,324 integers (85%). F2 adds 20 integer total variables and 20 rows. The share is the same at every scenario count: S50 has 31,303 integers in F2, against 224,473 in F0.

### 6. Does it improve primal solutions, dual bounds, or both?

**Neither, measurably.**
- **The LP relaxation is the same,** so the root LP bound is identical: 84,611.70 in F0, F1 and F2.
- **Final bounds after 1 h** were 83,485 (E0), 83,526 (E1) and 83,550 (E2). That difference is not material.
- **Primal side:** cold F2 (E2) found no incumbent at all.
- **The F2 root LP is slower:** 32–34 s against 16 s in F0.
- **F2 makes the warm-start sub-MIPs worse.** HiGHS closes the per-scenario
  wait-and-see and recourse sub-MIPs faster on F0 within the same time limits.
  For example, on seed 61 the recourse gaps at 120 s are 0.2–0.8% in F0 against
  0.4–1.9% in F2. The F0 starts are therefore 0.05–0.9% better on every seed
  (question 10).

### 7. Which warm-start strategy gives the best benefit for its cost?

The **consensus warm start** is the strategy that worked. It is a primal heuristic; Section 6 of the reformulation document defines it fully.

**The steps:**
1. **Wait-and-see.** Solve each scenario's own two-stage problem, in parallel with 1 thread per process, 300 s and a 1% gap.
2. **Combine.** Take the probability-weighted mean of the first-stage decisions and round it.
3. **Repair.** Find the smallest change in planned departures that satisfies the first-stage rows, again by MIP. This step raises or lowers departures. An earlier raise-only version failed on 4 runs, because the rounded plan can exceed hub capacity.
4. **Recourse.** Solve each scenario's recourse with that first stage fixed, in parallel, 120 s at a 0.2% gap.
5. **Assemble and check.** Combine the scenarios, set VaR/CVaR to their empirical (Rockafellar–Uryasev) values, audit the result in the target model, and pass it to HiGHS through `Highs.setSolution`. HiGHS's log confirms that it accepted the start.

**Cost:** about 425 s for 10 scenarios.

**Start quality:**
- The starts reach 95.3–96.8% of the root LP bound (80,409–86,944 across the seeds).
- That is already inside the 5% target, or within 0.2% of it.

**Strategies compared:**

| Start | Generation s | Start objective (seed 60) | Gap reached |
|---|---:|---:|---:|
| Single most-probable-scenario policy + serial recourse (E3) | 938 | 78,895 | 5.91% |
| Same policy + parallel recourse 120 s (E4) | 430 | 78,856 | 5.95% |
| Same policy + parallel recourse 240 s (probe) | – | 79,043 | – |
| 4-scenario subset policy (probe) | 600 + | 46,527 | rejected |
| Consensus, weighted median (probe) | ~425 | 79,876 | – |
| **Consensus, weighted mean** | **~425** | **80,409–80,700** | **4.5–4.9%** |

**Repeated runs vary.** The wait-and-see solves are time-limited and run in parallel, so repeated runs give slightly different starts. Three seed-60 F2 runs gave 80,409, 80,588 and 80,700. All of them met the target.

### 8. Which formulation-strengthening techniques are effective?

**None measurably.**
- **F3: tightened bounds and release inequalities (E4).** These are valid inequalities. The ζ bound is objective-preserving rather than valid for every feasible point; Section 5 shows why it is safe. F3 added 1,119 rows. The final bound was 83,547, against 83,560 without F3.
- **HiGHS tuning (E5).** The `heuristic_high` profile (mip_heuristic_effort 0.6) changed nothing, giving 5.94% against 5.95%.
- **Tuning scope:** the profiles were chosen on seed 60 only, never per seed.

### 9. Can the 10-scenario full-scale program be solved within 1 h at a certified 5% gap?

**Yes.**

| Measure | E3_consensus |
|---|---|
| Certified gap | 4.52% (absolute 3,637) |
| End-to-end time | 501 s |
| Instance building | 4.7 s |
| Model construction | 6.5 s |
| Warm start | 425.7 s |
| HiGHS | 59.1 s |
| Recovery | 0.3 s |
| Verification in F0 (outside the budget) | 8.0 s, worst violation 8.8·10⁻¹¹ |

The solution is HiGHS's certified incumbent. **It is not a proven optimum.**

### 10. Is this robust across seeds?

**Yes, 5 of 5 seeds.** Each seed used the same configuration, with no per-seed tuning. Seeds 61–64 were not used for development.

| Seed | Variables | Max prob. | n_eff | Start = final | Bound | Gap | Warm start s | Solver s | End-to-end s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 60 | 209,453 | 0.26 | 6.19 | 80,700 | 84,612 | 4.85% | 424 | 19 | 450 |
| 61 | 205,833 | 0.38 | 4.70 | 83,886 | 87,276 | 4.04% | 426 | 17 | 450 |
| 62 | 214,438 | 0.24 | 6.87 | 85,496 | 89,599 | 4.80% | 424 | 20 | 454 |
| 63 | 226,992 | 0.72 | 1.88 | 83,638 | 86,437 | 3.35% | 425 | 56 | 488 |
| 64 | 216,276 | 0.26 | 5.46 | 86,944 | 90,984 | 4.65% | 425 | 22 | 454 |

**Summary across the five seeds:**
- **End-to-end time:** mean 459 s, median 454 s, max 488 s.
- **Gap:** mean 4.34%, max 4.85%.
- **First incumbent:** the start, at 2.8–3.7 s of solver time.
- **Model size:** within ±8% of seed 60, with 6,708–6,711 integers.

**Original formulation F0 with the same consensus start**
([`multiseed_validation_F0.csv`](multiseed_validation_F0.csv); seed 60 is the
F0 ablation run, seeds 61–64 are in `validation_F0/`). It also meets the target
on 5 of 5 seeds, and it gives a **smaller gap on every seed**:

| Seed | F0 integers | F0 start = final | Bound | F0 gap | F2 gap | F0 solver s | F0 end-to-end s |
|---|---:|---:|---:|---:|---:|---:|---:|
| 60 | 45,034 | 81,075 | 84,612 | 4.36% | 4.85% | 16 | 447 |
| 61 | 45,111 | 84,062 | 87,276 | 3.82% | 4.04% | 18 | 452 |
| 62 | 45,234 | 85,993 | 89,599 | 4.19% | 4.80% | 19 | 453 |
| 63 | 45,378 | 83,676 | 86,437 | 3.30% | 3.35% | 63 | 494 |
| 64 | 45,614 | 87,705 | 90,984 | 3.74% | 4.65% | 20 | 451 |

**F0 summary:**
- **Gap:** mean 3.88%, max 4.36%.
- **End-to-end time:** mean 459 s, max 494 s.
- **Feasibility:** every solution is feasible in F0.
- **Bounds:** identical to F2, because the LP relaxation is the same. The whole difference comes from the start.

**Probability concentration.** Seed 63 has the most concentrated distribution (max probability 0.72, n_eff 1.9). It had the smallest gap. No sensitivity is visible in the others.

**How close the starts are to the threshold.** Each start lies within 5% of the root LP bound, or very close to it, so HiGHS stops at or just after the root LP. This also means the margin is a few hundred units of objective. A start about 1% weaker would rely on root cuts to close the gap. The cuts lower the T3 bound by about 1% within 100 s, but this has not been tested.

### 11. What is the largest computationally tractable scenario count?

**50 scenarios without reduction (S50), the largest tested.** All five sizes, which use the same 50 raw scenarios, met the target.

| | Variables | Integers | Root LP s | Warm start s | Solver s | End-to-end s | Gap |
|---|---:|---:|---:|---:|---:|---:|---:|
| S10 | 209,453 | 6,710 | 19 | 425 | 19 | 451 | 4.85% |
| S15 | 324,436 | 9,783 | 35 | 845 | 35 | 891 | 4.94% |
| S20 | 443,540 | 12,857 | 77 | 848 | 187 | 1,049 | 4.45% |
| S30 | 665,936 | 19,007 | 187 | 1,270 | 187 | 1,480 | 4.98% |
| S50 | 1,086,486 | 31,303 | 670 | 1,880 | 670 | 2,583 | 4.96% |

**Warm-start time scales with the number of 12-process waves.** The wait-and-see and recourse stages take one wave per 12 scenarios: S10 needs 1 wave, S15–S20 need 2, S30 needs 3 and S50 needs 5. On a machine with more cores the waves would shrink.

**The root LP grows faster than linearly** (19 s → 670 s). This matches the 613 s that T4 took.

**Limits of these results:**
- S50 used 2,583 s, leaving about 1,000 s of headroom, and three of the gaps are within 0.06% of the 5% target.
- More scenarios than 50, or a weaker start, should not be assumed to fit.
- **No extrapolation beyond S50 is made.**

**Comparison with the original T4** (the same S50 instance in F0, cold): T4 found no incumbent in 3,600 s.

### 12. Is further decomposition development necessary?

**No, not for the stated target.** Every tested instance reaches it with an exact formulation, a primal heuristic start and HiGHS's own certified bound.

**When decomposition would matter.** It becomes relevant if:
- tighter gaps are required, since the LP bound itself limits the certificate to about 4–5%; or
- the model grows well beyond 50 scenarios, where the root LP (670 s at S50) dominates.

**Recommended direction for that case:**
- scenario decomposition with Lagrangian relaxation of the first-stage nonanticipativity, which gives valid upper bounds;
- or progressive hedging, with the consensus and recourse steps of the present warm start serving as primal recovery.

Either approach would exploit the same scenario separability, conditional on the first stage and ζ. Plain LP-duality Benders is not exact here, because the recourse contains integer charging and departure decisions. No decomposition was implemented.

### 13. Which improvements should go into the manuscript?

1. **The consensus warm start.** It is the improvement that made the problem solvable. Describe it as a primal heuristic that yields a feasible solution. The certificate comes from HiGHS's bound in the original model. It does not depend on the heuristic.
2. **The exact reformulations F1 and F2**, with Propositions 1–7, as a secondary
   result. They remove 85% of the integer variables exactly. State plainly that
   they gave **no speed-up**: with the consensus start, F0 performed slightly
   better on all five seeds, because HiGHS closes the warm-start sub-MIPs faster
   on F0. A smaller integer count did not make the problem easier for HiGHS.
3. **The diagnosis.** The certificate is limited by primal solutions, not by the bound: the root LP bound is within about 5% of every good solution found.
4. **The verification protocol:**
   - re-check every reported solution in F0;
   - recompute VaR/CVaR empirically;
   - report the absolute gap next to the relative gap;
   - include the full end-to-end time.

### 14. Which unsuccessful improvements should be excluded?

- **F1/F2 as a speed-up claim:** they are exact, but slightly worse than F0
  once the consensus start is used. Report them only as exact dimension
  reduction.
- **F3 bounds and release inequalities:** no effect on the bound or the solve time.
- **HiGHS profiles** (`heuristic`, `heuristic_high`, `no_restart`): no effect.
- **The single-scenario policy start and the 4-scenario subset start:** the first stops at 5.9%, the second is far worse.
- **The weighted-median consensus:** worse than the mean, and its first version made the recourse infeasible.
- **The raise-only first-stage repair:** it can be infeasible (`superseded_raise_only_repair/`).

## Recommendation

Use the **original formulation F0 with the consensus warm start**, solved by
HiGHS with the default profile. This is the simplest exact approach that
reliably meets the target.

- **Evidence:** it met the target on 5 of 5 seeds, with gaps of 3.30–4.36%
  (mean 3.88%) and at most 494 s end-to-end.
- **Comparison with F2:** F2 + consensus also met the target on 5 of 5 seeds,
  but with larger gaps (mean 4.34%), at the same speed.
- **Untested:** the scenario-scalability series S10–S50 was run with F2 only.
  F0 is expected to behave at least as well there, since its sub-MIPs solved
  faster on every seed, but this has not been run.
- **Role of F2:** keep it in the manuscript as an exact, validated dimension
  reduction, not as a computational improvement.

**Limitations:**
- **No solution is proven optimal.** All gaps are certified gaps between 3.35% and 4.98%.
- **Starts vary between runs,** because the warm start relies on time-limited parallel solves.
- **The margin to the 5% target is small** on several instances.
- **All timings come from one 16-core machine.**

## Record of failed and superseded runs

- **E1 and E2 (cold):** no incumbent. These are kept as results.
- **First batch** (`superseded_raise_only_repair/`):
  - The ablation runs for F0 and F1, and seeds 61 and 62, failed in the raise-only repair.
  - Its successful runs (seed 60, S10, S15) were rerun with the two-sided repair.
  - E3_consensus itself used the raise-only repair, which added 3 departures. It was not rerun. It is a valid configuration on that instance, because its repair succeeded.
- **Second batch** (`superseded_parser_crash/`): ablation F1 and seed 60 both reached the target (4.99%). Their log parser then crashed on a root row without a bound. The parser was fixed, and both runs were redone; the redone results are the ones reported above.
