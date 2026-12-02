# Gurobi vs HiGHS on the full-scale tests (T1–T3)

T1–T3 from [`../full_scale_tests`](../full_scale_tests/comparison_report.md),
re-solved with Gurobi 11.0.3. Each run uses the same instance as the HiGHS run:
- the same data, seeds and raw scenarios;
- the same reduced scenario sets and probabilities;
- the same formulation.

Both solvers ran with a relative gap of 0.05, a time limit of 3,600 s and
16 threads. T4 (50 unreduced scenarios) was not run.

## 1. Headline numbers

| | Solver | Termination | Objective ($) | Best bound ($) | Gap | Runtime (s) | Nodes | First incumbent (s) |
|---|---|---|---:|---:|---:|---:|---:|---:|
| T1 | HiGHS  | gap target met | 84,584.00 | 88,680.87 | 4.84% | 1,152 | 2,256 | 35.8 |
| T1 | Gurobi | gap target met | **84,730.58** | 88,764.24 | 4.76% | 1,863 | 10,725 | 3 |
| T2 | HiGHS  | gap target met | 83,925.27 | 86,368.42 | 2.91% | 1,577 | 9,311 | 28.2 |
| T2 | Gurobi | gap target met | **84,742.62** | 86,414.69 | 1.97% | 1,743 | 6,501 | 6 |
| T3 | HiGHS  | time limit | −207,690.86 | **83,485.36** | 140% | 3,600 | 3 | 168.3 |
| T3 | Gurobi | time limit | **−53,352.23** | 83,610.12 | 257% | 3,602 | 447 | 23 |

The Gurobi solutions were checked the same way as the HiGHS ones. All three
are feasible:
- every model row satisfied;
- no bound or integrality violations;
- all 8 independent operational checks pass.

They are in `T*/feasibility_verification.json`.

## 2. Verified findings

1. **Gurobi does not solve these instances faster.** T1 took 62% longer
   (1,863 s vs 1,152 s) and T2 took 11% longer (1,743 s vs 1,577 s). Neither
   solver reached 5% on T3 within the hour. In all three cases the bottleneck
   is the same as with HiGHS: finding good incumbents, not proving the bound.
2. **Gurobi's final incumbents are somewhat better.** T1 is higher by $147
   (+0.17%), T2 by $817 (+0.97%), and T3's very poor incumbent is about $154k
   less negative.
3. **HiGHS's bounds are slightly tighter.** They are lower by $83 (T1), $46 (T2)
   and $125 (T3). Both solvers spend most of the hour on the primal side.
4. **Gurobi finds feasible points much earlier.** Its first incumbent came at
   3–23 s, against 28–168 s for HiGHS. It also improves them step by step: 97
   improvements on T1 and 74 on T2, against 2 and 8 for HiGHS.
   - On T1, Gurobi had a positive incumbent at 150 s, and HiGHS first had one
     at 1,152 s.
   - On T2 the order is reversed: HiGHS at 643 s, Gurobi at 781 s.
   - In both solvers the incumbent that met the gap target arrived only in the
     last minutes of the run: Gurobi jumped from 74,348 to 84,743 at 1,742 s on
     T2.
5. **T3 is still out of reach.** With 10 scenarios (209,433 variables, 45,034
   integers) Gurobi got through 447 nodes against HiGHS's 3, but its best
   incumbent (−53,352) is far below the bound (≈83,600).
   - That incumbent has initial fleet x₀ = 0 and booked service of 72%. It is a
     poor heuristic point, not an operating plan.
   - The 257% vs 140% gap makes Gurobi look worse, but the gap is measured
     relative to |incumbent|, which is closer to zero for Gurobi. The absolute
     distance from bound to incumbent is $136,962 for Gurobi and $291,176 for
     HiGHS.
6. **Memory use.** Gurobi's peak private memory was:
   - T1: 5.7 GB vs HiGHS's 8.4 GB;
   - T2: 8.2 GB vs 11.0 GB;
   - T3: 9.0 GB vs 2.6 GB. HiGHS barely left the root node on T3.

## 3. Preliminary observations (single run each, not established)

- Each cell above is one run with one seed. MILP runtimes vary a lot when the
  seed or thread timing changes, and the 11–62% runtime difference on T1/T2 is
  within the range such variation commonly produces. These results do not show
  that either solver is faster on this model.
- Gurobi ran with the repository's built-in settings: MIPFocus=1 (favour
  feasibility), Cuts=2 and Presolve=2. Gurobi's defaults or other settings
  might behave differently. Following the original task rules, nothing was
  tuned per experiment.
- At T1, the two solvers' solutions differ in operational terms:
  - planned departures: 426 (Gurobi) vs 445 (HiGHS);
  - reserved charger-periods: 606 vs 615;
  - CVaR: 24.7 vs 18.0.

  Both are within 5% of their own bound, so these differences reflect the
  tolerance and are not a solver effect. Per the original instructions, the
  in-sample objectives are not read as differences in decision quality.

## 4. Implementation notes and fixes

All fixes are in `src/stochastic_model.py`. None changes the model.

1. **Size cap.** The Gurobi path had a hard-coded limit of 2,000
   variables/constraints, written for the size-limited pip licence, which
   rejected every full-scale model. The cap now applies only if a one-off probe
   (an empty 2,001-variable model) fails with error 10010. With the academic
   licence it does not apply.
2. **Log file.** `msg=False` set `OutputFlag=0`, which also disables Gurobi's
   `LogFile`. The log is now written with `LogToConsole=0`.
3. **Solver facts.** Status, objective, bound, gap, nodes, iterations, work
   units and the parameters actually used are now read from the Gurobi model.
   They are stored in `run_summary.json` and `experiment_result.json`.
   Previously a time-limited run with an incumbent was reported only as PuLP's
   "Not Solved".
4. **Threads.** The thread count goes to Gurobi's `Threads` parameter. The log
   confirms "Thread count was 16 (of 24 available processors)".

The harness (`../full_scale_tests/experiment_runner.py`) gained a `--solver`
option, a Gurobi log parser and a separate output folder. With
`--solver highs` it behaves as before, and nothing in `../full_scale_tests/`
was rewritten.

## 5. Things to keep in mind when reading the files

- **Gap definition.** Both solvers report |bound − incumbent| / |incumbent|,
  which the numbers above confirm. That ratio becomes large and hard to
  interpret when the incumbent is near zero or negative, as in T3.
- **Objective reconciliation on T3.** The objective recomputed from the
  exported solution is $699.60 above the model objective. This is expected for
  an incumbent that is not optimal:
  - The model's VaR/excess variables are only lower-bounded.
  - In a non-optimal incumbent they can sit above the true CVaR of the realized
    losses, and the risk term then charges for that slack.
  - The export computes CVaR from the realized losses.
  - At T1 and T2 the difference is below 1e-9.
- **Trace resolution.** Gurobi logs a progress line about every 5 s, plus one
  line per new incumbent. `fig3` and `fig4` therefore show steps at that
  resolution. The HiGHS traces in the sister folder log only at incumbent
  events, so their gap milestones are coarser.

## 6. Recommended next steps

1. Rerun T1/T2 with 3–5 Gurobi seeds and 3–5 HiGHS `random_seed` values before
   claiming either solver is faster.
2. Because the difficulty is on the primal side, give the T3 solve a starting
   solution: the T1 first-stage solution, or the 4-scenario solution with its
   first stage fixed. Gurobi accepts this via `Start` / `warmStart=True` in
   PuLP. This could be tested first on T3 without changing the model.
3. Try Gurobi with default settings (MIPFocus=0) and NoRelHeurTime once, as a
   documented sensitivity, not per-experiment tuning.
4. Add `gurobipy` to `requirements.txt` (or to an optional extra) if Gurobi runs
   should be reproducible from a fresh environment. It is currently installed
   in `.venv` only.
