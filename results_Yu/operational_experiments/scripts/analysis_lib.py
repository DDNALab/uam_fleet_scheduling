"""
Statistics of the operational experiments (paired comparisons with common random numbers).

For two fixed policies A, B evaluated on the SAME scenarios:
  * paired mean difference of the per-scenario contributions phi_s, with a
    t-interval and a paired bootstrap interval (VaR/CVaR recomputed inside every
    bootstrap resample for CVaR-type quantities);
  * the optimization interval  [LB_A - UB_B, UB_A - LB_B]  that contains the
    exact empirical difference of the optimized fixed-policy values;
  * a combined interval  [boot_lo - (UB_B - LB_B), boot_hi + (UB_A - LB_A)]  (heuristic:
    sampling interval widened by the residual optimization gaps; NOT a rigorous
    population-level 95 % interval).
Per-scenario contributions:
  risk-neutral   phi_s = P_s - C1
  risk-adjusted  phi_s = P_s - C1 - theta VaR - theta/(1-alpha) (L_s - VaR)^+  (mean = empirical objective)
"""

import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import opx_lib as X  # noqa: E402

OPX = X.OPX
RNG = np.random.default_rng(20261204)
B_BOOT = 4000


def load(folder, label):
    f = OPX / folder / label
    return X.read_json(f / "summary.json"), X.read_json(f / "per_scenario.json.gz")


def arrays(per, key):
    d = per[key]
    return {k: np.array(d[k], dtype=float) for k in ("profit_minus_c1", "unserved_booked", "unserved_ondemand",
                                                    "booked_total", "ondemand_total")}


def var_cvar(loss, p, alpha):
    return X.empirical_var_cvar(np.asarray(loss, float), np.asarray(p, float), alpha)


def contributions(per, key, alpha=0.9, theta=22.0, omega=(2.0, 1.0)):
    a = arrays(per, key)
    p = np.array(per["p"])
    loss = omega[0] * a["unserved_booked"] + omega[1] * a["unserved_ondemand"]
    if theta <= 0:
        return a["profit_minus_c1"], loss
    var, _ = var_cvar(loss, p, alpha)
    lam = theta / (1 - alpha)
    return a["profit_minus_c1"] - theta * var - lam * np.maximum(loss - var, 0.0), loss


def boot_stat(fun, n, b=B_BOOT):
    idx = RNG.integers(0, n, size=(b, n))
    vals = np.array([fun(i) for i in idx])
    return np.quantile(vals, [0.025, 0.975]).tolist()


def point_metrics_ci(per, key, alpha=0.9, omega=(2.0, 1.0)):
    """Bootstrap CIs of service rates and CVaR (equal probabilities assumed for resampling)."""
    a = arrays(per, key)
    n = len(a["profit_minus_c1"])
    loss = omega[0] * a["unserved_booked"] + omega[1] * a["unserved_ondemand"]
    pu = np.full(n, 1.0 / n)
    out = {}
    if a["booked_total"].sum() > 0:
        out["booked_service_rate_ci"] = boot_stat(lambda i: 1 - a["unserved_booked"][i].sum() / a["booked_total"][i].sum(), n)
    out["ondemand_service_rate_ci"] = boot_stat(lambda i: 1 - a["unserved_ondemand"][i].sum() / a["ondemand_total"][i].sum(), n)
    out["cvar_ci"] = boot_stat(lambda i: var_cvar(loss[i], pu, alpha)[1], n)
    out["expected_net_profit_ci"] = boot_stat(lambda i: a["profit_minus_c1"][i].mean(), n)
    return out


def paired(perA, perB, key, bounds_A, bounds_B, alpha=0.9, theta=22.0, omega=(2.0, 1.0), margins=(0.005, 0.01)):
    """Paired comparison A - B; bounds_* = (LB, UB) of the optimized fixed-policy values."""
    assert perA["ids"] == perB["ids"], "evaluations are not on the same scenarios"
    phiA, lA = contributions(perA, key, alpha, theta, omega)
    phiB, lB = contributions(perB, key, alpha, theta, omega)
    aA, aB = arrays(perA, key), arrays(perB, key)
    d = phiA - phiB
    n = len(d)
    se = d.std(ddof=1) / math.sqrt(n)
    pu = np.full(n, 1.0 / n)

    def obj(i, phi_raw, loss):
        if theta <= 0:
            return phi_raw[i].mean()
        return phi_raw[i].mean() - theta * var_cvar(loss[i], pu, alpha)[1]

    boot = boot_stat(lambda i: obj(i, aA["profit_minus_c1"], lA) - obj(i, aB["profit_minus_c1"], lB), n)
    out = {"diff": float(d.mean()), "t_ci": [float(d.mean() - 1.96 * se), float(d.mean() + 1.96 * se)],
           "boot_ci": boot,
           "profit_diff": float((aA["profit_minus_c1"] - aB["profit_minus_c1"]).mean()),
           "profit_diff_boot": boot_stat(lambda i: (aA["profit_minus_c1"][i] - aB["profit_minus_c1"][i]).mean(), n),
           "cvar_diff": float(var_cvar(lA, pu, alpha)[1] - var_cvar(lB, pu, alpha)[1]),
           "cvar_diff_boot": boot_stat(lambda i: var_cvar(lA[i], pu, alpha)[1] - var_cvar(lB[i], pu, alpha)[1], n),
           "ondemand_rate_diff_boot": boot_stat(
               lambda i: (aB["unserved_ondemand"][i].sum() - aA["unserved_ondemand"][i].sum()) / aA["ondemand_total"][i].sum(), n)}
    if aA["booked_total"].sum() > 0:
        out["booked_rate_diff_boot"] = boot_stat(
            lambda i: (aB["unserved_booked"][i].sum() - aA["unserved_booked"][i].sum()) / aA["booked_total"][i].sum(), n)
    if None not in (*bounds_A, *bounds_B):
        lo, hi = bounds_A[0] - bounds_B[1], bounds_A[1] - bounds_B[0]
        out["opt_interval"] = [lo, hi]
        out["combined"] = [boot[0] - (bounds_B[1] - bounds_B[0]), boot[1] + (bounds_A[1] - bounds_A[0])]
        ref = abs(bounds_B[0])
        dec = {}
        for m in margins:
            delta = m * ref
            c = out["combined"]
            if c[0] > 0:
                dec[str(m)] = "A better (robust)"
            elif c[1] < 0:
                dec[str(m)] = "B better (robust)"
            elif c[0] >= -delta and c[1] <= delta:
                dec[str(m)] = "practically equivalent within margin"
            else:
                dec[str(m)] = "inconclusive"
        out["decision"] = dec
        out["robust_sign"] = "A>B" if lo > 0 else ("A<B" if hi < 0 else "undetermined by optimization bounds")
    return out


def eval_bounds(summ, kind):
    if kind == "rn":
        return summ["rn"]["lb"], summ["rn"]["ub"]
    r = summ.get("ra") or {}
    return r.get("lb"), r.get("ub")
