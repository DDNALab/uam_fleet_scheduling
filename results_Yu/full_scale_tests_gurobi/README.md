# Full-scale tests T1–T3 with Gurobi

T1–T3 of the [full-scale tests](../full_scale_tests/README.md) solved again with
Gurobi instead of HiGHS. Everything except the solver is the same:
- the data and seeds (60/61);
- the raw and reduced scenarios and their probabilities;
- the formulation, the 5% gap target, the 3,600 s limit and 16 threads.

The results and the comparison with HiGHS are in
[`comparison_report.md`](comparison_report.md).

| | Raw → optimization scenarios | Seed | Gurobi result | HiGHS result |
|---|---|---:|---|---|
| T1 | 30 → 4 | 60 | 84,730.58 at 4.76%, 1,863 s | 84,584.00 at 4.84%, 1,152 s |
| T2 | 30 → 4 | 61 | 84,742.62 at 1.97%, 1,743 s | 83,925.27 at 2.91%, 1,577 s |
| T3 | 50 → 10 | 60 | time limit, −53,352 (bound 83,610) | time limit, −207,691 (bound 83,485) |

## Solver settings

| Parameter | Value | Source |
|---|---|---|
| Gurobi | 11.0.3 (gurobipy in `.venv`), academic licence | |
| MIPGap | 0.05 | same as HiGHS runs |
| TimeLimit | 3,600 s | same as HiGHS runs |
| Threads | 16 | same as HiGHS runs |
| MIPFocus / Cuts / Presolve | 1 / 2 / 2 | repository defaults in `solve_model`, not tuned |
| Seed | 0 (default) | |

The parameters actually applied are read back from Gurobi and stored in
`T*/experiment_result.json` → `solver_info`.

## Environment

The machine and Python environment are the same as for the HiGHS runs:
- i9-12900K, 63.7 GB RAM, Windows 11, Python 3.10.9;
- pulp 3.3.2, numpy 2.2.6.

The runs went sequentially on 2026-12-01 from 19:56 to 21:57. Code: commit
`f819f47` plus the uncommitted changes to `src/stochastic_model.py` and the
harness that are described in the report, §4.

## Reproduce

```powershell
python results_Yu/full_scale_tests/experiment_runner.py --solver gurobi all --experiments T1 T2 T3
```

Each `run` refuses to overwrite an existing `T*/run_summary.json`. Single
experiment: `--solver gurobi run T1`. Rebuild CSV and figures:
`--solver gurobi consolidate`.

## Contents

The layout is the same as `../full_scale_tests/`:
- `verification.{json,md}`: 42 configuration checks, all pass;
- `comparison_summary.csv`: with an added `solver` column;
- `experiment_manifest.json` and `batch_console.log`;
- `figures/`: fig1–fig6;
- `T1/`–`T3/`, each with:
  - `effective_config.json`, `run_summary.json`;
  - `solver.log` (Gurobi log), `solver_log_parsed.json`;
  - `experiment_result.json`, `feasibility_verification.json`, `operational_results.json`;
  - scenario pickles and diagnostics, memory profile and `solution_dump/`.
