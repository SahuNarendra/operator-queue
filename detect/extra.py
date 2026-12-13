"""Extra analyses asked for in review. Writes results/extra/summary.json.

1. frozen 30-wait eval set: load AUROC with CIs, call rates (dev thresholds)
2. real data: human turns per agent, baselines, synthetic AUROC at matched
   length, sensitivity check without the most broadcast-heavy user
   (labelled as a check, not a tuned result), diagnostics
3. capability sweep: planner service time 8 to 90 s, human-call rate;
   wall-clock time to attribution at a given human-turn rate

  python -m detect.extra
"""
import json
import os
import sys

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "gen"))
import generator as g  # noqa: E402
from tracelab import human_turns, load, subagent_sessions  # noqa: E402

from .evaluate import baselines, boot_ci  # noqa: E402
from .real_test import fleets, two_person  # noqa: E402
from .verdict import decide, features, human_call  # noqa: E402

ROOT = os.path.join(HERE, "..")
cfg = json.load(open(os.path.join(ROOT, "results", "dev", "cfg.json")))
out = {}

# 1. frozen 30-wait eval
d = pd.read_csv(os.path.join(ROOT, "data", "synth_eval.csv.gz"), comment="#")
d = d[d.k > 1]
rows = []
for (ep, c, k), x in d.groupby(["episode", "condition", "k"]):
    ag = {a: (y.open_ms.values, y.close_ms.values) for a, y in x.groupby("agent")}
    f = features(ag, cfg)
    rows.append((c, k, f["z"], human_call(decide(f, cfg))))
r = pd.DataFrame(rows, columns=["c", "k", "z", "call"])
pos, neg = {"human", "broadcast"}, {"autonomous", "jitter", "prescript"}
au = {}
for k, x in r[r.c.isin(pos | neg)].groupby("k"):
    y = x.c.isin(pos).values
    au[int(k)] = [round(roc_auc_score(y, x.z), 3), [round(v, 3) for v in boot_ci(y, x.z.values)]]
out["eval30_load_auroc"] = au
out["eval30_human_call_rate"] = r.groupby(["c", "k"]).call.mean().round(3).unstack().to_dict(orient="index")

# 2. real data
dt = load(os.path.join(ROOT, "data", "tracelab_events.csv.gz"), os.path.join(ROOT, "data", "user_split.json"), "test")
dt = dt[~dt.session.isin(subagent_sessions(dt))]
_, um = human_turns(dt)
same = fleets(um)
rng = np.random.default_rng(20261213)
cross = two_person(same, rng)


def score_set(fl, kind):
    res = []
    for f in fl:
        ft = features(f["agents"], cfg)
        cov, med = baselines(f["agents"])
        per_agent = np.mean([len(o) for o, _ in f["agents"].values()])
        res.append(dict(kind=kind, user=f["user"], z=ft["z"], cov=cov, med=med, per_agent=per_agent))
    return res


rr = pd.DataFrame(score_set(same, "same") + score_set(cross, "two"))
y = (rr.kind == "same").values
out["real_turns_per_agent_median"] = float(rr[rr.kind == "same"].per_agent.median())
out["real_auroc"] = {n: [round(roc_auc_score(y, rr[c]), 3), [round(v, 3) for v in boot_ci(y, rr[c].values)]]
                     for n, c in [("load", "z"), ("cov_baseline", "cov"), ("median_gap_baseline", "med")]}
# matched-length synthetic: long eval prefix closest to the real median
sc = pd.read_csv(os.path.join(ROOT, "results", "eval", "scores.csv.gz"))
n_match = min(sc.n.unique(), key=lambda n: abs(n - out["real_turns_per_agent_median"]))
m = sc[(sc.n == n_match) & sc.cond.isin(pos | neg)]
out["synthetic_at_matched_length"] = {"waits_per_agent": int(n_match), "by_k": {
    int(k): round(roc_auc_score(x.cond.isin(pos), x.z), 3) for k, x in m.groupby("k")}}
# sensitivity: drop the user with most sub-second cross-session turns
near = {}
for u, x in um.groupby("user"):
    x = x.sort_values("ts_ms"); t = x.ts_ms.values; s = x.session.values
    near[u] = int(((np.diff(t) < 1000) & (s[1:] != s[:-1])).sum())
tot = sum(near.values()); top = max(near, key=near.get)
gaps = []
x = um[um.user == top].sort_values("ts_ms"); t = x.ts_ms.values; s = x.session.values
gaps = np.diff(t)[(np.diff(t) < 1000) & (s[1:] != s[:-1])]
out["real_diagnostics"] = {"subsecond_pairs_total": tot, "top_user_pairs": near[top],
                           "top_user_median_gap_ms": float(np.median(gaps)) if len(gaps) else None}
keep = ~rr.user.str.contains(top)
yk = (rr[keep].kind == "same").values
out["real_auroc_without_top_user_sensitivity"] = round(roc_auc_score(yk, rr[keep].z), 3)
share = []
for f in same:
    w = [(a, o, c) for a, (oo, cc) in f["agents"].items() for o, c in zip(oo, cc) if c - o >= 1000]
    share.append(np.mean([any(b != a and o2 < c and c2 > c for b, o2, c2 in w) for a, o, c in w]))
out["real_median_share_turns_with_other_waiting"] = round(float(np.median(share)), 3)

# 3. capability sweep: slower planners
cal = g.Calib(os.path.join(ROOT, "data", "calib.json"))
p0 = dict(g.DEFAULTS); p0.update(json.load(open(os.path.join(ROOT, "data", "gen_params.json"))))
sweep = []
for med in [8, 15, 30, 45, 60, 90]:
    p = dict(p0, planner_median=float(med), planner_human_p=0.0)
    calls = []
    for e in range(60):
        ep = g.Episode("planner", 4, np.random.default_rng([5150, med, e]), cal, p, 120)
        ag = {}
        for a, o, c, _ in ep.run():
            ag.setdefault(a, ([], [])); ag[a][0].append(int(o * 1000)); ag[a][1].append(int(c * 1000))
        ag = {a: (np.array(o), np.array(c)) for a, (o, c) in ag.items()}
        calls.append(human_call(decide(features(ag, cfg), cfg)))
    sweep.append({"planner_median_s": med, "called_human": round(float(np.mean(calls)), 3)})
out["planner_speed_sweep_k4_120waits"] = sweep
# wall-clock time to reach 20 / 80 waits per agent at a given human-turn rate
out["wallclock_hours_to_n_waits"] = {f"{rate}_per_hour": {n: round(n / rate, 1) for n in (20, 80)}
                                     for rate in (1, 4, 12)}
os.makedirs(os.path.join(ROOT, "results", "extra"), exist_ok=True)
json.dump(out, open(os.path.join(ROOT, "results", "extra", "summary.json"), "w"), indent=1, default=float)
print(json.dumps(out, indent=1, default=float))
