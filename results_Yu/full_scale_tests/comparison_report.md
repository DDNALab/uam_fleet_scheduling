# Full-scale scalability tests: comparison report

Aggregated two-stage CVaR model, full DFW preset (56 periods, 9 destinations,
2,000 expected passengers, 600 expected incoming aircraft), HiGHS 1.16.0,
16 threads, 5 % relative gap, 3,600 s limit. Machine: i9-12900K, 63.7 GB RAM,
Windows 11. Setup, reproduction commands and implementation changes are
in [README.md](README.md). Every number below is taken from the files in
`T1/`–`T4/` and from [comparison_summary.csv](comparison_summary.csv).

## Summary

| | T1 | T2 | T3 | T4 |
|---|---:|---:|---:|---:|
| Raw → optimization scenarios (seed) | 30 → 4 (60) | 30 → 4 (61) | 50 → 10 (60) | 50, unreduced (60) |
| Termination | **gap target met** | **gap target met** | time limit, poor incumbent | time limit, **no incumbent** |
| Incumbent (risk-adjusted profit, $) | 84,584.00 | 83,925.27 | −207,690.86 | — |
| Best bound ($) | 88,680.87 | 86,368.42 | 83,485.36 | 82,958.59 |
| Final relative gap | 4.84 % | 2.91 % | 140.2 % | — |
| HiGHS run time (s) | 1,151.9 | 1,576.9 | 3,600.1 | 3,600.9 |
| Exported solution feasible | yes | yes | yes | n/a |

Only the 4-scenario models reach the 5% gap within the hour. With 10 scenarios HiGHS finds just one very poor solution. With 50 scenarios it finds none: it spends the whole hour at the root node.

---

## 1. Computational performance (section 7)

| Metric | T1 | T2 | T3 | T4 |
|---|---:|---:|---:|---:|
| Variables (before presolve) | 74,672 | 80,152 | 209,433 | 1,086,386 |
| Integer variables | 18,269 | 18,313 | 45,034 | 224,473 |
| Binary variables (declared) | 0 | 0 | 0 | 0 |
| Continuous variables | 56,403 | 61,839 | 164,399 | 861,913 |
| Constraints (before presolve) | 13,221 | 13,322 | 32,462 | 161,115 |
| Nonzeros (before presolve) | 167,923 | 178,875 | 465,682 | 2,407,910 |
| After presolve: rows / cols / nonzeros | 12,676 / 74,369 / 166,159 | 12,786 / 79,855 / 177,126 | 31,067 / 208,648 / 461,672 | 154,170 / 1,082,518 / 2,387,795 |
| After presolve: binary / general integer / implied integer | 4,107 / 13,917 / 403 | 3,886 / 14,188 / 403 | 10,059 / 34,364 / 969 | 49,834 / 171,599 / 4,845 |
| Demand + booking screen (s) | 1.05 | 3.07 | 3.02 | 0.27 ¹ |
| Scenario generation (s) | 0.07 | 0.09 | 0.16 | 0 (reused) ¹ |
| Scenario reduction (s) | 0.009 | 0.010 | 0.015 | 0 (none) |
| Model construction, PuLP (s) | 1.14 | 1.22 | 3.15 | 16.18 |
| PuLP → HiGHS transfer (s) | 0.48 | 0.52 | 1.32 | 7.45 |
| HiGHS presolve (s) | 3.27 | 8.29 | 3.34 | 5.06 |
| Time to first incumbent (s) | 35.8 | 28.2 | 168.3 | none |
| HiGHS run time (s) | 1,151.9 | 1,576.9 | 3,600.1 | 3,600.9 |
| Total wall time (s) | 1,155.2 | 1,582.7 | 3,609.3 | 3,630.7 |
| Peak working set (MB) | 5,325 | 7,373 | 1,466 | 4,924 |
| Peak private bytes (MB) | 8,414 | 11,043 | 2,601 | 6,452 |
| Branch-and-bound nodes | 2,256 | 9,311 | 3 | 0 |
| LP iterations | 2,050,365 | 4,958,778 | 2,393,869 | 1,175,389 |
| HiGHS model status | kOptimal ² | kOptimal ² | kTimeLimit | kTimeLimit |

¹ T4 reuses T3's raw scenarios from disk, so it has no generation step. Its demand step is shorter because the booking-feasibility screen is not repeated.
² HiGHS reports `kOptimal` when the relative-gap tolerance is met. The real gaps are 4.84% and 2.91%.

All integer variables are general integers in the model as built. HiGHS presolve identifies a subset of them as binary.

**Incumbent and bound over time.** Parsed from `solver.log`; see `fig3` and `fig4`.

| | Root bound after cuts | First incumbent | Good incumbent found | Source of the good incumbent |
|---|---|---|---|---|
| T1 | 88,990 | −211,974 at 35.8 s | 84,584 at 1,151.7 s (node 2,256) | sub-MIP (`L`) |
| T2 | 86,458 | −179,328 at 28.2 s | 81,905 at 643.2 s, then 83,925 at 1,576.6 s | sub-MIP (`L`) |
| T3 | 84,612 (16 s) → 83,485 (1,774 s) | −207,691 at 168.3 s | none | — |
| T4 | 83,690 at 613 s → 82,959 at 3,346 s | none | none | — |

**Construction vs. optimization.** Building the model in PuLP and passing it to HiGHS takes 1.6 s (T1), 1.7 s (T2), 4.5 s (T3) and 23.6 s (T4). That is under 1% of the wall time in every run. The time goes to the HiGHS solve.

---

## 2. Scenario diagnostics (section 8)

Retained statistics are weighted by the reassigned probabilities. N_eff = 1/Σp². The full per-scenario tables, probabilities and assignments are in each experiment's `scenario_diagnostics.json`.

### Probabilities and assignment

| | Retained (prob.) | Max p | N_eff | Raw N_eff |
|---|---|---:|---:|---:|
| T1 | S3 tail 0.067 · **S14 0.433** · S27 tail 0.033 · **S29 0.467** | 0.467 | 2.43 | 30 |
| T2 | S12 tail 0.033 · S14 tail 0.067 · S25 0.133 · **S27 0.767** | 0.767 | 1.64 | 30 |
| T3 | S3 t 0.06 · S21 0.08 · S26 0.04 · S27 t 0.02 · **S29 0.26** · S32 0.20 · S40 0.12 · S41 t 0.02 · S44 0.04 · S49 0.16 | 0.26 | 6.19 | 50 |
| T4 | all 50 at 0.02 | 0.02 | 50 | 50 |

For comparison, the pilot's retained set (0.033 / 0.067 / 0.633 / 0.267) has N_eff = 2.09.

The table below lists which raw scenarios each representative absorbs (from `Scenario.represents`). The demand rank in brackets is out of 30 raw scenarios, 1 = lowest total demand.

- **T1**
  - S3 [rank 5] ← {2, 3}
  - S14 [7] ← {4, 5, 8, 9, 13, 14, 15, 18, 19, 21, 22, 25, 28}
  - S27 [1] ← {27}
  - S29 [16] ← {0, 1, 6, 7, 10, 11, 12, 16, 17, 20, 23, 24, 26, 29}
- **T2**
  - S12 [7] ← {12}
  - S14 [10] ← {6, 14}
  - S25 [12] ← {5, 24, 25, 28}
  - S27 [**1**] ← 23 scenarios, including the two highest-demand ones (2 and 8)
- **T3**: listed in `T3/scenario_diagnostics.json`. The highest-demand raw scenario, S26 at 2,425 passengers, was kept as a central representative with p = 0.04.

### Raw vs. retained distribution

The table gives mean ± standard deviation. Δmean is the change in the retained mean; "sd ratio" is the retained standard deviation divided by the raw one.

| Statistic | T1 raw | T1 retained | T2 raw | T2 retained | T3 raw | T3 retained |
|---|---|---|---|---|---|---|
| Total demand | 2,014.6 ± 195.7 | 1,918.6 ± 101.1 (Δmean −4.8 %, sd ratio 0.52) | 2,014.3 ± 138.0 | 1,838.8 ± 56.7 (−8.7 %, 0.41) | 1,987.5 ± 178.7 | 1,930.8 ± 151.9 (−2.9 %, 0.85) |
| On-demand passengers | 1,214.6 ± 195.7 | 1,118.6 ± 101.1 (−7.9 %) | 1,214.3 ± 138.0 | 1,038.8 ± 56.7 (−14.5 %) | 1,187.5 ± 178.7 | 1,130.8 ± 151.9 (−4.8 %) |
| Incoming aircraft | 599.8 ± 87.1 | 529.1 ± 23.4 (−11.8 %, 0.27) | 595.9 ± 64.3 | 521.1 ± 30.7 (−12.6 %, 0.48) | 589.6 ± 82.6 | 555.3 ± 64.7 (−5.8 %, 0.78) |
| Charging workload (unit-periods) | 918.4 ± 166.9 | 793.2 ± 53.4 (−13.6 %, 0.32) | 916.5 ± 120.9 | 775.2 ± 55.4 (−15.4 %, 0.46) | 900.0 ± 154.9 | 838.4 ± 123.2 (−6.8 %, 0.80) |
| Charging energy (kWh) | 18,416 | 15,890 | 18,294 | 15,392 | 18,033 | 16,760 |
| Peak-period demand | 113.5 ± 29.2 | 102.2 ± 3.5 (−10.0 %, 0.12) | 104.9 ± 13.1 | 87.0 ± 11.8 (−17.1 %, 0.90) | 109.4 ± 26.1 | 107.2 ± 16.2 (−2.0 %, 0.62) |
| Peak-period arrivals | 34.9 ± 11.2 | 27.4 ± 5.0 (−21.5 %) | 33.9 ± 8.3 | 26.3 ± 4.6 (−22.4 %) | 34.1 ± 9.4 | 31.3 ± 9.0 (−8.2 %) |
| Arrival SoC (mean / sd / min / max, %) | 42.1 / 6.95 / 20.0 / 59.9 | 42.7 / 7.12 / 20.3 / 59.9 | 42.1 / 6.73 / 20.0 / 60.0 | 43.1 / 6.96 / 20.0 / 59.9 | 42.2 / 6.86 / 20.0 / 59.9 | 42.6 / 6.67 / 20.9 / 59.8 |
| Charging duration 1 / 2 periods | 46.9 / 53.1 % | 50.1 / 49.9 % | 46.2 / 53.8 % | 51.2 / 48.8 % | 47.3 / 52.7 % | 49.0 / 51.0 % |
| corr(demand, aircraft) | 0.935 | 0.980 | 0.897 | 0.807 | 0.935 | 0.905 |
| corr(demand, charging workload) | 0.964 | 0.994 | 0.934 | 0.851 | 0.961 | 0.938 |

T4 optimizes over the raw distribution itself, so its retained and raw statistics are identical.

---

## 3. Operational results (section 9)

This section covers T1, T2 and T3. T4 has no incumbent.

**T3's incumbent is the only solution HiGHS found: a central-rounding point at a 140% gap.** Its operational numbers are reported for completeness. They describe that point, not a near-optimal plan.

### First stage

| | T1 | T2 | T3 (poor incumbent) |
|---|---:|---:|---:|
| Initial ready fleet x₀ (cap 40) | 40 | 40 | 40 |
| Planned departures | 445 | 462 | 947 |
| Reserved charger unit-periods | 615 | 572 | 630 |
| Fleet cost / reservation cost / preparation cost ($) | 1,600 / 12,300 / 8,900 | 1,600 / 11,440 / 9,240 | 1,600 / 12,600 / 18,940 |
| First-stage total ($) | 22,800 | 22,280 | 33,140 |

- **Planned departures in T1 and T2**
  - They follow the demand profile: a morning bank from 07:00 to 09:30 and an evening bank from 14:30 to 17:30, near the 17-per-period cap, with very few in between.
  - Dallas Love Field gets the most (117 in T1, 126 in T2). Denton gets the fewest (24 and 26).
- **Planned departures in T3**: 17 in nearly every period, spread almost evenly across the destinations.
- The full breakdowns by destination and period, and the reservations by period, are in `operational_results.json → first_stage` and `solution_dump/{planned_departures,reserved_capacity}.csv`.

### Expected second-stage outcomes

| | T1 | T2 | T3 (poor incumbent) |
|---|---:|---:|---:|
| Realized departures | 499.3 | 472.1 | 520.4 |
| Added / cancelled departures | 59.6 / 5.3 | 17.6 / 7.5 | 205.2 / 631.7 |
| Charged incoming aircraft / incoming | 459.3 / 529.1 | 432.1 / 521.1 | 480.4 / 555.3 |
| Initially ready aircraft used | 40.0 | 40.0 | 40.0 |
| Emergency charging (unit-periods) | 46.3 | 28.5 | 654.7 |
| Booked service rate | 99.82 % | 100.00 % | 50.74 % |
| On-demand service rate | 98.72 % | 99.47 % | 46.78 % |
| Total service rate | 99.18 % | 99.70 % | 48.42 % |
| Unserved booked / on-demand | 1.43 / 14.37 | 0.00 / 5.53 | 394.1 / 601.8 |
| Load factor | 0.952 | 0.971 | 0.449 |
| Revenue ($) | 144,965.96 | 138,135.16 | 71,519.34 |
| Charging / flight / emergency ($) | 2,225.46 / 28,860.83 / 1,853.33 | 2,033.62 / 26,946.94 / 1,141.33 | 2,559.90 / 31,027.30 / 26,187.20 |
| Added / cancelled penalties ($) | 2,384.00 / 210.67 | 704.00 / 301.33 | 8,207.20 / 25,269.60 |
| Unserved booked / on-demand penalties ($) | 215.00 / 1,436.67 | 0.00 / 553.33 | 59,109.00 / 60,182.00 |
| Expected second-stage profit ($) | 107,780.00 | 106,454.60 | −141,022.86 |
| VaR₀.₉ / CVaR₀.₉ (weighted unserved) | 18.0 / 18.0 | 10.0 / 11.33 | 1,462 / 1,524 |
| CVaR penalty (λ = 22) ($) | 396.00 | 249.33 | 33,528.00 |
| **Risk-adjusted objective ($)** | **84,584.00** | **83,925.27** | **−207,690.86** |

The risk-adjusted objective is expected profit minus the first-stage total minus the CVaR penalty. For T1: 107,780.00 − 22,800 − 396 = 84,584.00.

The CVaR loss is 2 × unserved booked + 1 × unserved on-demand.

### Resource utilization (expected over scenarios, 56 periods)

| | T1 | T2 | T3 (poor incumbent) |
|---|---:|---:|---:|
| Physical charger utilization: average / maximum | 0.335 / 1.00 | 0.306 / 1.00 | 0.365 / 0.80 |
| Periods with binding physical charger capacity | 5.2 (9.3 %) | 3.3 (5.9 %) | 0 |
| Reserved capacity actually occupied | 99.4 % | 100.0 % | 89.6 % |
| Occupancy above reservation (emergency, unit-periods) | 46.3 | 28.5 | 150.1 ³ |
| Departure utilization: average / maximum | 0.525 / 1.00 | 0.496 / 1.00 | 0.547 / 1.00 |
| Periods with binding departure capacity | 15.2 (27.1 %) | 8.4 (15.1 %) | 5.7 (10.2 %) |
| Aircraft supply utilization: (x₀ + charged) / (x₀ + incoming) | 0.877 | 0.842 | 0.879 |
| Peak implied on-ground inventory: expected / maximum over scenarios | 96.6 / 104 | 98.6 / 163 | 194.9 / 325 |

Physical utilization is occupied chargers out of 35. Reserved-capacity utilization is occupied chargers out of the first-stage reservation in each period.

³ For T3 the emergency variable (654.7) is much larger than physical occupancy above the reservation (150.1). The incumbent buys emergency capacity it does not use, which is another sign that this point is far from optimal.

Implied inventory is I_ts = x₀ + cumulative arrivals − cumulative realized departures. It assumes undispatched aircraft stay at the hub and is a diagnostic, not a model constraint.

### Feasibility verification and objective reconciliation

`feasibility_verification.json` checks the exported T1–T3 solutions in two ways.

1. **Against the model.** Every row of the model is checked (13,221, 13,322 and 32,462 rows), along with every variable bound and integrality:
   - 0 row violations and 0 bound violations;
   - maximum integrality deviation 2e−13.
2. **Independently from the data**, with 0 violations in each of these checks:
   - passenger balance
   - seat capacity
   - physical charging capacity
   - departure capacity
   - cumulative aircraft availability
   - valid charging starts
   - first-stage booking protection
   - planned-to-realized link

The objective rebuilt from the cost components matches PuLP and HiGHS to within 6e−9 in all three runs.

---

## 4. Answers to the scalability questions (section 10)

**1. Can the full-scale model with four representative scenarios reach 5% within one hour?**
Yes, for both seeds tested:
- T1 reached 4.84% at 1,152 s.
- T2 reached 2.91% at 1,577 s.

The good incumbent arrived late in both runs: at 1,152 s in T1, and at 643 s in T2, where it was 5.49%. Before that the only incumbent was a very poor solution (about −2×10⁵). The bound, by contrast, was within 0.4% of its final value after root cuts. So the bottleneck is finding good feasible solutions, not proving the bound.

**2. Sensitivity to the seed (T1 vs. T2).**
With only two seeds this is preliminary.
- Same model size: within 7% on variables and 1% on constraints.
- HiGHS run time differs by 37% (1,152 s vs. 1,577 s).
- Node count differs by 4× (2,256 vs. 9,311).
- Peak memory differs by 31% (8.4 vs. 11.0 GB private).

The time to a good incumbent depends on when a sub-MIP happens to succeed, and that varies with the seed. Two seeds cannot show how often a run would miss the hour.

**3. Growth from 10 to 50 optimization scenarios (T3 → T4).**

| | T3 | T4 | Factor |
|---|---:|---:|---:|
| Variables | 209,433 | 1,086,386 | 5.19× |
| Integer variables | 45,034 | 224,473 | 4.98× |
| Constraints | 32,462 | 161,115 | 4.96× |
| Nonzeros | 465,682 | 2,407,910 | 5.17× |
| Construction + transfer time | 4.5 s | 23.6 s | 5.3× |
| Peak private memory | 2.6 GB | 6.5 GB | 2.5× |
| Root LP | about 16 s | about 600 s | — |
| Outcome | 3 nodes, poor incumbent | 0 nodes, no incumbent | — |

- **Size and construction time** grow roughly in proportion to the scenario count, at about 21,000 variables per scenario. The count varies with how many aircraft a scenario contains.
- **Memory** grows less than proportionally. It is not a limit on a 64 GB machine: the largest peak in any run was 11.0 GB, in T2, driven by its 9,311-node search tree.
- **Solver behavior** degrades much faster than size. The T4 root LP alone took about 600 s, against about 16 s for T3, and the rest of the hour was spent on root cut rounds (634,912 separation LP iterations, 0 heuristic iterations).

Solver performance does not follow model size linearly, and these points should not be used to extrapolate run times.

**4. Can the unreduced 50-scenario problem reach 5% within one hour?**
No. T4 ended at the time limit with no feasible solution and no branch-and-bound nodes. Its upper bound is 82,958.59. That bound is valid for T4's own problem and cannot be compared with T3's objective as a measure of decision quality.

**5. Is scenario reduction computationally necessary here?**
Yes, under the current formulation, HiGHS 1.16 with default heuristics, this machine and a one-hour budget:
- 50 unreduced scenarios produce no solution.
- Even 10 reduced scenarios produce only an unusable incumbent.
- Only 4 scenarios reliably reach the 5% target.

This finding is about whether the model can be solved. It says nothing about whether 4 scenarios give good decisions out of sample.

**6. Does probability concentration persist?**
Yes, at 4 representatives:
- T1: maximum probability 0.467, N_eff 2.43.
- T2: maximum probability 0.767, N_eff 1.64.
- The pilot was 0.633 and 2.09.

At 10 representatives (T3) it is milder: 0.26 and N_eff 6.19. Concentration alone is not evidence of poor reduction (see question 7).

**7. Does reduction distort important statistical characteristics?**
Yes, substantially at 4 representatives and moderately at 10.
- The retained distributions understate:
  - mean demand by 4.8% (T1) and 8.7% (T2);
  - incoming aircraft by 12%;
  - charging workload by 14–15%;
  - peak-period arrivals by 22%.
- Standard deviations shrink to 0.27–0.52 of the raw values. In T1 the peak-period demand standard deviation falls to 0.12 of the raw value.
- At 10 representatives (T3) the shifts are −3% to −8% and the standard-deviation ratios 0.62–0.97.
- Arrival SoC, the charging-duration mix and the demand–aircraft correlation are preserved reasonably well.

**Probable cause.** The tail stratum is selected by the proxy score ψ = load − 4·arrivals + 0.05·workload:
- Arrivals rise with demand (correlation 0.90–0.94) at about 1.2 seats per passenger, so the highest-ψ scenarios are the low-volume ones.
- In practice the tail representatives are the lowest-demand raw scenarios: T1's S27 is rank 1 of 30, and T2's tail representatives are ranks 7 and 10.
- The highest-demand scenarios are merged into central representatives.

The realized CVaR losses support this. In T1 the two "tail" representatives have the smallest losses (13 and 16) and the central ones the largest (17 and 18). (Preliminary, see unresolved issue A.)

**8. Main operational bottleneck.**
Preliminary, from T1 and T2 only.
- **Departure throughput** binds most often:
  - 15.2 of 56 periods (27%) in T1 and 8.4 (15%) in T2;
  - concentrated at 07:00–09:30 and 14:30–17:30 (fig6).
- **Physical chargers** reach 35 in 3–5 periods: around 08:00 and 15:00–16:00.
- **Aircraft are not scarce** overall:
  - 13–17% of incoming aircraft are never charged;
  - the full initial fleet of 40 is always used;
  - implied on-ground inventory peaks at about 100 aircraft.

Unserved demand is small: 16 passengers in T1 and 6 in T2, out of about 1,900. The binding resources are therefore the peak-hour departure slots, with charging as the secondary limit at the same peaks. These results come from retained sets that understate demand and aircraft volume (question 7), so bottlenecks under the raw distribution may be more severe.

**9. Implementation issues from pilot to full scale.**
Yes. All are fixed and listed in [README.md](README.md#implementation-changes-made-for-these-tests). The most serious ones would have produced wrong results silently:
- The spatial demand pipeline ignored the preset. It kept 12 periods and 3 destinations, and the 6 new destinations would have had no fares.
- Expected incoming aircraft stayed at 27 instead of 600.
- HiGHS never wrote its log file.
- Setting a thread count made HiGHS refuse to solve, which PuLP reported as "NoSolution".

The remaining issues are listed under "Unresolved issues" below.

**10. Is it worth testing 100 unreduced scenarios next?**
Not with the current setup. At 50 scenarios HiGHS could not finish the root node or find any feasible solution in an hour. A 100-scenario model would be about twice the size again, around 2.2 million variables, and there is no basis for expecting better solver behavior. It would very likely end the same way and teach nothing new.

The next steps below should come first. A 100-scenario run is worth doing only once 50 scenarios can be solved to a known gap.

---

## 5. Verified findings

- **Configuration.** The full preset reaches every module: 42 out of 42 pre-run checks pass (`verification.md`). The pilot instance is unchanged.
- **Gap results.**
  - Both 4-scenario full-scale models reach the 5% gap within one hour: T1 4.84% at 1,152 s, T2 2.91% at 1,577 s.
  - T3 (10 scenarios) does not, with a 140% gap and 3 nodes.
  - T4 (50 scenarios) ends with no incumbent.
- **Exported solutions.** The T1–T3 solutions satisfy every model constraint and the independent data-based checks. The objectives reconcile to within 6e−9.
- **Scenario reuse.** T4 used exactly T3's raw scenarios; all three SHA-256 fingerprints match.
- **Model size.** Dimensions grow roughly in proportion to the scenario count, about 21,000 variables per scenario.
- **Where time goes.** Construction and transfer take under 1% of wall time.
- **Memory** never exceeded 11.0 GB of private bytes, so it is not a limit.
- **Probabilities.** Concentration persists at 4 representatives: N_eff is 2.43 (T1) and 1.64 (T2).
- **Distortion.** The 4-scenario retained sets have 5–9% lower mean demand, 12% fewer aircraft and 14–15% less charging workload than their raw sets, with much smaller spread.
- **Tail selection.** The tail-stratum representatives are low-demand scenarios.

## 6. Preliminary observations

- **Bound vs. incumbent.** The bound settles early, within 0.4% of its final value after root cuts. The open gap comes from the incumbent: HiGHS's central rounding produces a very poor first solution (about −2×10⁵), and good solutions come only from sub-MIPs, late. This is the most likely reason T3 failed.
- **Seed sensitivity** is moderate in time (37%) and large in node count (4×). Two seeds are not enough to estimate the probability of missing the one-hour budget.
- **Bottlenecks.** Departure throughput at the two peaks is the main binding resource, and chargers bind briefly at the same peaks. These come from 4-scenario sets that understate volume.
- **Bounds vs. scenario count.** The best bounds fall as scenarios are added: 88,681 (T1), 83,485 (T3), 82,959 (T4). These bounds belong to different scenario distributions and are not evidence about decision quality.

## 7. Unresolved issues

**A. Tail-stratum proxy score.** In this data, ψ = load − 4·arrivals + 0.05·workload ranks low-volume scenarios as the "tail". This happens because arrivals are tied to demand at about 1.2 seats per passenger. The reduction therefore never protects the high-demand, high-workload scenarios that CVaR is meant to guard against.
- The κ weights and the score were not changed, as the task required.
- This needs a decision by the model owners. It may be intended (seat-shortage risk), but it is inconsistent with the realized CVaR losses in T1.

**B. Primal heuristics at scale.** Without a usable incumbent, 10 or more scenarios cannot be solved in an hour. No warm start, heuristic or solver tuning was added, as the task required.

**C. Arrival SoC exactly at the bounds.** About 0.01% of sampled arrival SoC values sit exactly on 20% or 60%. This is an existing fallback in the sampler. Its effect is negligible, but it is not a true draw from the stated distribution.

**D. Aircraft arriving too late to charge.** Some incoming aircraft arrive too late in the day to finish charging before period 56; for example, 12 in T1's retained set. The model handles this correctly, since those aircraft simply cannot be dispatched. It should still be noted when reading aircraft supply utilization.

**E. Out-of-sample quality.** This was not evaluated, by design. No result here shows whether the 4-scenario decisions perform well on the raw distribution.

## 8. Recommended next steps

1. **Evaluate out of sample.** Fix the T1 and T2 first-stage decisions and evaluate them on T3/T4's 50 raw scenarios, and on fresh draws.
   - This is a series of second-stage LP/MIPs per scenario, cheap compared with T4.
   - It answers whether the 4-scenario plans are good enough given the distortion in question 7.
2. **Review the tail proxy score (issue A)** with the model owners before further reduction experiments.
   - For example, score on demand and workload volume, or on the realized CVaR loss from a quick evaluation run.
3. **Make T3/T4 solvable before going to 100 scenarios.** Each of these is a methodological change that needs approval:
   - warm-start HiGHS with a mapped T1 solution;
   - a longer time limit for T3 only;
   - a commercial solver for comparison;
   - a decomposition method that exploits scenario separability (progressive hedging, L-shaped).
4. **Run more seeds for 4 scenarios** (for example 5–10) to measure how much solve time varies with the seed.
5. **Test 100 unreduced scenarios only after step 3** shows that 50 scenarios can be solved.
