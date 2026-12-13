"""Fit leak q (share of human inputs that skip the queue) on calibration users.

Target: the ratio of cross-session human turns closer than 1 s to the same
count under a +-30 min per-session time shift, measured on calibration
users. Simulated one-human fleets (k=2 and 3) are scored the same way.

  python gen/fit_leak.py
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import generator as g  # noqa: E402
from tracelab import human_turns, load, subagent_sessions  # noqa: E402

TH_MS = 1000
SHIFT_MS = 1_800_000


def near(t, s):
    o = np.argsort(t, kind="stable")
    t, s = t[o], s[o]
    return int(((np.diff(t) < TH_MS) & (s[1:] != s[:-1])).sum())


def ratio(groups, rng, reps=40):
    obs = sum(near(t, s) for t, s in groups)
    null = []
    for _ in range(reps):
        n = 0
        for t, s in groups:
            u = np.unique(s)
            off = dict(zip(u, rng.integers(-SHIFT_MS, SHIFT_MS, len(u))))
            n += near(t + np.array([off[x] for x in s]), s)
        null.append(n)
    return obs / np.mean(null), obs, float(np.mean(null))


def real_ratio(rng):
    d = load(os.path.join(HERE, "..", "data", "tracelab_events.csv.gz"),
             os.path.join(HERE, "..", "data", "user_split.json"), "calib")
    d = d[~d.session.isin(subagent_sessions(d))]
    _, um = human_turns(d)
    groups = [(x.ts_ms.values, x.session.values) for _, x in um.groupby("user")
              if x.session.nunique() > 1]
    return ratio(groups, rng)


def sim_ratio(q, rng, n_ep=150):
    cal = g.Calib(os.path.join(HERE, "..", "data", "calib.json"))
    p = dict(g.DEFAULTS, leak_q=q)
    groups = []
    for e in range(n_ep):
        k = 2 if e % 3 else 3
        ep = g.Episode("human", k, np.random.default_rng([7, e, int(q * 100)]), cal, p, 30)
        rows = ep.run()
        t = np.array([int(c * 1000) for _, _, c, _ in rows])
        s = np.array([a for a, _, _, _ in rows])
        groups.append((t, s))
    return ratio(groups, rng)


def main():
    rng = np.random.default_rng(0)
    target, o, n = real_ratio(rng)
    print(f"calibration users: ratio {target:.3f} (observed {o}, null {n:.0f})")
    best = None
    for q in [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8]:
        r, o, n = sim_ratio(q, rng)
        print(f"  q={q:.1f}: ratio {r:.3f} (observed {o}, null {n:.0f})")
        if best is None or abs(r - target) < abs(best[1] - target):
            best = (q, r)
    out = os.path.join(HERE, "..", "data", "gen_params.json")
    json.dump({"leak_q": best[0], "fit_target_ratio": round(target, 4),
               "fit_sim_ratio": round(best[1], 4)}, open(out, "w"), indent=1)
    print("chosen leak_q", best[0])


if __name__ == "__main__":
    main()
