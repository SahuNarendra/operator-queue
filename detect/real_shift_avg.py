"""Shift-noise check for the real-data test (post hoc, added 13 Dec evening after review).

Same design as real_test_v2.py, but each fleet gets 20 independent +-3 h shift draws
instead of one. Reports the AUROC for each draw (mean, min, max) and a pooled AUROC
with all 20 negatives per fleet and a user-cluster bootstrap CI.
"""
import json
import os

import numpy as np
from sklearn.metrics import roc_auc_score

from detect.real_test_v2 import (ROOT, SHIFT_MS, cluster_ci, load, subagent_sessions, human_turns, fleets,
                                 features, decide, human_call)

N_DRAWS = 20


def main():
    cfg = json.load(open(os.path.join(ROOT, "results", "dev", "cfg.json")))
    d = load(os.path.join(ROOT, "data", "tracelab_events.csv.gz"), os.path.join(ROOT, "data", "user_split.json"), "test")
    d = d[~d.session.isin(subagent_sessions(d))]
    _, um = human_turns(d)
    rng = np.random.default_rng(20261213)
    fl = list(fleets(um))
    pos = [(f["user"], features(f["agents"], cfg)["z"]) for f in fl]
    neg = [[] for _ in range(N_DRAWS)]
    for f in fl:
        for j in range(N_DRAWS):
            sh = {}
            for a, (o, c) in f["agents"].items():
                s = int(rng.integers(-SHIFT_MS, SHIFT_MS)); sh[a] = (o + s, c + s)
            neg[j].append((f["user"], features(sh, cfg)["z"]))
    per = []
    for j in range(N_DRAWS):
        y = np.r_[np.ones(len(pos)), np.zeros(len(neg[j]))]
        z = np.r_[[p[1] for p in pos], [q[1] for q in neg[j]]]
        per.append(roc_auc_score(y, z))
    users = np.array([p[0] for p in pos] + [q[0] for j in range(N_DRAWS) for q in neg[j]])
    y = np.r_[np.ones(len(pos)), np.zeros(len(pos) * N_DRAWS)].astype(bool)
    z = np.r_[[p[1] for p in pos], [q[1] for j in range(N_DRAWS) for q in neg[j]]]
    out = {"n_fleets": len(pos), "n_draws": N_DRAWS,
           "auroc_per_draw": {"mean": round(float(np.mean(per)), 3), "min": round(float(np.min(per)), 3),
                              "max": round(float(np.max(per)), 3)},
           "auroc_pooled": round(roc_auc_score(y, z), 3), "ci_user_cluster_pooled": cluster_ci(users, y, z)}
    json.dump(out, open(os.path.join(ROOT, "results", "real_v2", "shift_avg.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
