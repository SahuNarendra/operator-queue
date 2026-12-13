"""Cross-agent queue statistic.

Input: wait rows per agent (open_ms, close_ms), one fleet.
A wait's tail is its last tau seconds before the input arrives (or the
whole wait if shorter). One human answers one agent at a time, so tails on
different agents should rarely overlap. Independent agents overlap at the
rate set by how busy each one is.

Expected overlap uses each agent's local rate: for a tail of A, count B's
inputs within +-W of it, leaving out the nearest X (so the queue effect
itself cannot enter the null), and turn that into a rate. Averaged over
both directions. O/E well below 1 means queueing. Poisson tail gives a
p-value.

Broadcast: inputs to different agents within sync_s of each other,
expected count from the same local rate.
"""
import math

import numpy as np
from scipy.stats import poisson

TAU_S = 5.0
SYNC_S = 0.25
MIN_WAIT_S = 1.0
WIN_S = 1800.0
EXCL_S = 120.0


def tails(open_ms, close_ms, tau_s=TAU_S, min_wait_s=MIN_WAIT_S):
    o = np.asarray(open_ms, float) / 1000
    c = np.asarray(close_ms, float) / 1000
    keep = (c - o) >= min_wait_s
    o, c = o[keep], c[keep]
    s = np.maximum(o, c - tau_s)
    return s, c


def overlap_count(sa, ea, sb, eb):
    """Pairs (i, j) with sa_i < eb_j and sb_j < ea_i."""
    if len(sa) == 0 or len(sb) == 0:
        return 0
    eb_s, sb_s = np.sort(eb), np.sort(sb)
    # pairs NOT overlapping: eb_j <= sa_i, or sb_j >= ea_i
    before = np.searchsorted(eb_s, sa, side="right").sum()
    after = (len(sb) - np.searchsorted(sb_s, ea, side="left")).sum()
    return int(len(sa) * len(sb) - before - after)


def sync_count(ca, cb, sync_s=SYNC_S):
    if len(ca) == 0 or len(cb) == 0:
        return 0
    cb_s = np.sort(cb)
    hi = np.searchsorted(cb_s, ca + sync_s, side="right")
    lo = np.searchsorted(cb_s, ca - sync_s, side="left")
    return int((hi - lo).sum())


def _clip_len(lo, hi, a, b):
    return np.clip(np.minimum(hi, b) - np.maximum(lo, a), 0, None)


def local_rate(e_ref, e_other):
    """Rate (per s) of other-agent inputs around each reference time.
    Window +-WIN_S minus +-EXCL_S, clipped to the other agent's active span
    so the start and end of a log do not pull the rate down."""
    eo = np.sort(e_other)
    a, b = eo[0], eo[-1]
    n_out = (np.searchsorted(eo, e_ref + WIN_S) - np.searchsorted(eo, e_ref - WIN_S))
    n_in = (np.searchsorted(eo, e_ref + EXCL_S) - np.searchsorted(eo, e_ref - EXCL_S))
    L = (_clip_len(e_ref - WIN_S, e_ref + WIN_S, a, b)
         - _clip_len(e_ref - EXCL_S, e_ref + EXCL_S, a, b))
    r = np.where(L > 60, (n_out - n_in) / np.maximum(L, 1e-9), 0.0)
    inside = (e_ref >= a) & (e_ref <= b)
    return np.where(inside, r, 0.0)


def expected(sa, ea, sb, eb):
    if len(sa) == 0 or len(sb) == 0:
        return 0.0, 0.0
    la, lb = ea - sa, eb - sb
    e1 = (local_rate(ea, eb) * (la + lb.mean())).sum()
    e2 = (local_rate(eb, ea) * (lb + la.mean())).sum()
    s1 = (local_rate(ea, eb) * 2 * SYNC_S).sum()
    s2 = (local_rate(eb, ea) * 2 * SYNC_S).sum()
    return (e1 + e2) / 2, (s1 + s2) / 2


def pair_stats(agents, tau_s=TAU_S, sync_s=SYNC_S, min_wait_s=MIN_WAIT_S):
    """agents: dict name -> (open_ms array, close_ms array).
    Returns per-pair O, E, sync O, sync E, and the span T."""
    tl = {a: tails(o, c, tau_s, min_wait_s) for a, (o, c) in agents.items()}
    allc = np.concatenate([c for _, c in tl.values()]) if tl else np.array([])
    alls = np.concatenate([s for s, _ in tl.values()]) if tl else np.array([])
    if len(allc) == 0:
        return [], 0.0
    T = max(float(allc.max() - alls.min()), 1.0)
    names = sorted(tl)
    out = []
    for i, a in enumerate(names):
        sa, ea = tl[a]
        for b in names[i + 1:]:
            sb, eb = tl[b]
            O = overlap_count(sa, ea, sb, eb)
            E, Se = expected(sa, ea, sb, eb)
            So = sync_count(ea, eb, sync_s)
            out.append((a, b, O, E, So, Se))
    return out, T


def fleet_score(agents, tau_s=TAU_S, min_wait_s=MIN_WAIT_S):
    """Fleet-level numbers. Pairs pooled."""
    pairs, T = pair_stats(agents, tau_s, min_wait_s=min_wait_s)
    O = sum(p[2] for p in pairs)
    E = sum(p[3] for p in pairs)
    So = sum(p[4] for p in pairs)
    Se = sum(p[5] for p in pairs)
    # queue: fewer overlaps than expected
    p_queue = float(poisson.cdf(O, E)) if E > 0 else 1.0
    p_sync = float(poisson.sf(So - 1, Se)) if Se > 0 else 1.0
    ratio = O / E if E > 0 else float("nan")
    waits = [((np.asarray(c) - np.asarray(o)) / 1000) for o, c in agents.values()]
    w = np.concatenate(waits) if waits else np.array([])
    w = w[w >= min_wait_s]
    return {"O": O, "E": E, "ratio": ratio, "p_queue": p_queue,
            "sync_O": So, "sync_E": Se, "p_sync": p_sync,
            "n_waits": int(len(w)), "median_wait": float(np.median(w)) if len(w) else float("nan"),
            "T_s": T}


def z_queue(O, E):
    """Negative when fewer overlaps than expected. 0 when no evidence."""
    return (O - E) / math.sqrt(E) if E > 0 else 0.0


def load_z(agents, min_wait_s=MIN_WAIT_S):
    """Does a wait last longer when other agents were already waiting when
    it opened? Kendall tau between log wait and that count, as a z-score.
    A shared server says yes. Independent agents say no."""
    from scipy.stats import kendalltau
    rows = []
    for a, (o, c) in agents.items():
        o = np.asarray(o, float); c = np.asarray(c, float)
        for oi, ci in zip(o, c):
            if (ci - oi) / 1000 >= min_wait_s:
                rows.append((a, oi, ci))
    if len(rows) < 8:
        return 0.0
    rows.sort(key=lambda r: r[1])
    opens = np.array([r[1] for r in rows]); closes = np.array([r[2] for r in rows])
    names = np.array([r[0] for r in rows])
    n_wait = np.array([np.sum((opens < oi) & (closes > oi) & (names != ai))
                       for ai, oi in zip(names, opens)])
    w = np.log(closes - opens)
    if np.all(n_wait == n_wait[0]):
        return 0.0
    t, _ = kendalltau(n_wait, w)
    n = len(w)
    return float(t / math.sqrt(2 * (2 * n + 5) / (9 * n * (n - 1))))
