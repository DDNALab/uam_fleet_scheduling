"""
Registry of the operational experiments: training specs (A2-LD policies), EV
specs and evaluation specs.  Folder names are relative to operational_experiments/.

Scenario-coupling classes (documented in experiment_manifest.json):
  identical  -- same realized training / evaluation scenarios (original generator;
                parameter changes that consume no random numbers);
  crn        -- common underlying random numbers, different parameter values
                (opx_lib.generate_crn);
  independent-- different scenario distributions.
"""

BASE_REF = {"base": (0.9, 22.0, (2.0, 1.0))}          # reference risk setting for every evaluation
RN = {"cvar": {"weight": 0.0}}
RECOURSE = {"t_rec": 120.0, "heuristic_effort": 0.3}

SCREEN = dict(risk=True, t_solve=90.0, gap=1e-3, effort=0.3, tail=30, t_reopt=300.0, reopt_count=10,
              reopt_rounds=0, references=BASE_REF)
CONFIRM = dict(risk=True, t_solve=150.0, gap=1e-3, effort=0.3, tail=100, t_reopt=600.0, reopt_count=40,
               reopt_rounds=0, references=BASE_REF)
WS_CFG = dict(risk=False, t_solve=150.0, gap=1e-3, effort=0.3)

TRAIN, EV, EVAL = {}, {}, {}


def T(name, seed=60, overrides=None, transform=None, complete=False, generator="original", dependence=None,
      n=100, coupling="identical", cfg=None):
    # The 60 s default-effort recourse solves of A2-LD give weak in-sample incumbents outside the
    # base configuration (seed 60: TS-RN certified gap 57 %, no-initial-fleet LB negative, with
    # 98/100 recourse solves time-limited).  Documented fallback, applied to EVERY new training:
    # recourse budget 120 s and HiGHS mip_heuristic_effort 0.3 (primal heuristics only; the bound
    # solves are unchanged).  The policy itself is the LP-rounded plan and does not depend on it.
    ov = overrides or {}
    if cfg is None:
        cfg = RECOURSE
    TRAIN[name] = dict(seed=seed, overrides=ov, transform=transform, early_stop=not complete,
                       generator=generator, dependence=dependence, n=n, coupling=coupling, cfg=cfg or {})


def E(name, seed, policies, n, stream, overrides=None, cfg=SCREEN, generator="original", dependence=None,
      transform=None, mode="recourse", workers=20):
    EVAL[name] = dict(seed=seed, policies=policies, n=n, stream=stream, overrides=overrides or {}, cfg=cfg,
                      generator=generator, dependence=dependence, transform=transform, mode=mode, workers=workers)


SCREEN_STREAM = lambda s: 2_000_000 + s
CONFIRM_STREAM = lambda s: 1_000_000 + s

# ---------------------------------------------------------------- E1 (seeds 60-62)
for s in (60, 61, 62):
    d = "E1_policy_benchmarks/train/seed%d/" % s
    T(d + "TS-RN", s, RN, complete=True)
    T(d + "BO", s, RN, transform="bo", complete=True)
    T(d + "TS-CVaR", s, {}, complete=True)            # reused from large_scenario_optimization/LD_final
    EV["E1_policy_benchmarks/train/seed%d/EV" % s] = dict(seed=s, overrides={})
    pol = {"EV": "ev:E1_policy_benchmarks/train/seed%d/EV" % s, "TS-RN": "train:" + d + "TS-RN",
           "BO": "train:" + d + "BO", "TS-CVaR": "train:" + d + "TS-CVaR"}
    E("E1_policy_benchmarks/eval/seed%d_confirm500" % s, s, pol, 500, CONFIRM_STREAM(s), cfg=CONFIRM)
    E("E1_policy_benchmarks/eval/seed%d_ws500" % s, s, {"WS": "ws"}, 500, CONFIRM_STREAM(s), cfg=WS_CFG, mode="ws",
      overrides=RN)
    E("E1_policy_benchmarks/eval/seed%d_screen100" % s, s, pol, 100, SCREEN_STREAM(s))
REUSE = {"E1_policy_benchmarks/train/seed%d/TS-CVaR" % s: "LD_final/seed%d_S100" % s for s in (60, 61, 62)}

# ---------------------------------------------------------------- E2 risk aversion (seed 60)
E2 = {"theta10": {"cvar": {"weight": 10.0}}, "theta50": {"cvar": {"weight": 50.0}},
      "theta100": {"cvar": {"weight": 100.0}}, "alpha080": {"cvar": {"alpha": 0.80}},
      "alpha095": {"cvar": {"alpha": 0.95}}, "omega11": {"cvar": {"weight_booked": 1.0}},
      "omega41": {"cvar": {"weight_booked": 4.0}}}
for k, ov in E2.items():
    T("E2_risk_aversion/train/seed60/" + k, 60, ov)
    # own objective (own alpha/theta/omega); the base reference is added by re-coordination
    # omega (4,1): the first screening left a 15,000 risk-adjusted gap from poor time-limited
    # recourse incumbents (primal recovery, diagnosed 2026-12-05); documented fallback: two
    # re-optimization rounds of the 10 largest-residual scenarios with a 300 s budget.
    E("E2_risk_aversion/eval/seed60_screen100_" + k, 60, {k: "train:E2_risk_aversion/train/seed60/" + k}, 100,
      SCREEN_STREAM(60), overrides=ov, cfg=dict(SCREEN, reopt_rounds=2) if k == "omega41" else SCREEN)
E("E2_risk_aversion/eval/seed60_screen100_theta0", 60,
  {"theta0": "train:E1_policy_benchmarks/train/seed60/TS-RN"}, 100, SCREEN_STREAM(60), overrides=RN)
# theta = 22 at its own objective is the base screening evaluation (E1 seed60_screen100, TS-CVaR)

# ---------------------------------------------------------------- E4 preparation ablation (seed 60; 61-62 later)
for s in (60, 61, 62):
    d = "E4_preparation_ablation/train/seed%d/" % s
    T(d + "no_fleet", s, {"max_initial_fleet": 0}, complete=True)
    T(d + "min_departures", s, {}, transform="min_departures", complete=True)
    T(d + "no_reservation", s, {"first_stage_restrictions": {"reservation_zero": True}}, complete=True)
    pol = {k: "train:" + d + k for k in ("no_fleet", "min_departures", "no_reservation")}
    pol["full"] = "train:E1_policy_benchmarks/train/seed%d/TS-CVaR" % s
    E("E4_preparation_ablation/eval/seed%d_screen100" % s, s, pol, 100, SCREEN_STREAM(s))
    E("E4_preparation_ablation/eval/seed%d_confirm500" % s, s,
      {k: v for k, v in pol.items() if k != "full"}, 500, CONFIRM_STREAM(s), cfg=CONFIRM)
for k, ov, tr in (("no_fleet+no_reservation", {"max_initial_fleet": 0,
                                               "first_stage_restrictions": {"reservation_zero": True}}, None),
                  ("min_departures+no_reservation", {"first_stage_restrictions": {"reservation_zero": True}},
                   "min_departures")):
    T("E4_preparation_ablation/train/seed60/" + k, 60, ov, transform=tr)
    E("E4_preparation_ablation/eval/seed60_screen100_" + k, 60,
      {k: "train:E4_preparation_ablation/train/seed60/" + k}, 100, SCREEN_STREAM(60))

# ---------------------------------------------------------------- E3 booking share x chargers (CRN family)
for phi in (0.0, 0.2, 0.4, 0.6, 0.8):
    for m in (20, 25, 35, 45):
        k = "phi%02d_m%d" % (round(100 * phi), m)
        ov = {"booking_share": phi, "charging_facilities": m}
        T("E3_booking_charging/train/seed60/" + k, 60, ov, generator="crn", coupling="crn")
        E("E3_booking_charging/eval/seed60_screen100_" + k, 60, {k: "train:E3_booking_charging/train/seed60/" + k},
          100, SCREEN_STREAM(60), overrides=ov, generator="crn")

# ---------------------------------------------------------------- E5 aircraft readiness / resources
for r in (0.25, 0.35):
    k = "ratio%03d" % round(100 * r)
    ov = {"aircraft_passenger_ratio": r}
    T("E5_aircraft_readiness/train/seed60/" + k, 60, ov, generator="crn", coupling="crn")
    E("E5_aircraft_readiness/eval/seed60_screen100_" + k, 60, {k: "train:E5_aircraft_readiness/train/seed60/" + k},
      100, SCREEN_STREAM(60), overrides=ov, generator="crn")
for f in (20, 60):
    k = "fleetcap%d" % f
    T("E5_aircraft_readiness/train/seed60/" + k, 60, {"max_initial_fleet": f})
    E("E5_aircraft_readiness/eval/seed60_screen100_" + k, 60, {k: "train:E5_aircraft_readiness/train/seed60/" + k},
      100, SCREEN_STREAM(60), overrides={"max_initial_fleet": f})
for c in (20.0, 80.0, 160.0):
    k = "fleetcost%d" % c
    T("E5_aircraft_readiness/train/seed60/" + k, 60, {"initial_aircraft_cost": c})
    E("E5_aircraft_readiness/eval/seed60_screen100_" + k, 60, {k: "train:E5_aircraft_readiness/train/seed60/" + k},
      100, SCREEN_STREAM(60), overrides={"initial_aircraft_cost": c})
for kw in (90.0, 180.0):
    k = "power%d" % kw
    T("E5_aircraft_readiness/train/seed60/" + k, 60, {}, transform=("power", kw))
    E("E5_aircraft_readiness/eval/seed60_screen100_" + k, 60, {k: "train:E5_aircraft_readiness/train/seed60/" + k},
      100, SCREEN_STREAM(60), transform=("power", kw))

# ---------------------------------------------------------------- E6 dependence (CRN family)
DEP = {
    "U0r_independent_raw": ({"correlation": {"demand_beta": 0.0, "arrival_beta": 0.0},
                             "soc": {"stress_coefficient": 0.0, "factor_coefficient": 0.0}}, None),
    "U0m_independent_marginal": ({}, {"arrival_factor": "independent", "soc_driver": "shadow"}),
    "U1_arrival_demand_only": ({}, {"arrival_factor": "common", "soc_driver": "shadow"}),
    "U2_full": ({}, None),
    "U3_stronger": ({"correlation": {"demand_beta": 0.5, "arrival_beta": 0.5},
                     "soc": {"stress_coefficient": 12.0, "factor_coefficient": 4.5}}, None),
}
for k, (ov, dep) in DEP.items():
    T("E6_dependence/train/seed60/" + k, 60, ov, generator="crn", dependence=dep, coupling="crn")
    E("E6_dependence/eval/seed60_screen100_own_" + k, 60, {k: "train:E6_dependence/train/seed60/" + k}, 100,
      SCREEN_STREAM(60), overrides=ov, generator="crn", dependence=dep)
for truth in ("U2_full", "U0m_independent_marginal"):
    ov, dep = DEP[truth]
    pol = {k: "train:E6_dependence/train/seed60/" + k for k in DEP}
    E("E6_dependence/eval/seed60_confirm500_truth_" + truth, 60, pol, 500, CONFIRM_STREAM(60), overrides=ov,
      # risk-neutral criterion (lam = 0 pass only): misspecification is judged by expected value;
      # CVaR and service metrics are reported for the chosen recourse, no risk-adjusted bound
      generator="crn", dependence=dep, cfg=dict(CONFIRM, risk=False))

# The CRN base point (booking share 0.4, 35 chargers, ratio 0.30, full dependence) is
# one configuration shared by E3, E5 and E6: train and screen it once.
ALIAS = {"E3_booking_charging/train/seed60/phi40_m35": "E6_dependence/train/seed60/U2_full",
         "E3_booking_charging/eval/seed60_screen100_phi40_m35": "E6_dependence/eval/seed60_screen100_own_U2_full"}
for a in ALIAS:
    TRAIN.pop(a, None)
    EVAL.pop(a, None)

# ---------------------------------------------------------------- E7 economic robustness
PROFILE = {"low": {"charging_reservation": 10.0, "commitment": 10.0, "added_departure": 20.0,
                   "cancelled_departure": 20.0, "emergency_capacity": 20.0},
           "high": {"charging_reservation": 50.0, "commitment": 50.0, "added_departure": 100.0,
                    "cancelled_departure": 100.0, "emergency_capacity": 100.0}}
for prof, costs in PROFILE.items():
    ov = {"costs": costs}
    d = "E7_economic_robustness/train/seed60/%s_" % prof
    T(d + "TS-RN", 60, dict(ov, **RN))
    T(d + "TS-CVaR", 60, ov)
    T(d + "BO", 60, dict(ov, **RN), transform="bo")
    EV["E7_economic_robustness/train/seed60/%s_EV" % prof] = dict(seed=60, overrides=ov)
    pol = {"EV": "ev:E7_economic_robustness/train/seed60/%s_EV" % prof, "TS-RN": "train:" + d + "TS-RN",
           "TS-CVaR": "train:" + d + "TS-CVaR", "BO": "train:" + d + "BO"}
    E("E7_economic_robustness/eval/seed60_screen100_" + prof, 60, pol, 100, SCREEN_STREAM(60), overrides=ov)
PREMIUM = {"emergency_x1.5": {"emergency_capacity": 30.0}, "emergency_x4": {"emergency_capacity": 80.0},
           "adjust_x1.5": {"added_departure": 30.0, "cancelled_departure": 30.0},
           "adjust_x4": {"added_departure": 80.0, "cancelled_departure": 80.0}}
for k, c in PREMIUM.items():
    ov = {"costs": c}
    T("E7_economic_robustness/train/seed60/premium_" + k, 60, ov)
    E("E7_economic_robustness/eval/seed60_screen100_premium_" + k, 60,
      {k: "train:E7_economic_robustness/train/seed60/premium_" + k}, 100, SCREEN_STREAM(60), overrides=ov)

# ---------------------------------------------------------------- E8 temporal resolution
# 15 min is the base (E1 seed60 TS-CVaR, screen100).  At 10 and 5 min the demand, arrivals and
# charging durations are re-binned by the generator from the same seeds; hourly quantities are held
# fixed: hub takeoff capacity 17 per 15 min = 68 per hour, spread as (12,11,11) per 30 min at 10 min
# and (6,6,5) per 15 min at 5 min (952 per day at every resolution); the per-charger-period
# reservation and emergency costs are scaled by bin/15 (same cost per charger-hour).  Per-departure
# costs, fares, LoS (30 min) and CVaR settings are unchanged.  Coupling: independent (re-binning
# changes the realized scenarios); comparisons are of model fidelity, not paired policy differences.
E8_BASE_COSTS = {"charging_reservation": 20.0, "commitment": 20.0, "added_departure": 40.0,
                 "cancelled_departure": 40.0, "emergency_capacity": 40.0}
E8_PATTERN = {10: [12, 11, 11], 5: [6, 6, 5]}
S_RECOURSE = RECOURSE
for b, pat in E8_PATTERN.items():
    L = 840 // b
    c = dict(E8_BASE_COSTS, charging_reservation=20.0 * b / 15, emergency_capacity=40.0 * b / 15)
    ov = {"horizon": {"bin_size": b}, "max_departures_by_period": (pat * L)[:L], "costs": c}
    k = "res%02d" % b
    # 5 min: the first training stopped at L-shaped iteration 17 when a hot-started scenario LP hit
    # the 60 s default LP limit (2026-12-08); documented fallback: LP limit 1800 s (bounds unaffected)
    T("E8_temporal_resolution/train/seed60/" + k, 60, ov, coupling="independent",
      cfg=dict(S_RECOURSE, ls_lp_time=1800.0) if b == 5 else None)
    E("E8_temporal_resolution/eval/seed60_screen100_" + k, 60, {k: "train:E8_temporal_resolution/train/seed60/" + k},
      100, SCREEN_STREAM(60), overrides=ov)
