"""Real-data test on the 30 held-out TraceLab users. Run once.

Same-person fleet: one user's human-driven sessions on one UTC day, at
least 2 sessions with at least MIN_TURNS human turns that day.
Two-person fleet: one same-person fleet's sessions split in two, the second
half replaced by sessions from another user's day, moved onto the same
clock (day start aligned). Two people, so no shared queue.

Thresholds come from results/dev/cfg.json (synthetic dev set).

  python -m detect.real_test results/real
"""
import json
import os
import sys

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "gen"))
from tracelab import human_turns, load, subagent_sessions  # noqa: E402

from .evaluate import boot_ci  # noqa: E402
from .verdict import decide, features, human_call  # noqa: E402

MIN_TURNS = 5
DAY_MS = 86_400_000


def fleets(um):
    um = um.copy()
    um["day"] = um.ts_ms // DAY_MS
    out = []
    for (u, day), g in um.groupby(["user", "day"]):
        cnt = g.session.value_counts()
        keep = cnt[cnt >= MIN_TURNS].index
        if len(keep) < 2:
            continue
        g = g[g.session.isin(keep)]
        out.append({"user": u, "day": int(day),
                    "agents": {s: (x.prev_ts.astype("int64").values, x.ts_ms.astype("int64").values)
                               for s, x in g.groupby("session")}})
    return out


def two_person(fl, rng):
    out = []
    for i, f in enumerate(fl):
        others = [j for j, g in enumerate(fl) if g["user"] != f["user"]]
        if not others:
            continue
        g = fl[rng.choice(others)]
        a = sorted(f["agents"]); b = sorted(g["agents"])
        half = max(1, len(a) // 2)
        shift = (f["day"] - g["day"]) * DAY_MS
        ag = {f"A:{s}": f["agents"][s] for s in a[:max(half, len(a) - half)]}
        for s in b[:max(1, len(a) - len(ag))]:
            o, c = g["agents"][s]
            ag[f"B:{s}"] = (o + shift, c + shift)
        if len(ag) >= 2:
            out.append({"user": f["user"] + "+" + g["user"], "agents": ag})
    return out


def collision_ratio(um, rng, reps=40, th=1000, shift=1_800_000):
    groups = [(x.ts_ms.values, x.session.values) for _, x in um.groupby("user")
              if x.session.nunique() > 1]

    def near(t, s):
        o = np.argsort(t, kind="stable"); t, s = t[o], s[o]
        return int(((np.diff(t) < th) & (s[1:] != s[:-1])).sum())
    obs = sum(near(t, s) for t, s in groups)
    null = []
    for _ in range(reps):
        n = 0
        for t, s in groups:
            u = np.unique(s); off = dict(zip(u, rng.integers(-shift, shift, len(u))))
            n += near(t + np.array([off[x] for x in s]), s)
        null.append(n)
    return obs, float(np.mean(null)), float(np.std(null))


def main():
    outdir = sys.argv[1]
    os.makedirs(outdir, exist_ok=True)
    root = os.path.join(HERE, "..", "data")
    cfg = json.load(open(os.path.join(outdir, "..", "dev", "cfg.json")))
    d = load(os.path.join(root, "tracelab_events.csv.gz"), os.path.join(root, "user_split.json"), "test")
    sub = subagent_sessions(d)
    d = d[~d.session.isin(sub)]
    _, um = human_turns(d)
    rng = np.random.default_rng(20261213)
    obs, nm, ns = collision_ratio(um, rng)
    same = fleets(um)
    cross = two_person(same, rng)
    rows = []
    for kind, fl in (("same_person", same), ("two_person", cross)):
        for f in fl:
            ft = features(f["agents"], cfg)
            v = decide(ft, cfg)
            rows.append(dict(kind=kind, user=f["user"], k=len(f["agents"]), z=ft["z"], zq=ft["zq"],
                             n_waits=ft["n_waits"], median_wait=ft["median_wait"],
                             verdict=v, human_call=human_call(v)))
    r = pd.DataFrame(rows)
    r.to_csv(os.path.join(outdir, "real_scores.csv"), index=False)
    y = (r.kind == "same_person").values
    res = {
        "test_users": int(um.user.nunique()),
        "subagent_sessions_set_apart": len(sub),
        "collision_1s": {"observed": obs, "null_mean": round(nm, 1), "null_sd": round(ns, 1),
                         "ratio": round(obs / nm, 3) if nm else None},
        "n_same_person_fleets": int((r.kind == "same_person").sum()),
        "n_two_person_fleets": int((r.kind == "two_person").sum()),
        "auroc_load": [round(roc_auc_score(y, r.z), 3), [round(x, 3) for x in boot_ci(y, r.z.values)]],
        "auroc_overlap": [round(roc_auc_score(y, r.zq), 3), [round(x, 3) for x in boot_ci(y, r.zq.values)]],
        "human_call_rate": r.groupby("kind").human_call.mean().round(3).to_dict(),
        "verdicts": r.groupby(["kind", "verdict"]).size().unstack(fill_value=0).to_dict(orient="index"),
        "median_z": r.groupby("kind").z.median().round(2).to_dict(),
        "median_k": r.groupby("kind").k.median().to_dict(),
    }
    json.dump(res, open(os.path.join(outdir, "summary.json"), "w"), indent=1, default=float)
    print(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
