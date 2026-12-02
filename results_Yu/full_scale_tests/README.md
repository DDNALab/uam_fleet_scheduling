# Full-scale computational tests (T1–T4)

Scalability tests of the duration-aggregated two-stage CVaR model on the
published full-scale DFW case (`--preset full`), solved with HiGHS only.
The analysis and answers to the ten scalability questions are in
[`comparison_report.md`](comparison_report.md).

## Design

| | Raw scenarios | Optimization scenarios | Seed | Reduction |
|---|---:|---:|---:|---|
| T1 | 30 | 4 | 60 | tail-preserving backward reduction |
| T2 | 30 | 4 | 61 | tail-preserving backward reduction |
| T3 | 50 | 10 | 60 | tail-preserving backward reduction |
| T4 | 50 | 50 | 60 | none: T3's raw scenarios at probability 0.02 each |

All four runs share the same settings:
- Full preset: 06:00–20:00 (56 periods), 9 destinations, 2,000 expected passengers (800 booked), 600 expected incoming aircraft, initial fleet cap 40, 35 chargers, 17 departures per period, CVaR α = 0.90.
- Aggregated formulation.
- HiGHS 1.16.0 through highspy, with relative gap 0.05, time limit 3,600 s and 16 threads.

Formulation, objective, penalties, CVaR settings, capacities and scenario
probabilities are unchanged from the repository.

**Threads.** 16 is the scheduler size HiGHS picks by default on this machine (16 physical cores). The thread count is pinned so all four runs are identical; it was not tuned.

**T4 reuse.** T4 loads T3's pickled raw scenarios. [`T4/scenario_reuse_check.json`](T4/scenario_reuse_check.json) shows three identical SHA-256 fingerprints: the one stored by T3, the one of the loaded copy, and one from a fresh regeneration with seed 60.

## Environment

| | |
|---|---|
| CPU | Intel Core i9-12900K, 16 cores / 24 logical processors |
| RAM | 63.7 GB |
| OS | Windows 11 Enterprise 10.0.26200 |
| Python | 3.10.9 (venv) |
| Solver | HiGHS 1.16.0 (highspy), 16 threads |
| Other | pulp 3.3.2, numpy 2.2.6, pandas 2.3.3, geopandas 1.1.4 |
| Code | base commit `289688c` plus the uncommitted changes listed below |

The experiments ran sequentially on 2026-12-01 from 14:25 to 17:12, with nothing else heavy running on the machine.

## Reproduce

From the repository root, with the venv active:

```powershell
python results_Yu/full_scale_tests/experiment_runner.py verify      # 42 configuration checks, no solve
python results_Yu/full_scale_tests/experiment_runner.py run T1      # one experiment (refuses to overwrite)
python results_Yu/full_scale_tests/experiment_runner.py consolidate # CSV, figures, manifest
python results_Yu/full_scale_tests/experiment_runner.py all         # verify + T1..T4 + consolidate
```

`run TX` refuses to run if `TX/run_summary.json` already exists. Pass `--force` to re-run into the same folder. Each experiment runs in its own Python process, so the HiGHS thread scheduler and the memory measurement start fresh.

The plain command-line equivalents are in the main [README](../../README.md#full-scale-computational-tests).

## Contents

```text
full_scale_tests/
├── README.md                 this file
├── comparison_report.md      analysis, answers to the 10 questions
├── comparison_summary.csv    one row per experiment (computational + operational)
├── experiment_manifest.json  design, environment, per-experiment status and file list
├── experiment_runner.py      reproducible harness
├── verification.{json,md}    pre-run configuration checks (all 42 pass)
├── batch_console.log         console output of `all`
├── figures/                  fig1–fig6 (see below)
└── T1/ … T4/
    ├── effective_config.json         every parameter, seed and solver setting used
    ├── run_summary.json              summary written by run_experiment
    ├── solver.log                    complete HiGHS log
    ├── solver_log_parsed.json        B&B trace (incumbent/bound/gap vs time), presolve, report
    ├── console.log                   pipeline console output
    ├── experiment_result.json        computational metrics and termination class
    ├── experiment_status.json        stage reached (kept even after a crash)
    ├── memory_profile.json           sampled working set / private bytes
    ├── raw_scenarios.pkl.gz          raw scenario objects (+ _fingerprint.json)
    ├── retained_scenarios.pkl.gz     optimization scenarios with probabilities
    ├── scenario_diagnostics.json     raw vs retained statistics, N_eff, assignment
    ├── operational_results.json      first stage, expectations, utilization, inventory   (T1–T3)
    ├── feasibility_verification.json row/bound/integrality checks, objective reconciliation (T1–T3)
    └── solution_dump/*.csv           exported solution                                   (T1–T3)
```

T4 has no `operational_results.json`, `feasibility_verification.json` or
`solution_dump/` because HiGHS found no feasible solution within the hour.
All of T4's other diagnostics are kept.

| Figure | Content |
|---|---|
| `fig1_dimensions_vs_scenarios.png` | variables, integers, constraints and nonzeros vs scenario count |
| `fig2_construction_vs_solve_time.png` | PuLP construction and transfer time vs HiGHS runtime |
| `fig3_incumbent_and_bound.png` | incumbent and best bound vs runtime |
| `fig4_gap_vs_time.png` | relative gap vs runtime |
| `fig5_retained_probabilities.png` | retained scenario probabilities with N_eff |
| `fig6_period_utilization.png` | expected physical and reserved charger use and departure use by period |

## Implementation changes made for these tests

None of these changes the mathematical model. The pilot instance is reproduced exactly: same data hashes, same reduced set and probabilities, 2,001 variables × 1,124 constraints, objective 2,414.62 at a 4.88% gap, and all 5 tests pass.

1. **`--preset {pilot,full}`** (`src/config.py`). `FULL_SCALE` reuses `PAPER_BASE` and `PAPER_VERTIPORTS` (merged into `VERTIPORTS_RAW`). Pilot remains the default, and explicit flags override the preset.
2. **Preset propagation to the spatial demand pipeline** (`src/uam_data_pipeline.py`, `src/experiment_runner.py`). `load_vertiports`, `gravity_demand`, `passenger_time_profile` and `build_uam_data` used the pilot constants imported at module load. A full run would therefore have kept 12 periods and 3 destinations and given the 6 new destinations no fare. They now take the vertiports, horizon and passenger total as arguments.
3. **Derived parameters** (`src/config.py`). `expected_incoming_aircraft` is recomputed when `total_passengers` or `aircraft_passenger_ratio` is overridden, giving 600 instead of the pilot's 27. `build_parameters` now also returns the vertiport network and destination list.
4. **Guard** (`src/experiment_runner.py`). Raises an error if the demand grid and model periods disagree or a destination has no fare, instead of silently producing a wrong model.
5. **HiGHS log** (`src/stochastic_model.py`). The old code passed an invalid `logPath` option with output switched off, so no log was ever written. It now uses `log_file` and `log_to_console`.
6. **HiGHS threads** (`src/stochastic_model.py`). highspy keeps one global thread scheduler per process. Setting `threads` after it existed made HiGHS refuse to solve, and PuLP reported this as "NoSolution". The fix calls `highspy.Highs.resetThreadScheduler(True)` before applying `threads`.
7. **Solver facts** (`src/stochastic_model.py`). The solver now returns the HiGHS model status, objective, dual bound, gap, nodes, iterations and run time, which are recorded in `run_summary.json`.
8. **New options** (`src/experiment_runner.py`): `--no-reduction`, `--threads`, `--solver-log` and `--output-dir`. The new `on_raw_scenarios` hook and `raw_scenario_set` argument are used for the T4 reuse.
9. **Assignment tracking** (`src/scenario_reduction.py`, `src/scenario_generator.py`). Backward reduction now records which raw scenarios each representative absorbs (`Scenario.represents`). This is diagnostic only, and the probabilities are unchanged.
