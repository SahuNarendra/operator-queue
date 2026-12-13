"""Shared TraceLab loader. Used by calibration and by the real-data test.

Cleaning, in order:
1. drop replayed copies: the same (user, event, ts_ms) seen in an earlier
   session is a resumed or backed-up copy, not a second action
2. drop subagent sessions (single user message, started within 3 s of a
   tool call in another session of the same user); kept aside as real
   autonomous agents
3. human turn = user_message right after an assistant output, gap >= 1 s
"""
import json

import numpy as np
import pandas as pd

ASSISTANT_OUT = {"text", "usage_report", "reasoning"}
HUMAN_MIN_S = 1.0


def load(path, split_path, part):
    split = json.load(open(split_path))["split"]
    d = pd.read_csv(path, low_memory=False)
    d = d[d.user.map(split) == part].copy()
    # 1. replayed copies: keep the first session (by first-seen time) that has the event
    first_seen = d.groupby("session").ts_ms.min().rename("s_t0")
    d = d.join(first_seen, on="session").sort_values(["s_t0", "session", "ts_ms"])
    d = d[~d.duplicated(["user", "event", "ts_ms"], keep="first")]
    d = d.drop(columns="s_t0")
    return d


def subagent_sessions(d):
    first = d.groupby("session").agg(user=("user", "first"), t0=("ts_ms", "min"),
                                     n_um=("event", lambda x: (x == "user_message").sum()))
    one = first[first.n_um == 1].reset_index()
    tc = d[d.event == "tool_call"][["user", "session", "ts_ms"]]
    sub = set()
    for u, g in tc.groupby("user"):
        cand = one[one.user == u]
        if cand.empty:
            continue
        g = g.sort_values("ts_ms")
        ts, ss = g.ts_ms.values, g.session.values
        for _, r in cand.iterrows():
            lo = np.searchsorted(ts, r.t0 - 3000, side="left")
            hi = np.searchsorted(ts, r.t0, side="right")
            if any(s != r.session for s in ss[lo:hi]):
                sub.add(r.session)
    return sub


def human_turns(d):
    d = d.sort_values(["session", "ts_ms"]).copy()
    d["prev_ts"] = d.groupby("session").ts_ms.shift()
    d["prev_ev"] = d.groupby("session").event.shift()
    um = d[(d.event == "user_message") & d.prev_ts.notna()
           & d.prev_ev.isin(ASSISTANT_OUT)].copy()
    um["wait_s"] = (um.ts_ms - um.prev_ts) / 1000
    return d, um[um.wait_s >= HUMAN_MIN_S]


def waits_table(um):
    """Common wait format: agent, open_ms, close_ms (one row per human turn)."""
    return pd.DataFrame({"user": um.user.values, "agent": um.session.values,
                         "open_ms": um.prev_ts.astype("int64").values,
                         "close_ms": um.ts_ms.astype("int64").values})
