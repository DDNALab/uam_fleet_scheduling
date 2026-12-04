# Coordinated eVTOL Scheduling under Demand Uncertainty

Research code for urban air mobility in the Dallas–Fort Worth region: Census-based
demand, correlated arrival scenarios, scenario reduction, and a two-stage
risk-averse (CVaR) MILP for charging, fleet activation and passenger service.

## Repository structure

```text
coord_schedule_UAM/
├── run_experiment.py          # main entry point
├── run_tests.py               # test suite
├── requirements.txt           # Python dependencies
├── input/                     # ACS 2022 JSON + Texas census tracts
├── output/                    # generated results (ignored by Git)
├── docs/MODEL_NOTES.md        # assumptions and open validation work
├── tests/                     # fast unit tests
└── src/                       # all code: plain modules, not a package
    ├── experiment_runner.py   # command line interface, runs the pipeline
    ├── uam_data_pipeline.py   # spatial demand: population → vertiports → OD flows
    ├── demand_model.py        # legacy temporal demand variant (unused)
    ├── economics.py           # fares, energy prices, charging duration
    ├── scenario_generator.py  # passenger and aircraft arrival scenarios
    ├── scenario_reduction.py  # tail-preserving scenario reduction
    ├── model_builder.py       # solver-ready input
    ├── stochastic_model.py    # aircraft-indexed MILP (paper §4.2)
    ├── aggregated_model.py    # duration-aggregated formulation (paper §4.3)
    ├── feasibility.py         # first-stage feasibility screening
    ├── solution_export.py     # objective breakdown and CSV export
    └── visualization.py       # HTML figures
```

## Installation

Python 3.10 or newer. From the repository root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

`highspy` provides the solver and needs no licence.

## How to run

Run every command from the repository root with the environment activated.

### Step 1 — run the model

```powershell
python run_experiment.py
```

Defaults: aggregated formulation, automatic solver, seed 60. It takes about a
minute and prints the objective breakdown, passenger service and CVaR. 

`--skip-solve` builds the model and checks the data pipeline without solving.

### Step 2 — pick the formulation

The aggregated formulation is the default because it is much smaller. The indexed
one is the exact reference from paper §4.2, and is only practical on small
instances.

| Formulation | Use it for | Command |
|---|---|---|
| `aggregated` | normal runs and experiments  | `python run_experiment.py` |
| `indexed` | checking the reference model  | `python run_experiment.py --formulation indexed` |



### Step 3 — pick the solver

`--solver auto` (the default) tries Gurobi, then HiGHS, then CBC, so this step is
optional. HiGHS is the practical choice; CBC is markedly slower and returns worse
solutions on the default instance.

| Solver | Needs | Command |
|---|---|---|
| HiGHS | comes with `highspy`, no licence | `python run_experiment.py --solver highs` |
| CBC | comes with `pulp` | `python run_experiment.py --solver cbc` |
| Gurobi | `gurobipy` and a licence | `python run_experiment.py --solver gurobi` |

Combine both choices in any order, separated by spaces — `--solver` can be added
to any command above.

`python run_experiment.py --help` lists every flag, including `--seed`,
`--export`, `--gap` and `--time-limit`.

### Step 4 — pick the instance size (`--preset`)

The default is the **pilot** instance: 08:00–11:00 (12 periods), three
destinations, 90 expected passengers, fleet cap 6, 30 raw → 4 scenarios.

`--preset full` switches to the published full-scale case without editing
`src/config.py`:

| Parameter | Pilot (default) | `--preset full` |
|---|---:|---:|
| Horizon | 08:00–11:00, 12 periods | 06:00–20:00, 56 periods |
| Destinations | 3 | 9 (`VERTIPORTS_RAW` + `PAPER_VERTIPORTS`) |
| Expected passengers | 90 | 2,000 (800 booked, 1,200 on-demand) |
| Expected incoming aircraft | 27 | 600 |
| Maximum initial ready fleet | 6 | 40 |
| Raw → retained scenarios | 30 → 4 | 100 → 10 |

Everything else (booking share 0.40, 35 chargers, 17 departures per period,
4 seats, 110 kWh, 120 kW, 70 % departure SoC, 20–60 % arrival SoC, 30-minute
wait, CVaR 0.90 / 22 / 2 / 1, costs and penalties) is the same in both.
Explicit flags always override the preset, e.g.
`--preset full --raw-scenarios 30 --optimization-scenarios 4 --seed 61`.

Further flags useful for large runs:

| Flag | Effect |
|---|---|
| `--no-reduction` | optimize over every raw scenario at its original probability |
| `--threads N` | fixed HiGHS thread count |
| `--solver-log FILE` | full HiGHS log (presolve and branch-and-bound) |
| `--output-dir DIR` | write `run_summary.json` and the `--export` CSVs here instead of `output/results` |

### Full-scale computational tests

The four full-scale scalability experiments are documented and reproduced in
[`results_Yu/full_scale_tests/`](results_Yu/full_scale_tests/README.md). Each
one is equivalent to:

```powershell
python run_experiment.py --preset full --formulation aggregated --solver highs --raw-scenarios 30 --optimization-scenarios 4 --seed 60 --time-limit 3600 --gap 0.05 --threads 16 --export --output-dir results_Yu/full_scale_tests/T1 --solver-log results_Yu/full_scale_tests/T1/solver.log

python run_experiment.py --preset full --formulation aggregated --solver highs --raw-scenarios 30 --optimization-scenarios 4 --seed 61 --time-limit 3600 --gap 0.05 --threads 16 --export --output-dir results_Yu/full_scale_tests/T2 --solver-log results_Yu/full_scale_tests/T2/solver.log

python run_experiment.py --preset full --formulation aggregated --solver highs --raw-scenarios 50 --optimization-scenarios 10 --seed 60 --time-limit 3600 --gap 0.05 --threads 16 --export --output-dir results_Yu/full_scale_tests/T3 --solver-log results_Yu/full_scale_tests/T3/solver.log

python run_experiment.py --preset full --formulation aggregated --solver highs --raw-scenarios 50 --optimization-scenarios 50 --no-reduction --seed 60 --time-limit 3600 --gap 0.05 --threads 16 --export --output-dir results_Yu/full_scale_tests/T4 --solver-log results_Yu/full_scale_tests/T4/solver.log
```

The instrumented harness (logs, memory, diagnostics, feasibility checks,
figures) is `python results_Yu/full_scale_tests/experiment_runner.py all`.

### Computational improvements (full-scale T3, HiGHS only)

[`results_Yu/computational_improvements/`](results_Yu/computational_improvements/README.md)
contains the exact reformulations, the warm start, all results and
[`final_report.md`](results_Yu/computational_improvements/final_report.md).
Every run uses HiGHS (highspy), a 3,600 s **end-to-end** budget and a 5% gap
target. Each run writes to its own folder and never overwrites an existing one
(`--force` overrides this). Run from `results_Yu/computational_improvements/`:

| Configuration | Command |
|---|---|
| Original formulation (F0, cold) | `python run_full.py --name E0_repro` |
| F1: implied integers continuous | `python run_full.py --name E1 --relax-implied-integers` |
| F2: + passenger-flow reformulation | `python run_full.py --name E2 --relax-implied-integers --passenger-flow` |
| F3: + bounds and release inequalities | add `--tight-bounds --release-inequalities` |
| HiGHS profile | add `--solver-profile heuristic_high` (or `heuristic`, `no_restart`) |
| **Recommended** (F0 + consensus warm start) | `python run_full.py --name F0_consensus --warm-start consensus-mean --ws-subset-time 300 --ws-subset-gap 0.01 --ws-recourse-time 120 --ws-recourse-gap 0.002 --ws-parallel` |
| F2 + consensus warm start (E3_consensus) | add `--relax-implied-integers --passenger-flow` to the line above |
| Other seed / scenario count | add `--seed 61`, or `--retained 30`, or `--retained 50 --no-reduction` |

The ablation, multi-seed and scalability batch is `run_batch_final.ps1`.
`python consolidate.py` rebuilds the CSV tables, figures and
`experiment_manifest.json`.

### Large-scenario optimization with a certified gap (A2-LD, HiGHS only)

[`results_Yu/large_scenario_optimization/`](results_Yu/large_scenario_optimization/final_report.md)
solves the full-scale model with 50, 100 and 200 **unreduced** scenarios
without building the extensive form.

**Algorithm A2-LD:**
- an L-shaped bound on the LP relaxation;
- one Lagrangian pass with LP-derived multipliers;
- a rounded LP plan, evaluated in parallel on every scenario.

It certified a gap of at most 5% (2.7–3.8%) within one hour on every tested
instance: seeds 60–64, at 100 and 200 scenarios.

**Documents:**
- proofs: [`mathematical_propositions.md`](results_Yu/large_scenario_optimization/mathematical_propositions.md);
- results and manuscript assessment: [`final_report.md`](results_Yu/large_scenario_optimization/final_report.md).

Run from `results_Yu/large_scenario_optimization/`:

| Experiment | Command |
|---|---|
| One A2-LD run | `python run_ld.py --name LD_final/seed60_S200 --seed 60 --scenarios 200 --no-consensus-candidate` |
| All final A2-LD runs (seeds 60–64; 50/100/200 scenarios) | `.\run_ld_seeds.ps1` |
| Bound check against the directly solved EF LP | `python validate_ld.py --scenarios 50` |
| Parallel scaling and 500-scenario out-of-sample evaluation | `.\run_stageB_oos.ps1` |
| Consensus baseline A2 | `python run_a2.py --name A2_rerun/S50 --scenarios 50` |
| Out-of-sample evaluation of one plan | `python evaluate_oos.py --run LD_final/seed60_S100 --scenarios 500` |
| Figures and tables | `python make_figures.py` |

The extensive-form baseline A1 is
`python ../computational_improvements/run_full.py --name ../large_scenario_optimization/A1/S100 --raw 100 --retained 100 --no-reduction --min-solve 1800 --warm-start consensus-mean --ws-subset-time 300 --ws-subset-gap 0.01 --ws-recourse-time 120 --ws-recourse-gap 0.002 --ws-parallel`,
run from `results_Yu/computational_improvements/`.

All runs use 16 worker processes with 1 HiGHS thread each. Each run writes its
own folder; finished runs are skipped unless `--force` is given.


## Outputs

- Console: objective breakdown, served/unserved passengers, CVaR.
- `output/results/run_summary.json` — seed, scenarios, solver status, objective.
- With `--export`: `output/results/solution_dump/*.csv`.

## Data

The 2022 ACS snapshot and the Texas census tract shapefile in `input/` are all the
workflow needs; no Census API key is required. See `input/README.md`.
