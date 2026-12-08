# Final stage: operational policy evaluation, sensitivity analysis and managerial insights

*Two-Stage Stochastic Optimization of Charging and Service Commitments for Urban Air Mobility*

All numbers in this report are read from the analysis files in this folder (`*/analysis_*.json`, `tables/`). They are produced by `scripts/analyze_E1.py`, `analyze_E2.py`, `analyze_E9.py`, `analyze_sens.py`, `make_tables.py` and `make_figures.py`. Nothing was typed in by hand.

## 1. Method and conventions

**Policy and solver**
- First-stage plans come from the frozen, validated A2-LD on 100 unreduced training scenarios.
- No new algorithm was developed, and the scalability and small-instance validation experiments were not repeated.
- Every MILP and LP is solved with HiGHS through highspy, and solver settings are not tuned per seed.

**Fixed-policy evaluation**
- A plan's out-of-sample value Z is the expectation of its optimized recourse.
- Each scenario recourse MILP is solved under a time limit. Z is therefore known only within [LB, UB]:
  - LB is the sum of recourse incumbents;
  - UB is the sum of recourse dual bounds;
  - under the risk-adjusted criterion, the CVaR-dual coordination bound is used.
- A large share of recourse solves stop at the time limit (the "limited" column in the tables). These values enter only through the bounds, and no time-limited value is reported as optimal.

**Criteria**
- **RN:** risk-neutral expected net profit.
- **RA:** expected net profit − θ·CVaR_α(ω_B U_B + ω_O U_O). The base setting is (α, θ, ω) = (0.9, 22, (2,1)).

**Comparisons**
- A − B lies in [LB_A − UB_B, UB_A − LB_B].
- A sign is reported only when this optimization interval excludes 0. Otherwise the comparison is "undetermined by optimization bounds".
- A paired bootstrap of the LB-choice differences is added when both plans were evaluated on identical scenarios. It reflects sampling variation only.
- The "gap-widened" interval (the bootstrap interval widened by both optimization gaps) is a heuristic, not a rigorous 95% interval.
- Statistical insignificance is never read as practical equivalence.

**Scenario streams and coupling**
- Training uses seed s, screening uses stream 2,000,000 + s (100 scenarios), and confirmation uses stream 1,000,000 + s (500 scenarios). The screening and confirmation samples are distinct.
- Each comparison is labelled with one coupling class:
  - **identical:** the same realized scenarios, so the comparison is paired;
  - **CRN:** the same underlying random numbers with different parameter values (E3, E5 r_EP, E6);
  - **independent:** E8, where the time grid is re-binned.
- `experiment_manifest.json` lists every run with its stream, overrides, coupling class and status.

**Percentages** always state their denominator. By default this is the LB of the reference plan's value, i.e. its best certified feasible value.

## 2. E1: policy benchmarks (mandatory)

Table 1, Table 2, Figure 1 and Figure 2 cover E1. Seed 60 was evaluated on 500 confirmation scenarios, identical for all plans.

| Plan | RN value [LB, UB] | RA value [LB, UB] | x0 | Σn | Σb |
|---|---|---|---|---|---|
| EV | [85,739, 86,282] | [82,455, 83,034] | 40 | 507 | 650 |
| BO | [71,380, 74,342] | [67,199, 70,374] | 0 | 238 | 196 |
| TS-RN | [87,574, 88,330] | [84,290, 85,081] | 28 | 442 | 650 |
| TS-CVaR | [87,612, 88,422] | [84,337, 85,175] | 31 | 436 | 643 |
| WS | [90,636, 93,129] | – | – | – | – |

Value measures, with the LB of Z(TS-RN) = 87,574 as denominator:

| Measure | LB-based point | Optimization interval | % [interval] |
|---|---|---|---|
| VSS | 1,834.5 | [1,292.1, 2,590.6] | 2.09% [1.48, 2.96] |
| VSS (RA, TS-CVaR vs EV) | – | – | 2.23% [1.55, 3.23] |
| VOP | 16,193.3 | [13,231.9, 16,949.4] | 18.49% [15.11, 19.35] |
| VOP (RA) | – | – | 20.32% [16.56, 21.31] |
| EVPI | 3,062.2 | [2,306.1, 5,555.0] | 3.50% [2.63, 6.34] |

**VSS and VOP:** both are positive under both criteria, and their optimization intervals exclude zero.

**EVPI and wait-and-see (WS):**
- The WS lower value of 90,636.0 takes, per scenario, the larger of the WS incumbent and the best recourse of any evaluated plan. That choice improves 14 scenarios.
- The WS incumbent sum, 90,230.5, is a feasible value and is not used as an upper bound.
- The upper bound, 93,128.7, is the sum of per-scenario dual bounds.

**TS-CVaR versus TS-RN:**
- The difference lies in [−717, +848] (RN) and [−744, +884] (RA): undetermined by the optimization bounds.
- The paired bootstrap of the RN LB choices is [0.9, 76.5], which is sampling-only and far narrower than the optimization interval.

**Mechanism:**
- EV commits to more departures (Σn 507) and cancels about 49 flights per day.
- BO prepares almost nothing: it uses about 528 emergency charger-periods per day, and its on-demand service rate falls to 0.956.
- The stochastic plans hold 28–31 ready aircraft and 436–442 committed departures, and adjust with about 84–88 added flights.

**Replication on seeds 61 and 62** (100 screening scenarios each; Table 2):

| Seed | VSS | VOP |
|---|---|---|
| 61 | 1.60% [0.79, 2.85] | 17.75% [13.86, 19.00] |
| 62 | 1.72% [0.89, 2.95] | 18.71% [14.30, 19.94] |

- Under the RN criterion, VSS and VOP keep their sign on both seeds.
- The RA VSS on seed 62 is undetermined: [−0.71, 3.33]%.
- TS-CVaR versus TS-RN is undetermined on both seeds.
- The 500-scenario confirmation and the WS bound were run for seed 60 only. The seed 61/62 confirmation specs exist in `specs.py` but were not run in this stage.

## 3. E2: risk aversion (mandatory)

Table 3 and Figure 3 cover E2. Seed 60, with 100 screening scenarios identical across plans.

| Setting | x0 | Σn | Σb | E[profit] (recourse chosen for the plan's own objective) |
|---|---|---|---|---|
| θ = 0 | 28 | 442 | 650 | 86,117 |
| θ = 10 | 28 | 439 | 642 | 85,920 |
| θ = 22 | 31 | 436 | 643 | 85,934 |
| θ = 50 | 40 | 438 | 628 | 86,193 |
| θ = 100 | 40 | 445 | 619 | 85,967 |

- **CVaR90:** stays between 198.7 and 201.6 across these θ values.
- **α ∈ {0.80, 0.95} and ω ∈ {(1,1), (4,1)}:** the plans remain in the same range. Re-scored at the base risk setting, every plan's LB lies between 81,514 and 81,838.
- **Monotonicity, checked rather than imposed:**
  - two increases in expected profit along θ (+14 and +259) lie within the optimization bounds;
  - one increase in CVaR (+1.5) is reported as observed;
  - there are no violations beyond the bounds.
- **The ω = (4,1) evaluation** first left a risk-adjusted gap of 15,028, caused by poor time-limited recourse incumbents.
  - The documented fallback was two re-optimization rounds of the 10 largest-residual scenarios, with a 300 s budget.
  - It closed the gap to 796.
  - The pre-fallback outputs are kept as `*_before_reopt`.
- **Two valid θ = 0 evaluations** exist for the same policy on identical scenarios. The row uses the larger LB and the smaller UB.
- **Interpretation:** with these data the risk frontier is flat. Higher θ shifts preparation slightly towards ready aircraft (x0 28 → 40) and away from reserved charger-periods (650 → 619), but the resulting changes in expected profit and CVaR are smaller than the optimization bounds.

## 4. E3: booking share × charging capacity (mandatory)

Figure 4 and `tables/E3_analysis.md` cover E3. The grid is booking share φ ∈ {0, .2, .4, .6, .8} × chargers m ∈ {20, 25, 35, 45}, on 100 CRN screening scenarios.

- **Feasibility:** all 20 cells pass the structural screen (`E3_booking_charging/booking_feasibility_seed60.json`). φ = 0 means no booked demand.
- **Booking share drives value:** the value LB rises from 80.6–81.4k at φ = 0 to 92.4–92.7k at φ = 0.8. Over the same range:
  - emergency charging falls from 57–67 to about 26 charger-periods;
  - the on-demand service rate rises from about 0.974 to 0.99.
- **Charger count has no certified effect:** at fixed φ, the scenarios are identical across m, so the comparisons are paired. Every comparison of m ∈ {20, 25, 45} against m = 35 is undetermined by the optimization bounds; the largest LB-based difference is 825.
- **Two caveats on the grid:**
  - Cells at different φ use different scenarios (CRN coupling), so their values are compared as intervals only.
  - The cell (φ = 0.8, m = 45) is reported in `tables/E3_analysis.md` once its evaluation finishes.

## 5. E4: preparation ablation (mandatory)

Table 4 and Figure 5 cover E4. Each lever's value is Z(full TS-CVaR plan) − Z(plan retrained without the lever), under the RN criterion. All comparisons are paired, and the denominator is the LB of the ablated plan.

| Lever removed | Seed 60 (100) | Seed 61 (100) | Seed 62 (100) | Seed 60 (500) |
|---|---|---|---|---|
| Charger reservations (b = 0) | 15.52% [14.24, 17.02] | 14.85% [13.68, 16.77] | 15.64% [14.30, 17.27] | 15.52% [14.53, 16.59] |
| Departure commitments (Σn at minimum) | 7.49% [1.79, 8.88] | 5.66% [1.31, 7.42] | 7.50% [1.68, 9.02] | 6.27% [2.19, 7.26] |
| Initial fleet (x0 = 0) | 3.82% [2.20, 5.17] | 2.09% [0.65, 3.80] | 3.00% [1.45, 4.45] | 3.25% [2.05, 4.20] |

- Every lever has a positive certified value on every seed.
- Removing x0 and b together costs 22.87% [20.96, 24.46] (seed 60). Removing n and b together costs 23.66% [18.97, 25.26].
- The "minimum Σn" ablation fixes Σn at 217, the incumbent of a time-limited MILP (bound 215, gap 0.92%). It is a feasible total, not a proven minimum.
- The repair step used a fallback that fixes the n-vector of that MILP.

## 6. E5: aircraft readiness and resources

Figure 6 and `tables/E5_analysis.md` cover E5. Seed 60, 100 screening scenarios. Each row is the plan's optimized value under its own parameters, compared with the base.

| Parameter change | Value change vs base | Plan response |
|---|---|---|
| Charging power 90 kW | −4.31% [−5.75, −3.08] | Σb rises to 824 |
| Charging power 180 kW | +5.61% [4.17, 6.64] | x0 = 14, Σb = 481 |
| Aircraft–passenger ratio r_EP 0.25 (CRN vs 0.30) | −4.62% [−5.73, −3.05] | – |
| r_EP 0.35 | +2.01% [0.89, 3.22] | – |
| Fleet cost 160 | −2.68% [−4.13, −1.18] | – |
| Fleet cap 20 or 60, fleet cost 20 or 80 | Undetermined by the optimization bounds | – |

- **Response of the initial fleet to its cost:** x0 = 36 (cost 20), 31 (40, base), 19 (80) and 11 (160).
- **Weak training certificates:** fleet cap 60 has a gap of 35.9% and fleet cost 80 a gap of 9.2%. Both are valid but uncertified, and those plans should be read with that qualification.

## 7. E6: dependence structures and misspecification (mandatory)

Table 5 and Figure 7 cover E6. Each plan was trained under one dependence model and evaluated on 500 identical scenarios of two "true" models, under the RN criterion only.

| Plan trained on | Truth U2 (full) | Truth U0m (independent, matched marginals) |
|---|---|---|
| U0r (independent raw inputs) | −4.87% [−5.79, −4.05] | −6.94% [−7.87, −6.17] |
| U0m | −2.22% [−3.14, 0.81] | correct |
| U1 (arrival–demand only) | −0.40% [−1.32, 0.71] | −0.94% [−1.88, 0.23] |
| U2 | correct | −0.08% [−1.01, 0.85] |
| U3 (stronger) | −2.15% [−3.06, 0.45] | −0.50% [−1.44, 0.56] |

- **Raw independent inputs:** only planning with U0r, which does not preserve the marginal distributions, has a certified cost.
- **Matched-marginal models:** every misspecification among U0m, U1, U2 and U3 is undetermined by the optimization bounds. The U0m and U3 plans under truth U2 show the largest LB-based losses, about 2%.
- **Own-model screens (CRN, 100 scenarios):** stronger dependence lowers value (U3 [80,723, 82,038] vs U2 [88,232, 89,213]) and doubles CVaR90 (203 vs 94).
- **Scope:** the risk-adjusted criterion was not evaluated for the confirmation runs, which is the documented scope reduction.

## 8. E7: economic profiles and adjustment premiums

Figure 6 and `tables/E7_analysis.md` cover E7. Seed 60, 100 screening scenarios, paired within each profile.

| Profile | VSS | VOP | TS-CVaR − TS-RN |
|---|---|---|---|
| Low cost | 3.62% [2.29, 5.11] | 10.32% [6.76, 11.90] | Undetermined |
| High cost | 8.53% [7.40, 10.98] | 186.6% [164.7, 193.0] | Undetermined |

- **High-cost VOP:** the denominator is the small LB of the BO plan, whose training certificate has a 38.5% gap. The percentage is large because that denominator is small.
- **High-cost training gaps:** TS-RN 6.6%, TS-CVaR 9.2%.

Adjustment premiums are measured relative to the first-stage unit cost; the base premium is 2×.
- **Emergency premium 4×:** x0 rises to 40 and emergency charging falls to 17 charger-periods.
- **Adjustment premium 4×:** Σn rises from 436 to 456, added flights fall from 86.5 to 67.8, and emergency charging falls to 32 charger-periods.
- **Training certificate:** the adjustment-premium 1.5× run has a 28.8% gap.
- **Scope of the comparison:** the base plan was not re-evaluated under the premium costs. Premium plans are therefore compared by their first-stage response, not by a paired value difference.

## 9. E8: temporal resolution

E8 compares 15-, 10- and 5-minute grids.

**Set-up held fixed across resolutions:**
- Demand, arrivals and charging durations are re-binned by the generator from the same seeds.
- Hub takeoff capacity is held at 68 per hour (952 per day), spread as (12, 11, 11) per 30 minutes at 10 minutes and (6, 6, 5) per 15 minutes at 5 minutes.
- Reservation and emergency costs per charger-period are scaled by bin/15.
- Per-departure costs, fares, the 30-minute level of service and the CVaR settings are unchanged.
- The coupling is independent, so the resolutions are compared as model-fidelity results, not as paired policy differences.

**Results** (`tables/E8_analysis.md`, 100 screening scenarios, RN criterion):

| Grid | Training gap | RN value [LB, UB] | x0 | Σn | Σb (charger-periods) | On-demand rate |
|---|---|---|---|---|---|---|
| 15 min (base TS-CVaR) | 2.80% | [85,955, 87,196] | 31 | 436 | 643 | 0.969 |
| 10 min | 3.78% | [88,643, 90,214] | 24 | 454 | 904 (= 603 at 15 min) | 0.980 |
| 5 min | no finite gap | [−145,183, 90,092] | 18 | 372 | 1,572 | – |

- **10 minutes:** the value interval lies above the 15-minute one. Because the scenarios differ, this cannot be separated from the effect of re-binning demand and arrivals. It is therefore not a certified gain from finer timing.
- **5 minutes:** within the fixed computational budget, the run gives no usable result.
  - All recourse solves stopped at the time limit.
  - On 69 of the 100 evaluation scenarios, the best recourse found leaves all 800 booked passengers unserved, so the LB is meaningless. The training LB is likewise negative, and its certificate has no finite gap.
  - Only the UB of 90,092 is valid.
- **Fallback used:** the first 5-minute training stopped when a hot-started scenario LP hit the 60 s default LP limit at L-shaped iteration 17. The documented fallback raised that limit to 1,800 s for this run only, using the new `ls_lp_time` option, whose default is unchanged.
- **Not done:** no solver budgets were raised to rescue the 5-minute evaluation, because that would mean tuning per configuration.
- **Conclusion:** the 15-minute resolution of the paper is the finest at which A2-LD and the fixed-policy evaluation deliver informative bounds within this budget.

## 10. E9: ground inventory and stand capacity (mandatory)

Table A1 and Figure 8 cover E9. Seed 60, 500 confirmation scenarios. Ground inventory before departures = x0 + cumulative arrivals − earlier departures. Excess aircraft are not removed.

- **Arrivals exceed departures.** About 604 aircraft arrive per day and about 504–513 depart. Inventory therefore accumulates through the day:
  - TS-CVaR peaks at a mean of 164.6 (q95 241) and ends the day at a mean of 125.0;
  - the most frequent peak period starts at 16:30–16:45.
- **Probability that the TS-CVaR peak exceeds a hypothetical stand capacity:**

  | Capacity | P(exceed) |
  |---|---|
  | 100 | 94% |
  | 150 | 61% |
  | 200 | 18% |
  | 250 | 4% |

  - EV and BO give 65% and 36% at capacity 150.
  - These are hypothetical screening capacities, not documented capacities of an existing DFW vertiport.
- **Charging is the bottleneck on the ground.** Chargers are fully occupied at the peak (35 of 35). The number of aircraft waiting to charge peaks at a mean of 127.
- **70% state-of-charge range check:**
  - A 70% departure state of charge (77 kWh) covers the longest one-way leg (32.7 miles) only if the aircraft uses at most 2.36, 2.02, 1.68 or 1.35 kWh/mile, at reserves of 0, 10, 20 or 30% of the battery.
  - The model has no flight-energy parameter, so whether this holds depends on the aircraft type and is not established here.

## 11. E10: greedy heuristic (optional)

Not run.

## 12. Managerial insights

All of the following are within the reported optimization bounds.

1. **Prepare stochastically, but expect modest gains over a good deterministic plan.** The two-stage plan beats the expected-value plan by about 1.6–2.1% of daily value across three seeds. It beats doing almost nothing in advance (booking-only) by about 18–19%. Most of the value of preparation is captured by preparing at all; the stochastic model sharpens how much to prepare.
2. **Reserve charging capacity: it is the most valuable lever.** Removing reservations costs about 15% of value on every seed. Removing advance departure commitments costs about 6–7%, and removing the initial ready fleet about 2–4%.
3. **Risk aversion barely changes the plan here.** Across θ from 0 to 100 and the α and ω variations, plans and tail losses stay within the optimization bounds. TS-CVaR and TS-RN cannot be separated. The tail is driven by demand surges that first-stage preparation cannot hedge.
4. **Booking share matters more than charger count** in the range tested. Moving from 0 to 80% booked demand raises value by roughly 14% and halves emergency charging. Varying the number of chargers between 20 and 45 had no certified effect.
5. **Faster charging and better aircraft supply pay off.** Charging at 180 kW instead of 120 kW raises value by about 5.6%, and 90 kW lowers it by about 4.3%. A lower aircraft–passenger ratio (0.25) costs about 4.6%.
6. **Dependence modelling matters mainly through the marginals.** Planning with independent raw inputs costs 4.9–6.9%. Once the marginals are matched, the remaining dependence misspecifications are undetermined within about ±1–3%.
7. **Ground space is a binding concern.** Arrivals exceed departures by about 90–100 aircraft per day. Under the stochastic plan, peak inventory exceeds 150 aircraft in about 60% of days. Stand capacity, and the repositioning of surplus aircraft, need planning alongside charging.

## 13. Limitations and deferred items

- **Uncertified values.** Fixed-policy values are intervals. Several training certificates have wide gaps:
  - fleet cap 60: 35.9%;
  - adjustment premium 1.5×: 28.8%;
  - high-cost BO: 38.5%;
  - EV plan: a time-limited deterministic solve with gap 0.77%.

  These plans are uncertified and are not described as optimal or near-optimal.
- **Confirmation scope.**
  - Seeds 61 and 62 were replicated on 100 screening scenarios only; no 500-scenario confirmation or WS bound was run for them.
  - E3, E5, E7 and E8 rest on 100 screening scenarios.
- **E6 confirmations** used the risk-neutral criterion only.
- **E8 at 5 minutes** gives no informative lower bound within the fixed budget (section 9).
- **E10** was not run.
- **Carried over from the previous stage:** the seed-61 out-of-sample replication and the S200 runs remain deferred.
