# Operational experiments (final stage)

This folder holds the operational policy evaluation, sensitivity analysis and managerial insights for *Two-Stage Stochastic Optimization of Charging and Service Commitments for Urban Air Mobility*.

- **Policies:** first-stage plans come from the frozen, validated A2-LD.
- **Solver:** all MILPs and LPs are solved with HiGHS through highspy.
- **Scenarios:** there is no scenario reduction. Training uses 100 unreduced scenarios. Evaluation uses 100 screening scenarios (stream 2,000,000 + s) or 500 confirmation scenarios (stream 1,000,000 + s).
- **Seeds:** seed 60 is used for exploration, and seeds 61 and 62 for replication.

## Where to start

| File | What it is |
|---|---|
| `final_operational_report.md` | Results, insights, limitations |
| `manuscript_results.tex` | Results section for the manuscript (uses `tables/*.tex` and `figures/*.pdf`) |
| `experiment_manifest.json` | Every run: seed, stream, overrides, generator, coupling class, configuration, status and bounds (generated) |
| `tables/` | Tables 1–5 and A1 (`.md`, `.tex`, `.pdf`, `.png`), plus per-experiment analysis tables (`E*_analysis.md`, `E1_seed*.md`, `E2_*.md`, `E9_*.md`) |
| `figures/` | Figures 1–8 (`.pdf`, `.png`) |

## Layout

| Folder | Experiment | Contents |
|---|---|---|
| `E1_policy_benchmarks/` | EV, BO, TS-RN, TS-CVaR, WS; VSS, VOP, EVPI | `train/`, `eval/`, `analysis_*.json` |
| `E2_risk_aversion/` | θ, α and ω variations | Same structure |
| `E3_booking_charging/` | Booking share × chargers | Same structure, plus `booking_feasibility_seed60.json` |
| `E4_preparation_ablation/` | x0 = 0, min Σn, b = 0, and the pairwise combinations | Same structure |
| `E5_aircraft_readiness/` | r_EP, fleet cap, fleet cost, charging power | Same structure |
| `E6_dependence/` | U0r, U0m, U1, U2, U3; misspecification under two truths | Same structure |
| `E7_economic_robustness/` | Low- and high-cost profiles; adjustment premiums | Same structure |
| `E8_temporal_resolution/` | 15, 10 and 5 minutes | Same structure |
| `E9_ground_inventory/` | Inventory, hypothetical stands, 70% SoC range check | `inventory_*.json` |
| `scenario_manifests/` | Scenario ids and fingerprints of every evaluation sample | – |
| `configs/base_config.json` | The verified base configuration | – |
| `scripts/` | Code | Listed below |

Each training folder contains `result.json`, `certificate.json` (LB, UB, relative gap, status), `solution.npz` and in-sample reports.

Each evaluation folder contains `meta.json` (fingerprint, ids) and, per plan:
- `summary.json`: bounds, passes and metrics;
- `per_scenario.json.gz`;
- the cached pass files.

## Scripts

| Script | Purpose |
|---|---|
| `specs.py` | Registry of all training, EV and evaluation specs, and the coupling classes |
| `run_opx.py` | `train`, `ev`, `eval` and `queue <file>` (each step runs in its own process; finished steps are skipped) |
| `opx_lib.py`, `analysis_lib.py` | Instance building, CRN generator, training, evaluation passes, metrics, paired statistics |
| `analyze_E1.py`, `analyze_E2.py`, `analyze_E9.py`, `analyze_sens.py` | Analyses (`analyze_sens.py` covers E3–E8) |
| `e3_booking_screen.py` | Structural feasibility screen for E3 |
| `make_tables.py`, `make_figures.py`, `make_manifest.py` | Deliverables |

To rebuild every deliverable from the stored results (no solves):

```powershell
cd results_Yu\operational_experiments\scripts
python analyze_E1.py 60 seed60_confirm500 seed60_ws500
python analyze_E1.py 61 seed61_screen100
python analyze_E1.py 62 seed62_screen100
python analyze_E2.py
python analyze_E9.py 60 seed60_confirm500
python analyze_sens.py
python make_tables.py
python make_figures.py
python make_manifest.py
```

## Conventions

These rules apply to every table and figure.

**Values**
- Optimized fixed-policy values are reported as [LB, UB]. LB is the sum of recourse incumbents. UB is the sum of recourse dual bounds, or the CVaR-dual coordination bound under the risk-adjusted criterion.
- Time-limited solutions are never reported as optimal.
- The sum of WS incumbents is a feasible value, not an upper bound.

**Comparisons**
- A difference A − B lies in [LB_A − UB_B, UB_A − LB_B]. A sign is reported only when this interval excludes 0.
- The paired bootstrap reflects sampling only, and the gap-widened interval is a heuristic.
- Statistical insignificance is not read as practical equivalence.

**Coupling and percentages**
- Paired tests are used only on identical scenarios. Comparisons across CRN or independent scenario sets report the two value intervals only.
- Every percentage states its denominator.

**E9**
- Stand capacities are hypothetical screening values, not documented capacities of a DFW vertiport.
- Excess aircraft are never removed.

## Documented fallbacks

| Run | Fallback |
|---|---|
| All trainings | Recourse budget 120 s and HiGHS `mip_heuristic_effort` 0.3. This affects only the primal heuristics, not the bounds. |
| E4 min Σn | Repair falls back to the n-vector of the time-limited minimum-departures MILP. |
| E2 ω = (4,1) evaluation | Two re-optimization rounds of the 10 largest-residual scenarios with a 300 s budget. The pre-fallback outputs are kept as `*_before_reopt`. |
| E6 confirmation | Risk-neutral criterion only. |
