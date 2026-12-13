"""Fairer real-data test (review round 1, statistician). Held-out users only.

Negative for each same-person fleet: the same sessions, each moved by its own
random shift of +-3 h. Same person, same habits, but no shared timeline, so
no queue can form between sessions. Also: subset of fleets where sessions
actually overlap (another session waiting at >= 20% of turns), and a 95% CI
that resamples whole users (fleets from one user are not independent).

  python -m detect.real_test_v2
"""
import json
import os
import sys

import numpy as np
from sklearn.metrics import roc_auc_score

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "gen"))
from tracelab import human_turns, load, subagent_sessions  # noqa: E402

from .real_test import fleets  # noqa: E402
from .evaluate import baselines  # noqa: E402
from .verdict import decide, features, human_call  # noqa: E402

ROOT = os.path.join(HERE, "..")
SHIFT_MS = 3 * 3600 * 1000


def concurrency(agents):
    w = [(a, o, c) for a, (oo, cc) in agents.items() for o, c in zip(oo, cc) if c - o >= 1000]
    if not w:
        return 0.0
    return float(np.mean([any(b != a and o2 < c and c2 > c for b, o2, c2 in w) for a, o, c in w]))


def cluster_ci(users, y, s, reps=2000, seed=0):
    rng = np.random.default_rng(seed)
    uniq = np.unique(users)
    idx = {u: np.where(users == u)[0] for u in uniq}
    vals = []
    for _ in range(reps):
        pick = np.concatenate([idx[u] for u in rng.choice(uniq, len(uniq))])
        if y[pick].min() != y[pick].max():
            vals.append(roc_auc_score(y[pick], s[pick]))
    return [round(float(np.quantile(vals, 0.025)), 3), round(float(np.quantile(vals, 0.975)), 3)]


def main():
    cfg = json.load(open(os.path.join(ROOT, "results", "dev", "cfg.json")))
    d = load(os.path.join(ROOT, "data", "tracelab_events.csv.gz"), os.path.join(ROOT, "data", "user_split.json"), "test")
    d = d[~d.session.isin(subagent_sessions(d))]
    _, um = human_turns(d)
    rng = np.random.default_rng(31337)
    rows = []
    for f in fleets(um):
        conc = concurrency(f["agents"])
        shifted = {}
        for a, (o, c) in f["agents"].items():
            s = int(rng.integers(-SHIFT_MS, SHIFT_MS))
            shifted[a] = (o + s, c + s)
        for kind, ag in (("same_person", f["agents"]), ("shifted", shifted)):
            ft = features(ag, cfg)
            cov, med = baselines(ag)
            rows.append((f["user"], kind, ft["z"], human_call(decide(ft, cfg)), conc, cov, med, ft["zq"]))
    users = np.array([r[0] for r in rows]); y = np.array([r[1] == "same_person" for r in rows])
    z = np.array([r[2] for r in rows]); call = np.array([r[3] for r in rows]); conc = np.array([r[4] for r in rows])
    out = {"n_fleets": int(y.sum()), "n_users": int(len(np.unique(users))),
           "auroc_load": round(roc_auc_score(y, z), 3), "ci_user_cluster": cluster_ci(users, y, z),
           "human_call_rate": {"same_person": round(float(call[y].mean()), 3), "shifted": round(float(call[~y].mean()), 3)}}
    m = conc >= 0.2
    out["overlapping_subset"] = {"n_fleets": int((m & y).sum()), "auroc_load": round(roc_auc_score(y[m], z[m]), 3),
                                 "ci_user_cluster": cluster_ci(users[m], y[m], z[m]),
                                 "human_call_rate": {"same_person": round(float(call[m & y].mean()), 3),
                                                     "shifted": round(float(call[m & ~y].mean()), 3)}}
    cov = np.array([r[5] for r in rows]); med = np.array([r[6] for r in rows])
    zq = np.array([r[7] for r in rows])
    out["auroc_overlap"] = [round(roc_auc_score(y, zq), 3), cluster_ci(users, y, zq)]
    out["baselines_auroc"] = {"cov": round(roc_auc_score(y, cov), 3), "median_gap": round(roc_auc_score(y, med), 3)}
    # sensitivity: drop the user with most sub-second cross-session turns (identified in extra.py)
    near = {}
    for u, x in um.groupby("user"):
        x = x.sort_values("ts_ms"); t = x.ts_ms.values; ss = x.session.values
        near[u] = int(((np.diff(t) < 1000) & (ss[1:] != ss[:-1])).sum())
    top = max(near, key=near.get)
    keep = users != top
    out["sensitivity_without_top_subsecond_user"] = {"auroc_load": round(roc_auc_score(y[keep], z[keep]), 3),
                                                      "n_fleets_dropped": int((~keep & y).sum())}
    out["share_fleets_no_concurrency"] = round(float((conc[y] == 0).mean()), 3)
    os.makedirs(os.path.join(ROOT, "results", "real_v2"), exist_ok=True)
    json.dump(out, open(os.path.join(ROOT, "results", "real_v2", "summary.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
