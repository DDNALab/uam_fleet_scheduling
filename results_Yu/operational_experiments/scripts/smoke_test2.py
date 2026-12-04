"""End-to-end smoke test on tiny instances (written to a scratch folder given as argv[1])."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import opx_lib as X  # noqa: E402


def main():
    scratch = Path(sys.argv[1])
    from scenario_decomposition import ScenarioPool
    # tiny training run (4 scenarios, risk-neutral, booking-only transform)
    mi, info, raw = X.build(60, 4, 60, {"cvar": {"weight": 0.0}})
    rec = X.train(scratch / "train_bo4", X.zero_ondemand(mi), info,
                  {"workers": 4, "early_stop": True, "t_rec": 20, "t_lag": 20, "t_refine": 10, "budget": 900},
                  log=print, force=True)
    print("train cert", rec["certificate"]["status"], rec["certificate"]["rel_gap"])
    policy = rec["best_policy"]
    # evaluation (risk passes) on 6 scenarios of the screening stream at the base risk setting
    mi2, info2, raw2 = X.build(60, 6, X.SCREEN_STREAM(60))
    ids = list(mi2["scenarios"])
    probs = {s: float(mi2["scenarios"][s]["probability"]) for s in ids}
    pool = ScenarioPool(mi2, ids, 6)
    try:
        cfg = dict(risk=True, t_solve=20.0, gap=1e-3, effort=0.3, tail=3, t_reopt=20.0, reopt_count=2,
                   reopt_rounds=1, references={"base": (0.9, 22.0, (2.0, 1.0)), "w11": (0.9, 22.0, (1.0, 1.0))})
        s = X.evaluate(pool, policy, ids, probs, mi2["parameters"], scratch / "eval_bo", cfg)
        print(json.dumps({k: s[k] for k in ("rn", "ra", "ref")}, default=str, indent=1))
        print("RN metrics:", {k: s["metrics"]["rn"][k] for k in ("expected_net_profit", "booked_service_rate",
                                                               "ondemand_service_rate", "cvar_0.9",
                                                               "E_emergency_charger_periods",
                                                               "reconciliation_max_abs")})
        w = X.evaluate(pool, None, ids, probs, dict(mi2["parameters"], cvar=dict(mi2["parameters"]["cvar"], weight=0.0)),
                       scratch / "eval_ws", dict(risk=False, t_solve=20.0, gap=1e-3, effort=0.3), mode="ws")
        print("WS", w["rn"], "x0", w["metrics"]["rn"]["E_x0"])
    finally:
        pool.close()


if __name__ == "__main__":
    main()
