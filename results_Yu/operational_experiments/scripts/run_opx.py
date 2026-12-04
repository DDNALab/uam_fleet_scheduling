"""
Driver of the operational experiments.

    python run_opx.py train  <name>      A2-LD policy (specs.TRAIN; reused runs: specs.REUSE)
    python run_opx.py ev     <name>      expected-value policy (specs.EV)
    python run_opx.py eval   <name>      fixed-policy evaluation (specs.EVAL)
    python run_opx.py queue  <file>      run "<cmd> <name>" lines in order; the file is re-read
                                          after every step, finished steps are skipped (outputs exist)
Every step writes its outputs immediately; a finished step is never recomputed.
"""

import json
import shutil
import sys
import time
import traceback
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import opx_lib as X  # noqa: E402
import specs as S  # noqa: E402

OPX = X.OPX


def log(msg):
    print(time.strftime("%H:%M:%S ") + msg, flush=True)


def resolve(name):
    return S.ALIAS.get(name, name)


def make_input(spec, n, stream, training):
    mi, info, raw = X.build(spec["seed"], n, stream, spec.get("overrides"), spec.get("generator", "original"),
                            spec.get("dependence"))
    tr = spec.get("transform")
    if isinstance(tr, (list, tuple)) and tr and tr[0] == "power":
        mi = X.apply_charging_power(mi, tr[1])
        info["charging_rate"] = tr[1]
    if training and tr == "bo":
        mi = X.zero_ondemand(mi)
        info["transform"] = "booking-only: on-demand requests removed from the same joint scenarios"
    if training and tr == "min_departures":
        nmin, status = X.minimum_departures(mi)
        params = dict(mi["parameters"])
        fsr = dict(params.get("first_stage_restrictions") or {})
        fsr["planned_departures_total"] = nmin
        params["first_stage_restrictions"] = fsr
        params["repair_fallback_n"] = status.pop("n_vector")
        mi = dict(mi, parameters=params)
        info["minimum_departures"] = dict(status, value=nmin,
                                          note="exact MILP min sum n; if time-limited, a feasible total that is "
                                               "not proven minimal")
    return mi, info, raw


def manifest(name, info, raw):
    from scenario_generator import scenario_diagnostics
    diag = scenario_diagnostics(raw)
    X.write_json(OPX / "scenario_manifests" / (name.replace("/", "__") + ".json"), dict(info, diagnostics=diag))


def cmd_train(name):
    name = resolve(name)
    out = OPX / name
    if (out / "certificate.json").exists():
        log("[train] %s done" % name)
        return
    spec = S.TRAIN[name]
    if name in S.REUSE:
        return reuse(name, spec)
    mi, info, raw = make_input(spec, spec["n"], X.TRAIN_STREAM(spec["seed"]), True)
    info["coupling"] = spec["coupling"]
    manifest(name, info, raw)
    log("[train] %s: %d scenarios, fingerprint %s, early stop %s" % (name, len(raw), info["fingerprint"][:12],
                                                                    spec["early_stop"]))
    X.train(out, mi, info, dict(spec.get("cfg") or {}, early_stop=spec["early_stop"]), log=log)


def reuse(name, spec):
    """Re-use a completed A2-LD run of large_scenario_optimization (fingerprint checked);
    add the in-sample operational reports from its saved solution."""
    from scenario_decomposition import ScenarioPool
    src = X.LSO / S.REUSE[name]
    out = OPX / name
    mi, info, raw = make_input(spec, spec["n"], X.TRAIN_STREAM(spec["seed"]), True)
    old = json.loads((src / "result.json").read_text())
    if old["instance"]["fingerprint"] != info["fingerprint"]:
        raise RuntimeError("fingerprint mismatch for reuse of %s" % src)
    out.mkdir(parents=True, exist_ok=True)
    for f in ("result.json", "certificate.json", "solution.npz", "certificate_data.npz", "certificate_data.json"):
        if (src / f).exists():
            shutil.copy2(src / f, out / f)
    vals = np.load(out / "solution.npz")
    pool = ScenarioPool(mi, list(mi["scenarios"]), 16)
    try:
        reps = pool.reports({sid: vals[str(sid)] for sid in mi["scenarios"]})
    finally:
        pool.close()
    X.write_json(out / "insample_reports.json.gz", {str(s): r for s, r in reps.items()})
    X.write_json(out / "reused.json", {"source": str(src.relative_to(X.ROOT)), "fingerprint": info["fingerprint"],
                                       "note": "completed A2-LD run reused unchanged (identical scenarios and "
                                               "configuration); only the operational reports were added"})
    manifest(name, dict(info, coupling="identical", reused_from=S.REUSE[name]), raw)
    log("[train] %s reused from %s" % (name, S.REUSE[name]))


def cmd_ev(name):
    out = OPX / name
    if (out / "policy.json").exists():
        log("[ev] %s done" % name)
        return
    spec = S.EV[name]
    mi_base, info, raw = X.build(spec["seed"], 1, X.TRAIN_STREAM(spec["seed"]), spec.get("overrides"))
    ev_info = {}
    t0 = time.perf_counter()
    mi = X.expected_value_input(mi_base, spec["seed"], mc=1000, info_out=ev_info)
    t_build = time.perf_counter() - t0
    policy, r = X.solve_single(mi, time_limit=1800.0, gap=1e-4)
    out.mkdir(parents=True, exist_ok=True)
    X.write_json(out / "policy.json", policy)
    X.write_json(out / "ev_solution.json", {"construction": ev_info, "build_seconds": t_build,
                                            **{k: r.get(k) for k in ("status", "objective", "bound", "gap",
                                                                     "seconds", "report")}})
    log("[ev] %s: %s objective %.1f bound %.1f (gap %.2g) in %.0f s; x0 %s, planned %s, reserved %s"
        % (name, r["status"], r["objective"], r["bound"], r["gap"], r["seconds"],
           r["report"]["scalars"]["x0"], r["report"]["scalars"]["planned_departures"],
           r["report"]["scalars"]["reserved_charger_periods"]))


def load_policy(source):
    kind, path = source.split(":", 1)
    path = resolve(path)
    if kind == "train":
        return json.loads((OPX / path / "result.json").read_text())["best_policy"]
    if kind == "ev":
        return json.loads((OPX / path / "policy.json").read_text())
    raise ValueError(source)


def cmd_eval(name):
    from scenario_decomposition import ScenarioPool
    name = resolve(name)
    spec = S.EVAL[name]
    folder = OPX / name
    todo = {k: v for k, v in spec["policies"].items() if not (folder / k / "summary.json").exists()}
    if not todo:
        log("[eval] %s done" % name)
        return
    mi, info, raw = make_input(spec, spec["n"], spec["stream"], False)
    folder.mkdir(parents=True, exist_ok=True)
    X.write_json(folder / "meta.json", dict(info, cfg=spec["cfg"], mode=spec["mode"],
                                            policies=spec["policies"]))
    manifest(name, info, raw)
    ids = list(mi["scenarios"])
    probs = {s: float(mi["scenarios"][s]["probability"]) for s in ids}
    t0 = time.perf_counter()
    pool = ScenarioPool(mi, ids, spec["workers"])
    log("[eval] %s: %d scenarios, pool %.0f s, policies %s" % (name, len(ids), time.perf_counter() - t0, list(todo)))
    try:
        for label, src in todo.items():
            policy = None if src == "ws" else load_policy(src)
            t = time.perf_counter()
            summ = X.evaluate(pool, policy, ids, probs, mi["parameters"], folder / label, spec["cfg"],
                              log=log, mode=spec["mode"])
            m = summ["metrics"]
            rn = m.get("rn", {})
            log("[eval] %s/%s in %.0f s: RN [%.1f, %s]  RA %s  E[profit] %.1f  B %.4f  O %.4f  CVaR90 %.1f"
                % (name, label, time.perf_counter() - t, summ["rn"]["lb"], summ["rn"]["ub"],
                   summ.get("ra"), rn.get("expected_net_profit", float("nan")),
                   rn.get("booked_service_rate") or float("nan"), rn.get("ondemand_service_rate") or float("nan"),
                   rn.get("cvar_0.9", float("nan"))))
    finally:
        pool.close()


COMMANDS = {"train": cmd_train, "ev": cmd_ev, "eval": cmd_eval}


def cmd_queue(path):
    path = Path(path)
    done = set()
    while True:
        lines = [l.split("#")[0].strip().lstrip("\ufeff") for l in path.read_text(encoding="utf-8-sig").splitlines()]
        steps = [l for l in lines if l and l not in done]
        if not steps:
            log("[queue] empty -- finished")
            return
        step = steps[0]
        done.add(step)
        if step == "stop":
            log("[queue] stop marker")
            return
        cmd, name = step.split(None, 1)
        log("[queue] >>> %s" % step)
        # every step in a fresh process: HiGHS keeps one global thread scheduler per
        # process (a later model with another thread count fails with status "Not Set"),
        # and code fixes are picked up without restarting the queue
        import subprocess
        rc = subprocess.call([sys.executable, "-u", __file__, cmd, name])
        if rc != 0:
            log("[queue] FAILED %s (exit code %d)" % (step, rc))
            with open(OPX / "queue_failures.log", "a") as h:
                h.write("%s %s exit code %d\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), step, rc))


def main():
    cmd, arg = sys.argv[1], sys.argv[2]
    if cmd == "queue":
        cmd_queue(arg)
    else:
        COMMANDS[cmd](arg)


if __name__ == "__main__":
    main()
