"""
Direct numerical validation of the FINAL A2-LD algorithm on small instances
whose extensive-form (EF) MILP is solved to proven optimality.

The 12 pilot-preset cases of validate_small.py are reused (equal / unequal
probabilities, CVaR levels and weights, scarce chargers / fleet / departures),
except that the 8-scenario case that was not proven optimal in 1,800 s is
replaced by a 7-scenario equal-probability case.

For every case:
  Z*      EF MILP, HiGHS, mip_rel_gap 1e-6 (incumbent Z*_inc, dual bound Z*_bnd)
  Z_LP    EF LP relaxation solved directly
  A2-LD   run_a2ld with the final configuration (no consensus candidate) and
          lp_lagrangian=True:  LB (audited), UB = min(L-shaped, Lagrangian MILP)
  and two stand-alone L-shaped runs on the same scenario pool:
    'early'  stopped after 2 iterations (master bound M well above Z_LP)
    'exact'  run to a relative tolerance of 1e-7
  For each, with mu_s = g_s - sum_r pi_r g_r from the final unrestricted master,
    D_LP(mu)    Lagrangian bound with LP subproblems
    D_MILP(mu)  Lagrangian bound with MILP subproblems solved to optimality
                (gap 0, 600 s; time-limited solves are flagged, never hidden)

Checks (tolerance 1e-6 relative):
  LB <= Z*_bnd,  Z*_inc <= UB                       (certificate)
  Z* <= Z_LP <= M,  Z_LP <= D_LP(mu) <= M           (Proposition 4 / 5)
  exact run: |D_LP(mu) - Z_LP| and |M - Z_LP| <= 1e-5 relative
  Z*_inc <= D_MILP(mu) <= D_LP(mu)                  (exact subproblems)
  A2-LD solution feasible in the ORIGINAL EF, EF objective == audited LB
  certificate reconstructable from certificate_data (multipliers, probs, bounds)
No MIP start is passed to any bound-producing solve.

    python validate_a2ld_small.py [CASE ...]
Writes validation_a2ld/<case>/ (certificate data) and validation_a2ld/summary.csv/json.
"""

import contextlib
import csv
import io
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "results_Yu" / "computational_improvements"))

import ci_lib as L  # noqa: E402
from lagrangian_decomposition import lshaped_lp, run_a2ld, zero_mean, check_subproblem_bounds  # noqa: E402
from scenario_decomposition import ScenarioModel, ScenarioPool, first_stage_block, lagrangian_bound  # noqa: E402
from run_a2 import jsonable  # noqa: E402
from run_ld import save_certificate_data  # noqa: E402
from reconstruct_certificate import reconstruct  # noqa: E402

OUT = HERE / "validation_a2ld"
TOL = 1e-6

# (case, seed, raw, retained, no_reduction, overrides)
CASES = [
    ("C01_base_3unequal", 11, 8, 3, False, {}),
    ("C02_5unequal", 12, 12, 5, False, {}),
    ("C03_6equal_unreduced", 13, 6, 6, True, {}),
    ("C04_scarce_chargers", 14, 10, 4, False, {"charging_facilities": 2}),
    ("C05_scarce_fleet", 15, 10, 4, False, {"max_initial_fleet": 2}),
    ("C06_high_demand", 16, 10, 4, False, {"total_passengers": 160}),
    ("C07_risk_neutral", 17, 10, 4, False, {"cvar": {"weight": 0.0}}),
    ("C08_alpha080_w50", 18, 10, 4, False, {"cvar": {"alpha": 0.80, "weight": 50.0}}),
    ("C09_alpha095_w100", 19, 10, 5, False, {"cvar": {"alpha": 0.95, "weight": 100.0}}),
    ("C10_booking60", 21, 10, 4, False, {"booking_share": 0.6, "total_passengers": 140}),
    ("C11_scarce_all", 22, 8, 4, False, {"max_initial_fleet": 2, "charging_facilities": 2,
                                          "max_departures": 2}),
    ("C12_7equal_unreduced", 23, 7, 7, True, {}),
]

FINAL_CFG = dict(workers=4, t_rec=60.0, gap_rec=0.002, t_refine=40.0, refine_steps=1, t_lag=90.0,
                 gap_lag=0.002, ls_radius=0.05, ls_tol=3e-3, ls_max_iter=300, ls_time=600.0, ls_full_every=5,
                 ls_prune_every=10, budget=3600.0, target_gap=0.05, reserve=30.0,
                 consensus_candidate=False, lp_lagrangian=True)


def quiet(function, *args, **kwargs):
    with contextlib.redirect_stdout(io.StringIO()):
        return function(*args, **kwargs)


def le(a, b, scale):
    """a <= b within TOL relative to scale (None-safe: None means 'not available')."""
    if a is None or b is None:
        return None
    return bool(a <= b + TOL * max(1.0, abs(scale)))


def ef_lp(mi):
    import pulp
    _, model, _ = quiet(L.build_model, mi)
    for v in model.variables():
        v.cat = pulp.LpContinuous
    t = time.perf_counter()
    # HiGHS through the project's solve helper (pulp's own HiGHS wrapper returned
    # 'Not Solved' in-process after the MILP solve).
    r = quiet(L.solve, model, 3600, 0.0, 4)
    if r["status"] != "Optimal":
        raise RuntimeError("EF LP relaxation: %s" % r["status"])
    return float(r["objective"]), r["status"], time.perf_counter() - t


def lagrangian_pair(pool, ids, probs, ls, P, loss_max):
    """D_LP(mu) and D_MILP(mu) (exact subproblems) for the multipliers of one L-shaped run."""
    mu, residual = zero_mean(ls["gradients"], probs, ids)
    box = np.append(ls["ub_finite"][:P - 1], loss_max)
    spec = dict(zeta_bounds=(0.0, loss_max), time_limit=600.0, gap=0.0)
    lp = pool.run([(s, dict(mode="lagrange", mu=mu[s], relax=True, **spec)) for s in ids])
    milp = pool.run([(s, dict(mode="lagrange", mu=mu[s], **spec)) for s in ids])
    lp_ok = all(lp[s].get("status") == "Optimal" for s in ids)
    check = check_subproblem_bounds(milp, ids)
    d_lp = lagrangian_bound(lp, probs, mu, box)[0] if lp_ok else None
    d_milp = lagrangian_bound(milp, probs, mu, box)[0] if check["valid"] else None
    return {"M": ls["master_final_value"], "M_best": ls["bound"], "lp_value_best": ls["lp_value"],
            "iterations": ls["iterations"], "D_LP": d_lp, "D_MILP": d_milp,
            "D_MILP_exact_subproblems": check["exact"], "D_MILP_time_limited": check["time_limited"],
            "D_MILP_issues": check["issues"], "zero_mean_residual": residual,
            "mu": np.array([mu[s] for s in ids]),
            "U_lp": np.array([lp[s]["bound"] if lp[s].get("bound") is not None else math.nan
                              for s in ids], dtype=float),
            "U_milp": np.array([milp[s].get("bound") if milp[s].get("bound") is not None else math.nan
                                for s in ids], dtype=float),
            "milp_status": [str(milp[s].get("status")) for s in ids]}


def named_solution(mi, ids, values, policy, var):
    out = {}
    for s in ids:
        m = quiet(ScenarioModel, mi, s)
        x = np.asarray(values[s], dtype=float)
        loss = float(x[m.loss_col])
        v = m.assemble(x, policy, var, max(loss - var, 0.0))
        out.update(dict(zip(m.names, map(float, v))))
    return out


def run_case(case, seed, raw, k, no_red, overrides):
    folder = OUT / case
    folder.mkdir(parents=True, exist_ok=True)
    inst = quiet(L.build_instance, seed=seed, raw_count=raw, retained=k, no_reduction=no_red,
                 preset="pilot", overrides=overrides)
    mi = inst["model_input"]
    ids = list(mi["scenarios"])
    probs = {s: float(mi["scenarios"][s]["probability"]) for s in ids}
    cv = mi["parameters"]["cvar"]
    row = {"case": case, "scenarios": len(ids), "equal_probabilities": max(probs.values()) - min(probs.values()) < 1e-12,
           "min_prob": min(probs.values()), "max_prob": max(probs.values()),
           "alpha": float(cv["alpha"]), "theta": float(cv["weight"]), "overrides": json.dumps(overrides)}

    # ---- extensive form: MILP to proven optimality, and LP relaxation ----------
    data, model, _ = quiet(L.build_model, mi)
    t = time.perf_counter()
    res = quiet(L.solve, model, 3600, 1e-6, 4)
    # proven optimal = 'Optimal', or stopped at the requested relative gap 1e-6 (bound and incumbent recorded)
    proven = bool(res.get("proven_optimal")) or (
        res["bound"] is not None and abs(res["bound"] - res["objective"]) <= 1e-6 * max(1.0, abs(res["objective"])))
    row.update({"ef_status": res["status"], "ef_proven_optimal": proven,
                "ef_seconds": round(time.perf_counter() - t, 1),
                "z_star": res["objective"], "z_star_bound": res["bound"]})
    ef_rows = set(model.constraints.keys())
    del model, data
    row["z_lp"], row["ef_lp_status"], row["ef_lp_seconds"] = ef_lp(mi)
    zs, zb, zlp = row["z_star"], row["z_star_bound"], row["z_lp"]
    print("[%s] EF MILP %.4f (bound %.4f, %s, %.0f s); EF LP %.4f"
          % (case, zs, zb, res["status"], row["ef_seconds"], zlp), flush=True)

    # ---- final A2-LD -------------------------------------------------------------
    t = time.perf_counter()
    rec = quiet(run_a2ld, mi, dict(FINAL_CFG, t0=time.perf_counter()))
    row["a2ld_seconds"] = round(time.perf_counter() - t, 1)
    cert = rec["certificate"]
    values = rec.pop("best_values")
    cdata = rec.pop("certificate_data")
    save_certificate_data(folder, cdata)
    (folder / "certificate.json").write_text(json.dumps(jsonable({
        "lb": cert["lb"], "ub": cert["ub"], "rel_gap": cert["rel_gap"], "status": cert["status"],
        "lb_source": cert["lb_source"], "ub_source": cert["ub_source"],
        "ub_lshaped_lp": rec["lshaped"]["bound"], "ub_lagrangian": rec.get("ub_lagrangian"),
        "theta_alpha": {"theta": row["theta"], "alpha": row["alpha"]}}), indent=1))
    recon = reconstruct(folder)
    lb, ub = cert["lb"], cert["ub"]
    sub = rec.get("lagrangian_subproblem_check", {})
    row.update({"lb_a2ld": lb, "ub_a2ld": ub, "ub_source": cert["ub_source"], "certificate_status": cert["status"],
                "a2ld_rel_gap": cert["rel_gap"], "a2ld_abs_gap": ub - lb,
                "true_gap_of_lb": (zs - lb) / abs(zs) if zs else None,
                "ub_lshaped": rec["lshaped"]["bound"], "M_final_run": rec["lshaped"]["master_final_value"],
                "D_LP_final_run": rec.get("lagrangian_lp", {}).get("bound"),
                "D_MILP_final_run": rec.get("ub_lagrangian"),
                "final_run_lag_exact": sub.get("exact"), "final_run_lag_time_limited": sub.get("time_limited"),
                "audit_feasible": rec["audit"]["feasible"], "reconstruction_matches": recon["matches"]})

    # independent check of the A2-LD solution in the ORIGINAL extensive form
    named = named_solution(mi, ids, values, rec["best_policy"], rec["best_solution"]["var"])
    verify = quiet(L.verify_against_original, mi, named)
    row["feasible_in_original_ef"] = bool(verify["reconciled_feasible"])
    row["ef_objective_of_solution"] = verify["objective_cvar_reconciled"]

    # row identity: union of scenario models == extensive form
    union = set()
    for s in ids:
        union.update(quiet(ScenarioModel, mi, s).row_names)
    row["rows_union_equals_ef"] = union == ef_rows

    # ---- L-shaped: early-stopped and converged; D_LP and D_MILP -------------------
    local = quiet(ScenarioModel, mi, ids[0])
    block = first_stage_block(local)
    P = block["n_point"]
    pool = ScenarioPool(mi, ids, 4)
    pairs = {}
    try:
        loss_max = max(pool.loss_max.values())
        for name, cfg in (("early", {"ls_radius": 0.0, "ls_max_iter": 2, "ls_tol": 0.0}),
                          ("exact", {"ls_radius": 0.05, "ls_tol": 1e-7, "ls_max_iter": 2000,
                                     "ls_prune_every": 0})):
            ls = quiet(lshaped_lp, pool, ids, probs, block, loss_max, np.zeros(len(block["names"])), cfg,
                       lambda m: None, time.perf_counter() + 1800)
            pool.run([(s, dict(mode="release_lp")) for s in ids])
            pairs[name] = lagrangian_pair(pool, ids, probs, ls, P, loss_max)
    finally:
        pool.close()
    for name, pr in pairs.items():
        np.savez_compressed(folder / ("lagrangian_%s.npz" % name), ids=np.array([str(s) for s in ids]),
                            probabilities=np.array([probs[s] for s in ids]), mu=pr["mu"], U_lp=pr["U_lp"],
                            U_milp=pr["U_milp"], milp_status=np.array(pr["milp_status"]))
        for key in ("M", "M_best", "lp_value_best", "iterations", "D_LP", "D_MILP", "D_MILP_exact_subproblems",
                    "D_MILP_time_limited", "zero_mean_residual"):
            row["%s_%s" % (name, key)] = pr[key]

    # ---- checks -----------------------------------------------------------------------
    ch = {
        "ef_proven_optimal": row["ef_proven_optimal"],
        "lb_le_zstar": le(lb, zb, zb),
        "zstar_le_ub": le(zs, ub, zs),
        "certificate_valid": cert["status"] == "valid",
        "zstar_le_zlp": le(zs, zlp, zlp),
        "zlp_le_ub_lshaped": le(zlp, row["ub_lshaped"], zlp),
        "final_zlp_le_DLP": le(zlp, row["D_LP_final_run"], zlp),
        "final_DLP_le_M": le(row["D_LP_final_run"], row["M_final_run"], zlp),
        "final_zstar_le_DMILP": le(zs, row["D_MILP_final_run"], zs),
        "audit_feasible": row["audit_feasible"],
        "feasible_in_original_ef": row["feasible_in_original_ef"],
        "ef_objective_equals_lb": abs(row["ef_objective_of_solution"] - lb) <= TOL * max(1.0, abs(lb)),
        "rows_union_equals_ef": row["rows_union_equals_ef"],
        "certificate_reconstructed": recon["matches"],
    }
    for name in ("early", "exact"):
        M, dlp, dmilp = row[name + "_M"], row[name + "_D_LP"], row[name + "_D_MILP"]
        ch[name + "_zlp_le_M"] = le(zlp, M, zlp)
        ch[name + "_zlp_le_DLP"] = le(zlp, dlp, zlp)
        ch[name + "_DLP_le_M"] = le(dlp, M, zlp)
        ch[name + "_zstar_le_DMILP"] = le(zs, dmilp, zs)
        ch[name + "_DMILP_le_DLP"] = le(dmilp, dlp, zlp) if row[name + "_D_MILP_time_limited"] == 0 else None
        ch[name + "_DMILP_exact"] = row[name + "_D_MILP_time_limited"] == 0
    ch["exact_DLP_reproduces_zlp"] = abs(row["exact_D_LP"] - zlp) <= 1e-5 * max(1.0, abs(zlp)) \
        if row["exact_D_LP"] is not None else None
    ch["exact_M_reproduces_zlp"] = abs(row["exact_M"] - zlp) <= 1e-5 * max(1.0, abs(zlp))
    ch["early_M_above_zlp_strictly"] = row["early_M"] > zlp + 1e-6 * max(1.0, abs(zlp))  # informative
    row.update({"check_" + k: v for k, v in ch.items()})
    hard = [k for k, v in ch.items() if v is False and k != "early_M_above_zlp_strictly"]
    row["failed_checks"] = ";".join(hard)
    (folder / "row.json").write_text(json.dumps(jsonable(row), indent=1))
    (folder / "a2ld_result.json").write_text(json.dumps(jsonable(rec), indent=1))
    print("[%s] LB %.4f <= Z* %.4f <= UB %.4f | Z_LP %.4f | early M %.4f D_LP %s D_MILP %s | exact M %.6f "
          "D_LP %s | failed: %s" % (case, lb, zs, ub, zlp, row["early_M"], row["early_D_LP"], row["early_D_MILP"],
                                     row["exact_M"], row["exact_D_LP"], row["failed_checks"] or "none"), flush=True)
    return row


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    only = set(sys.argv[1:])
    rows = []
    for case in CASES:
        if only and case[0] not in only:
            continue
        done = OUT / case[0] / "row.json"
        if done.exists():   # save-as-you-go: completed cases are not rerun
            rows.append(json.loads(done.read_text()))
            print("[%s] already done" % case[0], flush=True)
            continue
        rows.append(run_case(*case))
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with open(OUT / "summary.csv", "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)
    (OUT / "summary.json").write_text(json.dumps(jsonable(rows), indent=1))
    print("cases", len(rows), "failures", [(r["case"], r["failed_checks"]) for r in rows if r["failed_checks"]])


if __name__ == "__main__":
    main()
