# Computational improvements for the full-scale stochastic UAM model

This folder holds every experiment for solving the full-scale 10-scenario
T3 instance (seed 60, 50 raw scenarios reduced to 10) with **HiGHS only**,
within **3,600 s end-to-end** at a **≤ 5% certified gap**. The budget includes
model construction, warm-start generation and the final solve.

**Outcome.** The target is met with the consensus warm start.
- **Recommended configuration:** the original formulation F0 + the consensus
  start. It meets the target on all five seeds, with gaps of 3.30–4.36% and at
  most 494 s end to end.
- **With the reformulation (F2):** it also meets the target on all five seeds,
  and on every scenario count up to 50 without reduction (S50: 2,583 s, 4.96%).

See [`final_report.md`](final_report.md).

## Where to read

| File | Contents |
|---|---|
| [`final_report.md`](final_report.md) | Answers to the 14 questions, recommendation |
| [`baseline_diagnosis.md`](baseline_diagnosis.md) | Stage 0: why T3/T4 failed |
| [`mathematical_reformulations.md`](mathematical_reformulations.md) / [`.tex`](mathematical_reformulations.tex) | Formulations F1–F3, propositions, proofs, recovery; the warm start (a primal heuristic) |
| [`exactness_validation.csv`](exactness_validation.csv) | 12 small instances × F0–F3: optimal objective, fixed-policy objective, recovered solution checked in F0 |
| [`computational_summary.csv`](computational_summary.csv) | E0–E5 and E3_consensus on T3 |
| [`ablation_summary.csv`](ablation_summary.csv) | Stages plus the consensus start on F0 / F1 / F2 |
| [`multiseed_validation.csv`](multiseed_validation.csv) | Seeds 60–64, F2 + consensus |
| [`multiseed_validation_F0.csv`](multiseed_validation_F0.csv) | Seeds 60–64, F0 + consensus (recommended) |
| [`scenario_scalability.csv`](scenario_scalability.csv) | S10, S15, S20, S30, S50 |
| [`experiment_manifest.json`](experiment_manifest.json) | Every run: command line, options, instance fingerprints |
| [`figures/`](figures/) | The 8 required figures |

## Run folders

Each run folder holds:
- `experiment_result.json`: the full record, with timings, sizes, status, bounds and verification;
- `solver.log`: the complete HiGHS log;
- the parsed trace;
- the warm-start report and policy.

A run that crashes writes `failure.json` instead.

| Folder | Configuration |
|---|---|
| `stage0/` | E0: diagnosis of the original T1–T4 runs (data for E0) |
| `exactness/` | Exactness validation details |
| `E1/` | F1 (implied integers continuous), cold |
| `E2/` | F2 (+ passenger-flow reformulation), cold |
| `E3/` | F2 + single-scenario-policy warm start |
| `E4/` | F3 (+ bounds, release inequalities) + warm start, parallel recourse |
| `E5/` | E4 + HiGHS `heuristic_high` profile |
| `E3_consensus/` | **Final:** F2 + consensus warm start |
| `ablation/` | Consensus start on F0 (original) and F1 |
| `validation/seed60..64/` | Multi-seed validation, F2 + consensus |
| `validation_F0/seed61..64/` | Multi-seed validation, F0 + consensus (seed 60 is `ablation/E3c_F0_original`) |
| `scalability/S10..S50/` | Scenario-count scalability |
| `scenarios/` | Raw scenario sets for seeds 61–64 with fingerprints |
| `stage3_probe/` | Warm-start probes (single scenario vs subset, recourse time, mean vs median consensus) |

**Superseded outputs.** These are kept rather than overwritten:
- `superseded_raise_only_repair/`: the first batch, with the raise-only first-stage repair. Four runs failed when the rounded plan exceeded hub capacity.
- `superseded_parser_crash/`: two runs whose solve succeeded but whose log parsing crashed afterwards. The parser is fixed, and both runs were redone.

## Code

| File | Purpose |
|---|---|
| `run_full.py` | One experiment per call (see `--help`) |
| `ci_lib.py` | Instance building, scenario fingerprints, helpers |
| `../../src/warm_start.py` | Consensus warm start: wait-and-see, consensus, repair, recourse, assembly, audit |
| `../../src/passenger_recovery.py` | Integral passenger-flow recovery for F2 |
| `stage0_diagnose.py`, `stage_validation.py` | Diagnosis, exactness validation |
| `stage3_*.py` | Warm-start probes |
| `run_batch_final.ps1`, `run_batch_rerun.ps1` | Ablation, multi-seed and scalability batch |
| `run_batch_f0_seeds.ps1` | F0 + consensus on seeds 61–64 |
| `consolidate.py` | Builds the CSVs, figures and manifest |

## Reproduce

Use the project virtual environment, from this folder:

```powershell
python run_full.py --name E1 --relax-implied-integers
```

```powershell
python run_full.py --name E2 --relax-implied-integers --passenger-flow
```

```powershell
python run_full.py --name E3_consensus --relax-implied-integers --passenger-flow --warm-start consensus-mean --ws-subset-time 300 --ws-subset-gap 0.01 --ws-recourse-time 120 --ws-recourse-gap 0.002 --ws-parallel
```

```powershell
powershell -File run_batch_final.ps1
```

```powershell
python consolidate.py
```

Add `--tight-bounds --release-inequalities` for F3. Add
`--solver-profile heuristic_high` for the E5 profile. Use `--seed`,
`--retained` or `--no-reduction` for other instances.

Timings depend on the machine. These were measured on 16 cores (24 logical),
using 16 HiGHS threads and 12 one-thread warm-start worker processes.
