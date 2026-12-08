"""
experiment_manifest.json: every training, EV and evaluation spec of specs.py with its
seed, scenario stream, overrides, generator, coupling class, configuration and the status
read from the outputs on disk (certificate / evaluation bounds).  Nothing is typed in.
"""

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import opx_lib as X  # noqa: E402
import specs as S  # noqa: E402

OPX = X.OPX


def jd(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:
        return None


def train_status(name):
    real = S.ALIAS.get(name, name)
    reuse = S.REUSE.get(real)
    d = (OPX.parent / "large_scenario_optimization" / reuse) if reuse else OPX / real
    c = jd(d / "certificate.json")
    if c is None and reuse:
        c = jd(OPX / real / "certificate.json")
    if c is None:
        return {"status": "not run"}
    return {"status": "done", "lb": c.get("lb"), "ub": c.get("ub"), "rel_gap": c.get("rel_gap"),
            "certificate": c.get("status"), "location": str(d.relative_to(OPX.parent))}


def eval_status(name, spec):
    real = S.ALIAS.get(name, name)
    out = {}
    for lab in spec["policies"]:
        s = jd(OPX / real / lab / "summary.json")
        if s is None and real != name:
            s = jd(OPX / real / "U2_full" / "summary.json")
        out[lab] = {"status": "not run"} if s is None else {
            "status": "done", "rn": [s["rn"]["lb"], s["rn"]["ub"]],
            "ra": [s["ra"]["lb"], s["ra"]["ub"]] if s.get("ra") else None,
            "time_limited_share": sum(p["time_limited"] for p in s["passes"]) / max(1, sum(p["solves"] for p in s["passes"]))}
    m = jd(OPX / real / "meta.json") or {}
    return out, m.get("fingerprint")


def main():
    man = {"generated": time.strftime("%Y-%m-%d %H:%M"),
           "solver": "HiGHS via highspy (no Gurobi); A2-LD frozen; no scenario reduction",
           "streams": {"training": "seed s (original generator) / CRN stream of seed s",
                       "screening": "2,000,000 + s (100 scenarios)", "confirmation": "1,000,000 + s (500 scenarios)"},
           "coupling_classes": {"identical": "same realized scenarios (paired comparisons)",
                                "crn": "same underlying random numbers, different parameter values",
                                "independent": "different scenario distributions (no paired comparison)"},
           "configs": {"SCREEN": S.SCREEN, "CONFIRM": S.CONFIRM, "WS": S.WS_CFG, "training_recourse": S.RECOURSE},
           "aliases": S.ALIAS, "reused_trainings": S.REUSE, "train": {}, "ev": {}, "eval": {}}
    for k, v in S.TRAIN.items():
        man["train"][k] = dict({kk: vv for kk, vv in v.items() if kk != "cfg"}, cfg=v["cfg"], **train_status(k))
    for k, v in S.EV.items():
        man["ev"][k] = dict(v, status="done" if (OPX / k / "policy.json").exists() else "not run")
    for k, v in S.EVAL.items():
        st, fp = eval_status(k, v)
        man["eval"][k] = dict({kk: vv for kk, vv in v.items() if kk != "cfg"}, cfg=v["cfg"], fingerprint=fp,
                              results=st)
    for k in S.ALIAS:
        man["eval" if "/eval/" in k else "train"][k] = {"alias_of": S.ALIAS[k]}
    X.write_json(OPX / "experiment_manifest.json", man)
    n_t = sum(1 for v in man["train"].values() if v.get("status") == "done")
    n_e = sum(1 for v in man["eval"].values() if v.get("results") and
              all(r["status"] == "done" for r in v["results"].values()))
    print("trainings done %d/%d, evaluations done %d/%d" % (n_t, len(S.TRAIN), n_e, len(S.EVAL)))
    for k, v in man["train"].items():
        if v.get("status") == "not run":
            print("  not run: train", k)
    for k, v in man["eval"].items():
        if v.get("results") and not all(r["status"] == "done" for r in v["results"].values()):
            print("  not run: eval", k)


if __name__ == "__main__":
    main()
