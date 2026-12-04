"""
Shared library of the operational experiments (results_Yu/operational_experiments).

The optimization methodology is frozen: every stochastic policy is trained with
the validated A2-LD implementation (src/lagrangian_decomposition.run_a2ld) and
every out-of-sample value is a fixed-policy recourse optimization with valid
lower and upper bounds (src/scenario_decomposition).  This module only builds
instances, applies the experimental treatments, runs A2-LD, evaluates fixed
policies and stores operational reports.

Scenario sources
----------------
* ``original`` -- src/scenario_generator.generate_scenarios (the generator of
  every earlier experiment).  Changing a parameter that does not enter the
  random draws (risk settings, costs, chargers, initial fleet, charging power)
  keeps the realized scenarios IDENTICAL, because charging durations are
  computed after the SoC draws and consume no random numbers.
* ``crn`` -- :func:`generate_crn`, the same probability model written with
  inverse-CDF sampling from fixed-shape uniform/normal arrays per scenario
  (``numpy.random.default_rng([seed, s])``).  Changing booking share, aircraft
  supply or dependence parameters changes the realized scenarios only through
  the parameters: the factor normals, Poisson uniforms and SoC uniforms are
  common (common random numbers).  The ``crn`` family has its own base point.
"""

import contextlib
import copy
import gzip
import io
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
OPX = HERE.parent
ROOT = OPX.parent.parent
LSO = ROOT / "results_Yu" / "large_scenario_optimization"
for p in (ROOT / "src", ROOT / "results_Yu" / "computational_improvements", LSO):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import ci_lib as L  # noqa: E402
from run_a2 import jsonable  # noqa: E402

# A2-LD configuration of the final validated runs (run_ld.py defaults, final runs
# used --no-consensus-candidate).
A2LD_CFG = dict(workers=16, t_rec=60.0, gap_rec=0.002, t_refine=40.0, refine_steps=1, t_lag=90.0,
                gap_lag=0.002, ls_radius=0.05, ls_tol=3e-3, ls_max_iter=300, ls_time=600.0,
                ls_full_every=5, ls_prune_every=10, budget=3600.0, target_gap=0.05, reserve=30.0,
                consensus_candidate=False, early_stop=False, lp_lagrangian=False)

TRAIN_STREAM = lambda seed: int(seed)                 # training scenarios
CONFIRM_STREAM = lambda seed: 1_000_000 + int(seed)   # 500-scenario confirmation (existing OOS stream)
SCREEN_STREAM = lambda seed: 2_000_000 + int(seed)    # independent screening subset
EV_MC_STREAM = lambda seed: 3_000_000 + int(seed)     # Monte Carlo for the expected-value instance


# ============================================================
# I/O helpers
# ============================================================

def write_json(path, payload):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if str(path).endswith(".gz"):
        with gzip.open(path, "wt") as h:
            json.dump(jsonable(payload), h)
    else:
        path.write_text(json.dumps(jsonable(payload), indent=1))


def read_json(path):
    path = Path(path)
    if str(path).endswith(".gz"):
        with gzip.open(path, "rt") as h:
            return json.load(h)
    return json.loads(path.read_text())


def quiet(function, *args, **kwargs):
    with contextlib.redirect_stdout(io.StringIO()):
        return function(*args, **kwargs)


# ============================================================
# Common-random-number scenario generator
# ============================================================

def _factor(z, sigma, kernel):
    smoothed = np.convolve(z, kernel, mode="valid")
    return sigma * smoothed / float(np.sqrt(np.sum(kernel ** 2)))


def _poisson_ppf(u, mu):
    from scipy.stats import poisson
    mu = np.asarray(mu, dtype=float)
    u = np.clip(np.asarray(u, dtype=float), 1e-15, 1 - 1e-15)
    out = np.zeros(np.broadcast(u, mu).shape, dtype=int)
    pos = np.broadcast_to(mu, out.shape) > 1e-12
    if pos.any():
        out[pos] = poisson.ppf(np.broadcast_to(u, out.shape)[pos], np.broadcast_to(mu, out.shape)[pos]).astype(int)
    return out


def _trunc_normal_ppf(v, mean, sd, lo, hi):
    from scipy.special import ndtr, ndtri
    if sd <= 0:
        return float(np.clip(mean, lo, hi))
    a, b = ndtr((lo - mean) / sd), ndtr((hi - mean) / sd)
    return float(np.clip(mean + sd * ndtri(a + v * (b - a)), lo, hi))


def generate_crn(baseline, n, seed, parameters, dependence=None, kmax=150):
    """
    Common-random-number version of the joint scenario model.

    Per scenario s, ``default_rng([seed, s])`` draws, always in this order and
    shape: factor normals Z_A, Z_B, Z_S (L + 2 r each), demand uniforms U_D
    (L x |D|), arrival uniforms U_E (L), SoC uniforms V (L x kmax), and the
    shadow uniforms U_DS (L x |D|), U_ES (L).

    dependence (dict):
      arrival_factor : "common" (arrivals use the demand factor g_A, base) or
                       "independent" (arrivals use an independent factor g_B
                       with the same law -- removes demand/arrival dependence
                       while keeping both marginal laws).
      soc_driver     : "actual" (SoC mean from the scenario's own stress and
                       factor, base) or "shadow" (from an independent replica
                       of the demand/arrival process under the base law --
                       removes SoC/stress dependence, keeps the SoC law of a
                       period).
    Marginal laws per period are those of src/scenario_generator (log-link
    Poisson rates with the same smoothed Gaussian factor and the same truncated
    normal SoC); only the coupling of the draws differs.
    """
    import config
    from demand_model import aircraft_time_profile
    from economics import charging_duration_periods
    from scenario_generator import Aircraft, Scenario, gaussian_smoothing_kernel

    dependence = dict(dependence or {})
    arrival_factor = dependence.get("arrival_factor", "common")
    soc_driver = dependence.get("soc_driver", "actual")
    periods = [int(t) for t in baseline["periods"]]
    dests = list(baseline["destinations"])
    Lp, nd = len(periods), len(dests)
    corr, socp = parameters["correlation"], parameters["soc"]
    bp, be = float(corr["demand_beta"]), float(corr["arrival_beta"])
    sg, smooth = float(corr["factor_std"]), float(corr["smoothing_sigma"])
    s0, s_str, s_fac = float(socp["intercept"]), float(socp["stress_coefficient"]), float(socp["factor_coefficient"])
    s_sd, s_lo, s_hi = float(socp["std"]), float(socp["min"]), float(socp["max"])
    nmax = int(parameters["evtol_capacity"])
    booked = baseline.get("booked", {})
    rate = baseline.get("ondemand_rate", {})
    R = np.array([[float(rate.get((t, d), 0.0)) for d in dests] for t in periods])
    B = np.array([[float(booked.get((t, d), 0.0)) for d in dests] for t in periods])
    expected_aircraft = float(parameters["aircraft_passenger_ratio"]) * (B.sum() + R.sum())
    arrival_rate = expected_aircraft * aircraft_time_profile(
        n_periods=Lp, bin_size=parameters["bin_size"], horizon_start=parameters["horizon"]["start"])
    kernel = gaussian_smoothing_kernel(smooth)
    rad = (kernel.size - 1) // 2
    hs, bs = parameters["horizon"]["start"], parameters["bin_size"]
    shift = lambda beta: -0.5 * beta ** 2 * sg ** 2
    out = []
    for s in range(int(n)):
        rng = np.random.default_rng([int(seed), s])
        ZA, ZB, ZS = (rng.standard_normal(Lp + 2 * rad) for _ in range(3))
        UD, UE, V = rng.random((Lp, nd)), rng.random(Lp), rng.random((Lp, kmax))
        UDS, UES = rng.random((Lp, nd)), rng.random(Lp)
        gA, gB, gS = _factor(ZA, sg, kernel), _factor(ZB, sg, kernel), _factor(ZS, sg, kernel)
        demand = _poisson_ppf(UD, R * np.exp(bp * gA + shift(bp))[:, None])
        gE = gA if arrival_factor == "common" else gB
        arrivals = _poisson_ppf(UE, arrival_rate * np.exp(be * gE + shift(be)))
        if soc_driver == "actual":
            dem_t, arr_t, g_soc = B.sum(1) + demand.sum(1), arrivals, gA
        else:
            dem_sh = _poisson_ppf(UDS, R * np.exp(bp * gS + shift(bp))[:, None])
            arr_sh = _poisson_ppf(UES, arrival_rate * np.exp(be * gS + shift(be)))
            dem_t, arr_t, g_soc = B.sum(1) + dem_sh.sum(1), arr_sh, gS
        stress = dem_t / np.maximum(1.0, arr_t * nmax)
        soc_mean = s0 - s_str * stress - s_fac * g_soc
        aircraft, j = [], 0
        for i, t in enumerate(periods):
            for k in range(int(arrivals[i])):
                v = V[i, k] if k < kmax else np.random.default_rng([int(seed), s, i, k]).random()
                soc = _trunc_normal_ppf(v, soc_mean[i], s_sd, s_lo, s_hi)
                aircraft.append(Aircraft(id=j, arrival_period=t, arrival_time=int(hs + (t - 1) * bs),
                                         initial_soc=soc, duration=int(charging_duration_periods(soc, parameters)),
                                         energy=parameters["battery_capacity"] * max(0.0, parameters["soc_min"] - soc) / 100.0))
                j += 1
        sc = Scenario(id=s, probability=1.0 / n,
                      ondemand_demand={(t, d): int(demand[i, q]) for i, t in enumerate(periods) for q, d in enumerate(dests)},
                      aircraft=aircraft, common_factor=gA, arrival_counts=arrivals.astype(int),
                      stress=stress, soc_mean=soc_mean)
        sc.arrival_factor = gE
        out.append(sc)
    return out


# ============================================================
# Instances
# ============================================================

def build(seed, n, stream, overrides=None, generator="original", dependence=None):
    """
    Model input of one configuration: baseline demand from ``seed`` (as every
    earlier experiment), ``n`` equally weighted unreduced scenarios from stream
    ``stream`` of the chosen generator.  Returns (model_input, info).
    """
    from scenario_generator import generate_scenarios
    overrides = dict(overrides or {})
    with contextlib.redirect_stdout(io.StringIO()):
        base = L.build_instance(seed=seed, raw_count=1, retained=1, no_reduction=True, overrides=overrides)
        if generator == "original":
            raw = generate_scenarios(base["baseline"], n_scenarios=n, seed=stream, parameters=base["parameters"])
        elif generator == "crn":
            raw = generate_crn(base["baseline"], n, stream, base["parameters"], dependence)
        else:
            raise ValueError(generator)
        inst = L.build_instance(seed=seed, raw_count=n, retained=n, no_reduction=True, raw_set=raw,
                                overrides=overrides)
    mi = inst["model_input"]
    info = {"seed": seed, "stream": stream, "scenarios": len(raw), "generator": generator,
            "dependence": dependence, "overrides": overrides,
            "fingerprint": L.scenario_fingerprint(raw), "ids": [int(s.id) for s in raw],
            "booked_total": int(sum(mi["booked_demand"].values())),
            "expected_ondemand": float(sum(inst["baseline"].get("ondemand_rate", {}).values()))}
    return mi, info, raw


def apply_charging_power(mi, charging_rate):
    """Recompute durations for another charging power from the SAME arrival SoC
    (energy is unchanged; prices follow the start period as before)."""
    from economics import charging_duration_periods
    mi = dict(mi)
    mi["parameters"] = dict(mi["parameters"], charging_rate=float(charging_rate))
    scen = {}
    for sid, sc in mi["scenarios"].items():
        sc = dict(sc)
        sc["aircraft"] = {j: dict(a, duration=int(charging_duration_periods(a["initial_soc"], mi["parameters"])))
                          for j, a in sc["aircraft"].items()}
        scen[sid] = sc
    mi["scenarios"] = scen
    return mi


def zero_ondemand(mi):
    """Booking-only planning input: the SAME joint scenarios with on-demand requests
    removed (aircraft arrivals, SoC, durations, energies and probabilities kept)."""
    mi = dict(mi)
    mi["scenarios"] = {sid: dict(sc, ondemand_demand={}) for sid, sc in mi["scenarios"].items()}
    return mi


def minimum_departures(mi):
    """min sum n_dt subject to the first-stage rows (exact MILP)."""
    import pulp
    from aggregated_model import build_aggregated_model
    from stochastic_model import add_first_stage_constraints, solve_model
    from warm_start import subset_input
    first = next(iter(mi["scenarios"]))
    data = quiet(build_aggregated_model, subset_input(mi, [first], renormalize=False))
    prob = pulp.LpProblem("MinDepartures", pulp.LpMinimize)
    add_first_stage_constraints(prob, data)
    prob += pulp.lpSum(data["variables"]["n"].values())
    res = quiet(solve_model, prob, solver="highs", time_limit=600.0, gap_rel=0.0, threads=0, verbose=False)
    if not res.get("has_solution"):
        return None, res.get("status")
    nvec = {v.name: int(round(v.varValue)) for v in data["variables"]["n"].values()}
    detail = {k: res.get(k) for k in ("status", "objective", "bound", "best_bound", "mip_gap", "gap") if k in res}
    # a time-limited solve gives a feasible (not proven minimal) total; its n vector is kept as a
    # feasible fallback for the first-stage repair under the fixed-total restriction
    return int(round(pulp.value(prob.objective))), dict(detail, n_vector=nvec)


def booking_screen(mi):
    """Necessary interval inequalities + exact first-stage MILP (src/feasibility)."""
    from feasibility import screen_booking_share
    return quiet(screen_booking_share, mi["booked_demand"], mi["destinations"], mi["periods"], mi["parameters"])


# ============================================================
# Expected-value (deterministic) instance
# ============================================================

def expected_value_input(mi_base, seed, mc=2000, info_out=None):
    """
    Deterministic EV instance (one scenario, probability 1):

    * on-demand: E[lambda^O_td] equals the baseline rate (the log link is
      mean-preserving); integerized by largest remainder twice (destination
      totals to round(E total), then periods within each destination), which
      preserves the total, the destination split and the temporal profile;
    * aircraft: expected counts by (arrival period, charging-duration class)
      estimated from ``mc`` Monte Carlo scenarios of the original generator
      (stream EV_MC_STREAM), integerized by largest remainder over the
      (period, class) cells to round(E total); each cell keeps its conditional
      mean energy.  Means of energies inside a duration class stay in that
      class, so the ceiling in the duration is not biased by averaging SoC.
    """
    from demand_model import largest_remainder
    from scenario_generator import generate_scenarios
    p = mi_base["parameters"]
    base = mi_base["baseline"]
    periods, dests = [int(t) for t in mi_base["periods"]], list(mi_base["destinations"])
    rate = base["ondemand_rate"]
    R = np.array([[float(rate.get((t, d), 0.0)) for d in dests] for t in periods])
    dest_tot = largest_remainder(R.sum(0), int(round(R.sum())))
    O = np.zeros_like(R, dtype=int)
    for q in range(len(dests)):
        O[:, q] = largest_remainder(R[:, q], int(dest_tot[q]))
    raw = quiet(generate_scenarios, base, n_scenarios=mc, seed=EV_MC_STREAM(seed), parameters=p)
    hmax = max(a.duration for s in raw for a in s.aircraft)
    cnt = np.zeros((len(periods), hmax + 1))
    en = np.zeros((len(periods), hmax + 1))
    soc = np.zeros((len(periods), hmax + 1))
    for s in raw:
        for a in s.aircraft:
            cnt[a.arrival_period - 1, a.duration] += 1
            en[a.arrival_period - 1, a.duration] += a.energy
            soc[a.arrival_period - 1, a.duration] += a.initial_soc
    exp_cnt = cnt / mc
    total = int(round(exp_cnt.sum()))
    alloc = largest_remainder(exp_cnt.ravel(), total).reshape(exp_cnt.shape)
    aircraft, j = {}, 0
    for i, t in enumerate(periods):
        for h in range(hmax + 1):
            for _ in range(int(alloc[i, h])):
                e = en[i, h] / cnt[i, h]
                aircraft[j] = {"arrival_period": t, "initial_soc": soc[i, h] / cnt[i, h], "duration": h, "energy": e}
                j += 1
    mi = dict(mi_base)
    mi["scenarios"] = {0: {"probability": 1.0,
                           "ondemand_demand": {(t, d): int(O[i, q]) for i, t in enumerate(periods)
                                               for q, d in enumerate(dests) if O[i, q] > 0},
                           "aircraft": aircraft, "common_factor": np.zeros(len(periods))}}
    if info_out is not None:
        info_out.update({"mc_scenarios": mc, "mc_stream": EV_MC_STREAM(seed),
                         "expected_ondemand": float(R.sum()), "ev_ondemand": int(O.sum()),
                         "expected_aircraft": float(exp_cnt.sum()), "ev_aircraft": int(alloc.sum()),
                         "expected_duration_mix": {str(h): float(exp_cnt[:, h].sum()) for h in range(hmax + 1)},
                         "ev_duration_mix": {str(h): int(alloc[:, h].sum()) for h in range(hmax + 1)},
                         "booked_total": int(sum(mi["booked_demand"].values()))})
    return mi


def solve_single(mi, time_limit=1800.0, gap=1e-4, theta_zero=True):
    """Solve a one-scenario instance (EV) in-process: max P - C1 (risk-neutral)."""
    from scenario_decomposition import ScenarioModel
    sid = next(iter(mi["scenarios"]))
    m = quiet(ScenarioModel, mi, sid)
    r = m.solve("ws", lam=0.0 if theta_zero else None, time_limit=time_limit, gap=gap, detail=True)
    if not r.get("has_solution"):
        raise RuntimeError("EV solve returned no solution: %s" % {k: r.get(k) for k in ("status", "error")})
    policy = dict(r["first_stage"], **r["protection"])
    return policy, r


# ============================================================
# Training with A2-LD
# ============================================================

def train(out, mi, info, cfg_over=None, log=print, force=False):
    """Run A2-LD on ``mi`` and save result.json, certificate.json, certificate data,
    solution.npz and in-sample operational reports (insample_reports.json.gz)."""
    from lagrangian_decomposition import run_a2ld
    from run_ld import save_certificate_data
    from scenario_decomposition import ScenarioPool
    out = Path(out)
    if (out / "certificate.json").exists() and not force:
        log("[train] %s exists, skipped" % out)
        return read_json(out / "result.json")
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    cfg = dict(A2LD_CFG, **(cfg_over or {}), t0=t0)
    write_json(out / "spec.json", {"instance": info, "cfg": {k: v for k, v in cfg.items() if k != "t0"},
                                   "parameters": {k: v for k, v in mi["parameters"].items()
                                                  if k not in ("vertiports",)}})
    record = run_a2ld(mi, cfg, log=log)
    end_to_end = time.perf_counter() - t0
    values = record.pop("best_values", {})
    np.savez_compressed(out / "solution.npz", **{str(s): np.asarray(v) for s, v in values.items()})
    save_certificate_data(out, record.pop("certificate_data", None))
    cert = record["certificate"]
    record["instance"] = info
    record["timings"]["end_to_end_seconds"] = end_to_end
    record["target_met"] = bool(cert["status"] == "valid" and cert["rel_gap"] is not None
                                and cert["rel_gap"] <= cfg["target_gap"] and record.get("audit", {}).get("feasible"))
    write_json(out / "result.json", record)
    write_json(out / "certificate.json", {
        "lb": cert["lb"], "ub": cert["ub"], "abs_gap": cert["abs_gap"], "rel_gap": cert["rel_gap"],
        "lb_source": cert["lb_source"], "ub_source": cert["ub_source"], "status": cert["status"],
        "early_stop": record.get("early_stop"), "audit_feasible": record.get("audit", {}).get("feasible"),
        "end_to_end_seconds": end_to_end, "target_met": record["target_met"],
        "ub_lshaped_lp": record.get("lshaped", {}).get("bound"), "ub_lagrangian": record.get("ub_lagrangian"),
        "best_policy_source": record.get("best_policy_source"),
        "theta_alpha": {"theta": float(mi["parameters"]["cvar"]["weight"]),
                        "alpha": float(mi["parameters"]["cvar"]["alpha"])}})
    # in-sample operational reports of the certified solution
    t = time.perf_counter()
    pool = ScenarioPool(mi, list(mi["scenarios"]), min(cfg["workers"], len(values)) or 1)
    try:
        reps = pool.reports({sid: values[sid] if sid in values else values[str(sid)] for sid in mi["scenarios"]})
    finally:
        pool.close()
    write_json(out / "insample_reports.json.gz", {str(s): r for s, r in reps.items()})
    log("[train] %s: LB %.1f UB %.1f gap %s (%s) in %.0f s (+%.0f s reports)"
        % (out.name, cert["lb"], cert["ub"], cert["rel_gap"], cert["status"], end_to_end, time.perf_counter() - t))
    return record


# ============================================================
# Fixed-policy evaluation
# ============================================================

KEEP = ("status", "objective", "bound", "gap", "seconds", "profit_minus_c1", "loss", "unserved_booked",
        "unserved_ondemand", "booked_total", "ondemand_total", "has_solution", "error", "report",
        "first_stage")


def empirical_var_cvar(loss, p, alpha):
    order = np.argsort(loss, kind="stable")
    cum = np.cumsum(p[order])
    k = int(np.searchsorted(cum, alpha - 1e-12))
    var = float(loss[order[min(k, len(loss) - 1)]])
    return var, var + float(p @ np.maximum(loss - var, 0.0)) / (1.0 - alpha)


class Evaluation:
    """Candidates and valid bounds of one fixed policy on one scenario set.

    Risk-neutral value  V_RN = sum_s pi_s max_y (P_s - C1):  LB = best candidates,
    UB = sum_s pi_s U_s(0) (HiGHS dual bounds, no MIP start).
    Risk-averse value   V = max E[P - C1] - theta CVaR_alpha(L):  LB by common-VaR
    coordination of the candidates, UB by the CVaR dual (Proposition 9).
    """

    def __init__(self, ids, probs, alpha, theta, omega):
        self.ids = [str(s) for s in ids]
        self.p = np.array([probs[s] for s in ids])
        self.alpha, self.theta, self.omega = alpha, theta, omega
        self.lam_max = theta / (1.0 - alpha) if theta > 0 else 0.0
        self.cands = {s: [] for s in self.ids}
        self.upper = {s: {} for s in self.ids}
        self.issues = []

    def add(self, results, source):
        for s, r in results.items():
            if r.get("has_solution") and r.get("profit_minus_c1") is not None:
                c = {k: r.get(k) for k in ("profit_minus_c1", "loss", "unserved_booked", "unserved_ondemand",
                                           "booked_total", "ondemand_total", "report")}
                c["source"] = source
                self.cands[s].append(c)
            lam, b, o = r.get("lam"), r.get("bound"), r.get("objective")
            if lam is None:
                continue
            if b is None or not math.isfinite(b) or r.get("error"):
                self.issues.append((s, source, "no finite bound"))
                continue
            if o is not None and b < o - 1e-6 * max(1.0, abs(o)):
                self.issues.append((s, source, "bound below incumbent"))
                continue
            self.upper[s][float(lam)] = min(self.upper[s].get(float(lam), math.inf), float(b))

    # ---- risk-neutral --------------------------------------------------
    def rn_choice(self):
        return {s: int(np.argmax([c["profit_minus_c1"] for c in self.cands[s]])) for s in self.ids}

    def rn_bounds(self):
        ch = self.rn_choice()
        lb = float(sum(self.p[i] * self.cands[s][ch[s]]["profit_minus_c1"] for i, s in enumerate(self.ids)))
        ub = None
        if all(0.0 in self.upper[s] for s in self.ids):
            ub = float(sum(self.p[i] * self.upper[s][0.0] for i, s in enumerate(self.ids)))
        return lb, ub

    # ---- risk-averse -----------------------------------------------------
    def coordinate(self):
        P = {s: np.array([c["profit_minus_c1"] for c in self.cands[s]]) for s in self.ids}
        Lo = {s: np.array([c["loss"] for c in self.cands[s]]) for s in self.ids}
        choice = {s: int(np.argmax(P[s] - self.theta * Lo[s])) for s in self.ids}
        best_obj, best_choice = -math.inf, None
        for _ in range(100):
            loss = np.array([Lo[s][choice[s]] for s in self.ids])
            prof = np.array([P[s][choice[s]] for s in self.ids])
            var, cvar = empirical_var_cvar(loss, self.p, self.alpha)
            obj = float(self.p @ prof) - self.theta * cvar
            if obj > best_obj + 1e-9:
                best_obj, best_choice = obj, dict(choice)
            else:
                break
            choice = {s: int(np.argmax(P[s] - self.lam_max * np.maximum(Lo[s] - var, 0.0))) for s in self.ids}
        self.choice = best_choice
        return best_obj

    def coordinate_with(self, alpha, theta, omega):
        """Common-VaR coordination under another (alpha, theta, omega) using the
        same feasible candidates (a valid feasible value = lower bound there)."""
        saved = (self.alpha, self.theta, self.lam_max, getattr(self, "choice", None))
        cands_loss = {s: [c["loss"] for c in self.cands[s]] for s in self.ids}
        for s in self.ids:
            for c in self.cands[s]:
                c["loss"] = omega[0] * c["unserved_booked"] + omega[1] * c["unserved_ondemand"]
        self.alpha, self.theta = alpha, theta
        self.lam_max = theta / (1.0 - alpha) if theta > 0 else 0.0
        try:
            if theta > 0:
                obj = self.coordinate()
                choice = self.choice
            else:
                choice = self.rn_choice()
                obj = None
        finally:
            for s in self.ids:
                for c, l in zip(self.cands[s], cands_loss[s]):
                    c["loss"] = l
            self.alpha, self.theta, self.lam_max, self.choice = saved
        return obj, choice

    def ra_upper(self, loss_max):
        from scenario_decomposition import cvar_dual_bound
        if self.theta <= 0:
            return self.rn_bounds()[1], {s: 0.0 for s in self.ids}
        if any(not self.upper[s] for s in self.ids):
            return None, None
        if float(sum(self.p[i] * max(self.upper[s]) for i, s in enumerate(self.ids))) < self.theta - 1e-9:
            return None, None
        return cvar_dual_bound({s: self.upper[s] for s in self.ids}, dict(zip(self.ids, self.p)),
                               self.theta, self.lam_max, loss_max)

    def residuals(self, lam_eff):
        out = {}
        for s in self.ids:
            lams = sorted(self.upper[s])
            lam = min(lams, key=lambda l: abs(l - lam_eff[s]))
            best = max(c["profit_minus_c1"] - lam * c["loss"] for c in self.cands[s]) if self.cands[s] else -math.inf
            out[s] = (self.upper[s][lam] - best, lam)
        return out


def run_passes(pool, policy, ev, folder, cfg, log=print, loss_max=None, mode="recourse"):
    """
    Evaluation passes (each saved immediately as pass_<name>.json.gz and reloaded
    when present):  lam0 on every scenario; if cfg['risk']: lam_max on the
    cfg['tail'] largest-loss scenarios, zeta fixed at the coordinated VaR on the
    cfg['tail'] largest coordinated losses, then cfg['reopt_rounds'] rounds of
    re-optimization of the cfg['reopt_count'] largest residuals.
    mode="ws" solves the wait-and-see problem (first stage free) instead.
    """
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    sid_of = {str(s): s for s in pool.ids}
    history = []

    def step(name, specs, t):
        f = folder / ("pass_%s.json.gz" % name)
        if f.exists():
            res = read_json(f)
        else:
            t0 = time.perf_counter()
            tasks = [(sid_of[s], dict(mode=mode, policy=policy if mode == "recourse" else None, time_limit=t,
                                      gap=cfg["gap"], heuristic_effort=cfg["effort"], detail=True, **spec))
                     for s, spec in specs.items()]
            raw = pool.run(tasks)
            results = {str(s): dict({k: raw[s].get(k) for k in KEEP}, **specs[str(s)]) for s in raw}
            res = {"seconds": time.perf_counter() - t0, "results": results}
            write_json(f, res)
        ev.add(res["results"], name)
        limited = sum(1 for r in res["results"].values() if r.get("status") != "Optimal")
        entry = {"pass": name, "solves": len(res["results"]), "time_limited": limited, "seconds": res["seconds"]}
        rn_lb, rn_ub = ev.rn_bounds()
        entry.update(rn_lb=rn_lb, rn_ub=rn_ub)
        if cfg.get("risk"):
            entry["ra_lb"] = ev.coordinate()
            ub, lam_eff = ev.ra_upper(loss_max)
            entry["ra_ub"] = ub
            entry["_lam"] = lam_eff
        history.append(entry)
        log("[eval] %-12s %3d solves (%3d limited) %5.0f s  RN [%.1f, %s]%s" % (
            name, entry["solves"], limited, entry["seconds"], rn_lb, "%.1f" % rn_ub if rn_ub else "n/a",
            "  RA [%.1f, %s]" % (entry["ra_lb"], "%.1f" % entry["ra_ub"] if entry.get("ra_ub") else "n/a")
            if cfg.get("risk") else ""))
        return entry

    step("lam0", {s: {"lam": 0.0} for s in ev.ids}, cfg["t_solve"])
    if cfg.get("risk") and mode == "recourse":
        lam0_loss = {s: min(c["loss"] for c in ev.cands[s]) if ev.cands[s] else math.inf for s in ev.ids}
        tail = sorted(ev.ids, key=lambda s: -lam0_loss[s])[:cfg["tail"]]
        step("lammax", {s: {"lam": ev.lam_max} for s in tail}, cfg["t_solve"])
        ev.coordinate()
        loss_c = np.array([ev.cands[s][ev.choice[s]]["loss"] for s in ev.ids])
        var, _ = empirical_var_cvar(loss_c, ev.p, ev.alpha)
        near = sorted(ev.ids, key=lambda s: -ev.cands[s][ev.choice[s]]["loss"])[:cfg["tail"]]
        e = step("zeta_fixed", {s: {"zeta": var} for s in near}, cfg["t_solve"])
        for k in range(cfg.get("reopt_rounds", 0)):
            if e.get("_lam") is None:
                break
            res_s = ev.residuals(e["_lam"])
            worst = sorted(ev.ids, key=lambda s: -res_s[s][0])[:cfg["reopt_count"]]
            e = step("reopt%d" % (k + 1), {s: {"lam": res_s[s][1]} for s in worst}, cfg["t_reopt"])
    for h in history:
        h.pop("_lam", None)
    return history


def summarize(ev, history, loss_max, policy=None):
    """Point metrics, bounds and per-scenario arrays of an Evaluation."""
    out = {"passes": history, "bound_issues": ev.issues[:50]}
    rn_lb, rn_ub = ev.rn_bounds()
    out["rn"] = {"lb": rn_lb, "ub": rn_ub, "abs_gap": None if rn_ub is None else rn_ub - rn_lb}
    per = {"ids": ev.ids, "p": ev.p.tolist()}
    choices = {"rn": ev.rn_choice()}
    if ev.theta > 0 and all(ev.cands[s] for s in ev.ids):
        ra_lb = ev.coordinate()
        ra_ub, lam_eff = ev.ra_upper(loss_max)
        out["ra"] = {"lb": ra_lb, "ub": ra_ub, "abs_gap": None if ra_ub is None else ra_ub - ra_lb,
                     "alpha": ev.alpha, "theta": ev.theta}
        choices["ra"] = ev.choice
        if lam_eff is not None:
            per["lam_eff"] = [lam_eff[s] for s in ev.ids]
    for tag, (a, th, om) in (getattr(ev, "references", None) or {}).items():
        obj, ch = ev.coordinate_with(a, th, om)
        choices["ref_" + tag] = ch
        out.setdefault("ref", {})[tag] = {"alpha": a, "theta": th, "omega": om, "lb": obj}
    per["upper"] = {s: {str(k): v for k, v in ev.upper[s].items()} for s in ev.ids}
    for key, ch in choices.items():
        chosen = [ev.cands[s][ch[s]] for s in ev.ids]
        per[key] = {k: [c[k] for c in chosen] for k in ("profit_minus_c1", "loss", "unserved_booked",
                                                         "unserved_ondemand", "booked_total", "ondemand_total")}
        per[key]["source"] = [c["source"] for c in chosen]
        per[key]["report"] = [c.get("report") for c in chosen]
    return out, per


def evaluate(pool, policy, ids, probs, eval_params, folder, cfg, log=print, mode="recourse"):
    """Run the passes for one policy and write summary.json, per_scenario.json.gz."""
    folder = Path(folder)
    if (folder / "summary.json").exists():
        log("[eval] %s exists, skipped" % folder)
        return read_json(folder / "summary.json")
    cv = eval_params["cvar"]
    ev = Evaluation(ids, probs, float(cv["alpha"]), float(cv["weight"]),
                    (float(cv["weight_booked"]), float(cv["weight_ondemand"])))
    ev.references = {k: tuple(v) for k, v in (cfg.get("references") or {}).items()}
    loss_max = max(pool.loss_max.values())
    hist = run_passes(pool, policy, ev, folder, cfg, log, loss_max, mode)
    summ, per = summarize(ev, hist, loss_max, policy)
    summ["metrics"] = metrics(per, ev.alpha, ev.theta, ev.omega)
    for tag, (a, th, om) in ev.references.items():
        summ["metrics"]["ref_" + tag] = metrics(per, a, th, tuple(om), key="ref_" + tag,
                                                alphas=tuple(sorted({0.9, 0.95, a})))["ref_" + tag]
    summ["cfg"] = cfg
    write_json(folder / "per_scenario.json.gz", per)
    write_json(folder / "summary.json", summ)
    return summ


# ============================================================
# Metrics
# ============================================================

COMP = ("revenue_booked", "revenue_ondemand", "charging_cost", "operating_cost", "emergency_cost",
        "added_cost", "cancelled_cost", "penalty_booked", "penalty_ondemand", "fleet_cost",
        "reservation_cost", "commitment_cost", "net_profit")
SCAL = ("x0", "deployed_initial", "planned_departures", "reserved_charger_periods", "departures", "added",
        "cancelled", "emergency_charger_periods", "charges", "charged_energy_kwh", "arrivals",
        "booked_requests", "ondemand_requests", "served_booked", "served_ondemand", "unserved_booked",
        "unserved_ondemand")


def metrics(per, alpha=0.9, theta=22.0, omega=(2.0, 1.0), key=None, alphas=(0.9, 0.95)):
    """
    Metrics of one chosen solution set (per['rn'] or per['ra']).  Service rates
    are ratios of expected served to expected demand (aggregate definition).
    Loss uses the reference weights ``omega``; VaR/CVaR are empirical.
    """
    out = {}
    p = np.array(per["p"])
    for k in ([key] if key else [x for x in ("rn", "ra") if x in per]):
        d = per[k]
        prof = np.array(d["profit_minus_c1"])
        ub, uo = np.array(d["unserved_booked"]), np.array(d["unserved_ondemand"])
        bt, ot = np.array(d["booked_total"]), np.array(d["ondemand_total"])
        loss = omega[0] * ub + omega[1] * uo
        m = {"expected_net_profit": float(p @ prof), "expected_loss": float(p @ loss),
             "booked_service_rate": (1.0 - float(p @ ub) / float(p @ bt)) if p @ bt > 0 else None,
             "ondemand_service_rate": 1.0 - float(p @ uo) / float(p @ ot) if p @ ot > 0 else None,
             "expected_unserved_booked": float(p @ ub), "expected_unserved_ondemand": float(p @ uo),
             "p_any_failure_booked": float(p @ (ub > 0.5)), "p_any_failure_ondemand": float(p @ (uo > 0.5)),
             "unserved_total_q90": float(np.quantile(ub + uo, 0.90)), "unserved_total_q95": float(np.quantile(ub + uo, 0.95)),
             "unserved_booked_q95": float(np.quantile(ub, 0.95)), "unserved_ondemand_q95": float(np.quantile(uo, 0.95))}
        for a in sorted(set(alphas) | {alpha}):
            var, cvar = empirical_var_cvar(loss, p, a)
            m["var_%g" % a], m["cvar_%g" % a] = var, cvar
        m["risk_adjusted_ref"] = m["expected_net_profit"] - theta * m["cvar_%g" % alpha]
        reps = d.get("report") or []
        if reps and all(r is not None for r in reps):
            for c in COMP:
                m["E_" + c] = float(p @ np.array([r["components"][c] for r in reps]))
            for c in SCAL:
                m["E_" + c] = float(p @ np.array([r["scalars"][c] for r in reps]))
            wb = sum(pi * np.array(r["wait_booked"]) for pi, r in zip(p, reps))
            wo = sum(pi * np.array(r["wait_ondemand"]) for pi, r in zip(p, reps))
            m["wait_booked_hist"], m["wait_ondemand_hist"] = wb.tolist(), wo.tolist()
            m["mean_wait_booked_periods"] = float(np.arange(len(wb)) @ wb / max(wb.sum(), 1e-9))
            m["mean_wait_ondemand_periods"] = float(np.arange(len(wo)) @ wo / max(wo.sum(), 1e-9))
            m["reconciliation_max_abs"] = float(max(abs(r["components"]["net_profit"] - x)
                                                    for r, x in zip(reps, prof)))
        out[k] = m
    return out


def inventory(report, x0):
    """
    Ground inventory from an aggregated solution (unique given the departures):
    I^-_t = x0 + sum_{l<=t} N^e_l - sum_{l<t} D_l,  I^+_t = I^-_t - D_t.
    Charged-and-waiting and waiting-for-charge use the solution's completions
    and starts (aggregate, also unique for the aggregated solution).
    """
    pr = report["profiles"]
    arr, D = np.array(pr["arrivals"]), np.array(pr["departures"])
    C, S = np.array(pr["completions"]), np.array(pr["charge_starts"])
    cumA, cumD = np.cumsum(arr), np.cumsum(D)
    pre = x0 + cumA - np.concatenate([[0.0], cumD[:-1]])
    post = pre - D
    a0 = report["scalars"]["deployed_initial"]
    ready_waiting = a0 + np.cumsum(C) - cumD               # charged/ready, not yet departed (deployed fleet)
    waiting_charge = cumA - np.cumsum(S)                    # arrived, not started charging (incl. never charged)
    return {"pre": pre, "post": post, "peak": float(pre.max()), "end_of_day": float(post[-1]),
            "ready_waiting": ready_waiting, "waiting_charge": waiting_charge,
            "occupancy": np.array(pr["occupancy"])}
