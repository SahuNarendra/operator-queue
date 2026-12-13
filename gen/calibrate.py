"""Fit the generator's timing inputs from TraceLab calibration users only.

Held-out test users are never read here. Output: data/calib.json with
empirical samples (seconds) for:
  service   human wait when the user had no other live session (one server, one job)
  marginal  all human waits (used by the jitter mimic)
  work      autonomous work segment after a human turn
  machine   gap before a machine-fed input (tool result) in the same session

  python gen/calibrate.py data/tracelab_events.csv.gz data/user_split.json data/calib.json
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import pandas as pd

from tracelab import load, subagent_sessions, human_turns

LIVE_MS = 600_000      # a session counts as live for 10 min after its last event
CAP_S = 3600.0         # longer gaps are breaks, kept but capped


def main():
    src, split_path, out = sys.argv[1:4]
    d = load(src, split_path, "calib")
    sub = subagent_sessions(d)
    d = d[~d.session.isin(sub)]
    d, um = human_turns(d)

    # live-session count at each human turn (other sessions of the same user)
    span = d.groupby("session").agg(user=("user", "first"), t0=("ts_ms", "min"),
                                    t1=("ts_ms", "max"))
    other_live = []
    for _, r in um.iterrows():
        s = span[(span.user == r.user) & (span.index != r.session)]
        other_live.append(int(((s.t0 <= r.ts_ms) & (s.t1 + LIVE_MS >= r.ts_ms)).sum()))
    um["other_live"] = other_live

    # work segment: human turn to last event before the next human turn
    d["is_h"] = d.index.isin(um.index).astype(int)
    d["seg"] = d.groupby("session").is_h.cumsum()
    seg = d[d.seg > 0].groupby(["session", "seg"]).ts_ms.agg(["min", "max"])
    work = ((seg["max"] - seg["min"]) / 1000).values

    tr = d[(d.event != "user_message") & (d.prev_ev == "tool_result")]
    machine = ((tr.ts_ms - tr.prev_ts) / 1000).values

    cap = lambda x: np.minimum(np.asarray(x, float), CAP_S).round(3).tolist()
    calib = {
        "source": "TraceLab v0.0.2 (CC BY 4.0), calibration users only",
        "n_users": int(d.user.nunique()),
        "n_subagent_sessions_dropped": len(sub),
        "service": cap(um[um.other_live == 0].wait_s),
        "marginal": cap(um.wait_s),
        "work": cap(work[work > 0]),
        "machine": cap(machine[(machine >= 0) & (machine < 60)]),
        "share_turns_with_other_live_session": float((um.other_live > 0).mean()),
    }
    json.dump(calib, open(out, "w"))
    for k in ("service", "marginal", "work", "machine"):
        x = np.array(calib[k])
        print(k, len(x), "median", round(float(np.median(x)), 1),
              "p90", round(float(np.quantile(x, 0.9)), 1))
    print("subagent sessions dropped", len(sub),
          "turns with another live session", round(calib["share_turns_with_other_live_session"], 3))


if __name__ == "__main__":
    main()
